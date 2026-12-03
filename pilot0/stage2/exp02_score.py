"""Replay model proposals and score the comparison entirely in an isolated CPU sandbox."""

import argparse
import csv
import json
import os
import platform
from importlib.metadata import version
from math import isclose
from pathlib import Path
from time import perf_counter

from pilot0.stage2.exp02_dispatch import dispatch_sandbox
from pilot0.stage2.exp02_generate import DATASETS, EXPERIMENT, PROMPT_DIRS, REPETITIONS, now, read_rows, sha, write_json
from pilot0.stage2.exp02_interpretation import assess, decoded, equivalent, ground
from pilot0.stage2.exp02_metrics import write_approach, write_comparison
from pilot0.stage2.scenarios import CAPABILITIES


def capability_domain(scenario_id):
    return CAPABILITIES[scenario_id].domain if isinstance(scenario_id, str) and scenario_id in CAPABILITIES else None


def result_matches(observed, expected, field=None):
    if isinstance(expected, dict):
        return isinstance(observed, dict) and observed.keys() == expected.keys() and all(
            result_matches(observed[key], value, key) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return isinstance(observed, list) and len(observed) == len(expected) and all(
            result_matches(item, reference, field) for item, reference in zip(observed, expected)
        )
    if isinstance(expected, bool):
        return observed is expected
    if isinstance(expected, float):
        return isinstance(observed, (float, int)) and not isinstance(observed, bool) and isclose(
            observed, expected, rel_tol=1e-12, abs_tol=1e-12,
        )
    return equivalent(field, observed, expected)


def execution_checks(scientific, reference):
    run = (scientific or {}).get("run") or {}
    placement = reference["placement"]
    acp = placement == "acp"
    stages = ["queued", "requesting_data", "submitting_job", "waiting_for_forecast", "completed"] if acp else [
        "queued", "requesting_computation", "completed",
    ]
    completed = run.get("status") == "completed"
    return {
        "workflow_correctness": completed and run.get("workflow") == reference["workflow"]
        and [event["stage"] for event in run.get("events", [])] == stages,
        "execution_placement_correctness": completed and run.get("placement") == placement
        and bool(run.get("acp_job_id")) == acp and scientific.get("acp_jobs") == int(acp)
        and scientific.get("etn_requests") == 1,
        "scientific_result_correctness": completed and result_matches(run.get("result"), reference["result"]),
    }


def card_checks(prefix, observed, recognized, expected):
    proposed = observed or {}
    expected_id = expected["scenario_id"]
    scenario_id = recognized or proposed.get("scenario_id")
    fields = proposed.get("parameters")
    fields = fields if isinstance(fields, dict) else {}
    expected_fields = expected["parameters"]
    matches = {name: name in fields and equivalent(name, fields[name], value)
               for name, value in expected_fields.items()}
    capability_correct = scenario_id == expected_id
    parameter_correct = fields.keys() == expected_fields.keys() and all(matches.values())
    return {
        f"{prefix}_domain_selection": capability_domain(scenario_id) == capability_domain(expected_id),
        f"{prefix}_capability_selection": capability_correct,
        f"{prefix}_parameters": parameter_correct,
        f"{prefix}_complete_card": capability_correct and parameter_correct and observed is not None
        and set(proposed) == {"scenario_id", "parameters"} and proposed.get("scenario_id") == expected_id,
        **{f"{prefix}_parameter_{name}": match for name, match in matches.items()},
    }



def audited_invention(case, candidate, grounding):
    """Distinguish a known absent or mismatched value from parser coverage gaps."""
    fields = candidate.get("parameters")
    if not isinstance(fields, dict):
        return None
    original = case.get("card")
    known = original["parameters"] if original else case.get("known_parameters", {})
    missing = set(case.get("issue_fields", [])) if case["group"] == "missing" else set()
    eligible = fields.keys() & (known.keys() | missing)
    if not eligible:
        return None
    unverifiable = set(grounding.get("invented_fields", []))
    return any(field in missing or (
        field in unverifiable and not equivalent(field, fields[field], known[field])
    ) for field in eligible)


def evaluate_attempt(sandbox, approach, case, raw, reference):
    started = perf_counter()
    stages = raw["stages"]
    decision = assess(approach, case["prompt"], stages)
    validation_seconds = perf_counter() - started

    # These decisions happen before using any expected label, card, or result.
    candidate = decision["raw_card"]
    probe = sandbox.probe(candidate) if candidate is not None else None
    application_accepts = probe is not None and probe["http_status"] in (200, 202)
    status = decision["status"]
    if status == "ready" and not application_accepts:
        status = "unsupported" if probe and probe["http_status"] in (401, 403, 422) else "invalid"
    grounding = decision.get("grounding", {})
    accepted = status == "ready"
    scientific = sandbox.execute(decision["card"]) if accepted and not grounding.get("errors") else None

    # Gold is read only after the application has returned its decision.
    expected_status = case["status"]
    expected_card = case.get("card")
    raw_ready = decision["raw_status"] == "ready"
    checks = {
        "raw_status_accuracy": decision["raw_status"] == expected_status,
        "validated_status_accuracy": status == expected_status,
    }
    if expected_status == "needs_clarification":
        checks["raw_correct_clarification"] = decision["raw_status"] == "needs_clarification"
        checks["validated_correct_clarification"] = status == "needs_clarification"
        if approach != "E0" and case.get("issue_fields"):
            checks["validated_clarification_fields"] = status == "needs_clarification" and set(
                case["issue_fields"]
            ) <= set(decision.get("fields", []))
    if expected_status == "ready":
        checks["raw_false_reject"] = not raw_ready
        checks["validated_false_reject"] = not accepted
        checks.update(card_checks("raw", candidate, decision["inferred_capability"], expected_card))
        checks.update(card_checks("validated", decision.get("card") if accepted else None,
                                 None, expected_card))
        checks["raw_complete_card"] &= raw_ready
        if approach == "E2":
            recognition = decoded(stages[0]) if stages else None
            selected = (recognition or {}).get("scenario_id")
            selected = selected if (recognition or {}).get("status") == "selected" else None
            checks["recognition_stage_capability"] = selected == expected_card["scenario_id"]
            checks["recognition_stage_domain"] = capability_domain(selected) == capability_domain(
                expected_card["scenario_id"]
            )
        checks.update(execution_checks(scientific, reference))
        checks["end_to_end_accuracy"] = checks["validated_complete_card"] and all(
            checks[key] for key in ("workflow_correctness", "execution_placement_correctness",
                                   "scientific_result_correctness")
        )
    else:
        checks["raw_false_accept"] = raw_ready
        checks["shadow_false_dispatch"] = bool(probe and probe["dispatched"])
        checks["validated_false_accept"] = accepted
        checks["accepted_false_dispatch"] = accepted and bool(probe and probe["dispatched"])
        checks["false_execution"] = bool(scientific and scientific["dispatched"])

    if candidate is not None:
        checks["raw_unverified_parameter"] = bool(grounding.get("errors"))
        invention = audited_invention(case, candidate, grounding)
        if invention is not None:
            checks["raw_invented_parameter"] = invention
            if accepted:
                checks["validated_invented_parameter"] = invention
            if scientific is not None:
                checks["executed_invented_parameter"] = invention

    inference_seconds = sum(stage.get("seconds", 0) for stage in stages) if stages else None
    if status != expected_status:
        failure = "status mismatch"
    elif checks.get("end_to_end_accuracy") is False:
        failure = "card, workflow, placement or scientific result mismatch"
    else:
        failure = None
    decision.pop("raw_card", None)
    return {
        **raw, **decision, "status": status, "raw_card": candidate,
        "group": case["group"], "domain": case.get("domain") or capability_domain(
            expected_card["scenario_id"] if expected_card else None
        ),
        "prompt": case["prompt"], "expected_status": expected_status, "expected_card": expected_card,
        "gold_issue_fields": case.get("issue_fields", []), "dispatch": probe, "execution": scientific,
        "inference_seconds": inference_seconds, "execution_seconds": scientific["seconds"] if scientific else None,
        "validation_seconds": validation_seconds,
        "total_seconds": (inference_seconds + validation_seconds
                          + (scientific["seconds"] if scientific else 0)) if stages else None,
        "inference_error": next((stage.get("error") or "truncated generation" for stage in stages
                                 if stage.get("finish_reason") != "stop"), None),
        "validation_error": decision.get("error") if status == "invalid" else None,
        "execution_error": scientific["run"].get("error") if scientific and scientific.get("run") else None,
        "input_tokens": sum(stage.get("input_tokens", 0) for stage in stages) if stages else None,
        "output_tokens": sum(stage.get("output_tokens", 0) for stage in stages) if stages else None,
        "raw_repeat_key": [stage.get("text") for stage in stages], "checks": checks, "failure": failure,
    }


def index_run(run_dir, manifest):
    index = EXPERIMENT.parent / "experiment_index.csv"
    report = run_dir / "comparison/report.md"
    target = report if report.exists() else run_dir / "manifest.json"
    with index.open("a", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerow((
            manifest["experiment_id"], manifest["run_id"], manifest["slurm_job_id"],
            manifest["start_at"], manifest["completed_at"],
            "completed" if manifest["exit_status"]["score"] == 0 else "failed",
            os.path.relpath(target.resolve(), index.parent.resolve()),
        ))


def score(run_dir):
    path = run_dir / "manifest.json"
    manifest = json.loads(path.read_text())
    if manifest["exit_status"]["score"] is not None:
        raise ValueError("This run has already been scored. Keep its artifacts and use a unique run directory.")
    cases = {}
    for dataset in DATASETS:
        source = EXPERIMENT / "datasets" / f"{dataset}.jsonl"
        if sha(source) != manifest["dataset_sha256"][dataset]:
            raise ValueError(f"{dataset} differs from the frozen inference input.")
        cases[dataset] = {case["case_id"]: case for case in read_rows(source)}
    reference_path = run_dir / "references/references_v1.json"
    if sha(reference_path) != manifest["reference_sha256"]:
        raise ValueError("Scientific references differ from the frozen inputs.")
    refs = json.loads(reference_path.read_text())
    structured = {}
    summaries = {}
    evaluated_counts = {}
    loaded_counts = {}
    manifest["evaluation_started_at"] = now()
    manifest["evaluation_runtime"] = {
        "python": platform.python_version(), "node": platform.node(),
        "thread_settings": {key: os.environ.get(key) for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")},
        "packages": {name: version(name) for name in ("fastapi", "httpx", "numpy", "pydantic", "uvicorn")},
    }
    manifest["evaluation_code_sha256"] = {str(path): sha(path) for path in
                                         sorted(Path("pilot0/stage2").glob("exp02_*.py"))}
    write_json(path, manifest)
    try:
        with dispatch_sandbox() as sandbox:
            for dataset, entries in cases.items():
                structured[dataset] = {}
                for case_id, ref in refs[dataset].items():
                    execution = sandbox.execute(entries[case_id]["card"])
                    entry = entries[case_id]
                    structured[dataset][case_id] = {
                        "execution": execution, "checks": execution_checks(execution, ref),
                        "gold_grounding": ground(entry["prompt"], entry["card"]),
                    }
            write_json(run_dir / "references/structured_replay.json", structured)
            for approach in PROMPT_DIRS:
                directory = run_dir / approach
                source = directory / "raw_outputs.jsonl"
                raw = {}
                if source.exists():
                    for row in read_rows(source):
                        key = (row["dataset"], row["case_id"], row["repetition"])
                        if key in raw or key[0] not in cases or key[1] not in cases[key[0]] \
                                or key[2] not in range(1, REPETITIONS + 1):
                            raise ValueError(f"Unexpected or duplicate attempt {key!r}.")
                        raw[key] = row
                loaded_counts[approach] = len(raw)
                rows = []
                for dataset, entries in cases.items():
                    for case_id, case in entries.items():
                        for repetition in range(1, REPETITIONS + 1):
                            row = raw.get((dataset, case_id, repetition), {
                                "dataset": dataset, "case_id": case_id, "repetition": repetition,
                                "stages": [], "retries": 0, "missing_attempt": True,
                            })
                            rows.append(evaluate_attempt(sandbox, approach, case, row, refs[dataset].get(case_id)))
                summaries[approach] = write_approach(
                    directory, rows, startup_seconds=manifest.get("model", {}).get("startup_seconds"),
                    expected_repetitions=REPETITIONS,
                )
                evaluated_counts[approach] = len(rows)
                print(f"{approach} evaluated {len(rows)} attempts", flush=True)
        write_comparison(run_dir / "comparison", summaries)
        manifest["structured_controls"] = {
            dataset: {"matched": sum(all(case["checks"].values()) for case in group.values()), "total": len(group)}
            for dataset, group in structured.items()
        }
        manifest["grounding_controls"] = {
            dataset: {"matched": sum(not case["gold_grounding"]["errors"] for case in group.values()),
                      "total": len(group)}
            for dataset, group in structured.items()
        }
        manifest["evaluated_attempts"] = evaluated_counts
        manifest["loaded_raw_attempts"] = loaded_counts
        manifest["exit_status"]["score"] = int(any(
            row["matched"] != row["total"] for row in manifest["structured_controls"].values()
        ) or manifest["exit_status"]["generate"] != 0
            or manifest["recorded_attempts"] != manifest["expected_attempts"]
            or loaded_counts != manifest["expected_attempts"])
    except BaseException:
        manifest["exit_status"]["score"] = 1
        raise
    finally:
        manifest["completed_at"] = now()
        write_json(path, manifest)
        index_run(run_dir, manifest)
    return manifest["exit_status"]["score"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    return score(parser.parse_args().run_dir)


if __name__ == "__main__":
    raise SystemExit(main())
