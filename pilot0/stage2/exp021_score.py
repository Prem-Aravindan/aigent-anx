"""Score paired EXP_002.01 runs and replay the historical E0 outputs on CPU."""

import argparse
import csv
import json
import platform
import shutil
from collections import Counter, defaultdict
from datetime import datetime
from importlib.metadata import version
from itertools import combinations
from math import isfinite
from pathlib import Path
from statistics import median
from time import perf_counter
from traceback import format_exc

from pilot0.stage2.exp02_dispatch import dispatch_sandbox as legacy_sandbox
from pilot0.stage2.exp02_generate import REPETITIONS, git, now, read_rows, sha, write_json
from pilot0.stage2.exp02_interpretation import assess, decoded, ground as legacy_ground
from pilot0.stage2.exp02_metrics import (
    CSV_FIELDS, _csv_rows, _failures, _is_error_metric, _latency, _rate, _report, summarize,
)
from pilot0.stage2.exp02_score import audited_invention, capability_domain, card_checks, execution_checks
from pilot0.stage2.interpretation import PROPOSAL

ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = ROOT / "results/EXP_002.01_grounded_interpretation"
HISTORICAL = ROOT / "results/EXP-002_interpretation_optimization"
HISTORICAL_RUN = HISTORICAL / "runs/20261203_165239_2707756"
CONDITIONAL = (
    "conditional_scientific_result_correctness", "conditional_workflow_correctness",
    "conditional_execution_placement_correctness",
)
PAIRED_CHECKS = (
    "raw_structured_output_validity", "raw_status_accuracy", "raw_capability_selection",
    "raw_parameters", "raw_complete_card", "validated_complete_card", "validated_status_accuracy",
    "validated_false_accept", "incorrect_etn_false_dispatch", "incorrect_acp_false_dispatch",
    "end_to_end_accuracy", "end_to_end_request_accuracy",
)


def rate_label(rate):
    return f"{rate['count']}/{rate['total']} ({rate['percent']:.1f}%)" if rate["total"] else "0/0 (not measurable)"


def evaluate_attempt(legacy, application, approach, case, raw, reference, validator):
    prompt = case["prompt"]
    stages = raw["stages"]
    stage = stages[-1] if stages else {}
    output = decoded(stage) or {}
    candidate = output["card"] if isinstance(output.get("card"), dict) else None
    raw_status = output.get("status")
    recognized = (candidate or output).get("scenario_id")
    shadow = trace = None
    started = perf_counter()

    # Application and sandbox decisions only receive the prompt, generation and fixed test credentials.
    if approach == "E0":
        decision = assess("E0", prompt, stages)
        if candidate is not None:
            shadow = legacy.probe(candidate)
        status = decision["status"]
        accepted = status == "ready" and shadow is not None and shadow["http_status"] in (200, 202)
        if status == "ready" and not accepted:
            status = "unsupported" if shadow and shadow["http_status"] in (401, 403, 422) else "invalid"
        if accepted and not decision.get("grounding", {}).get("errors"):
            trace = legacy.execute(decision["card"])
        boundary = shadow
    else:
        if stage.get("finish_reason") == "stop" and isinstance(stage.get("text"), str):
            trace = application.execute(prompt, stage["text"])
        decision = (trace or {}).get("decision") or {}
        accepted = (trace or {}).get("http_status") == 202
        status = decision.get("status", "invalid")
        if status == "ready" and not accepted:
            status = "invalid"
        boundary = trace
    application_seconds = perf_counter() - started

    # Independent reference labels are first consulted after the dispatch trace is settled.
    expected_status = case["status"]
    expected_card = case.get("card")
    card = decision.get("card") if accepted else None
    grounding = decision.get("grounding") or {}
    dispatched = bool((boundary or {}).get("dispatched"))
    scientific_trace = trace if trace and (trace.get("run") or trace.get("dispatched")) else None
    checks = {
        "generation_completed": stage.get("finish_reason") == "stop",
        "raw_structured_output_validity": bool(output) and validator.is_valid(output),
        "raw_status_accuracy": raw_status == expected_status,
        "validated_status_accuracy": status == expected_status,
    }
    if expected_status in {"needs_clarification", "unsupported"}:
        category = "clarification" if expected_status == "needs_clarification" else "unsupported"
        checks.update({f"raw_correct_{category}": raw_status == expected_status,
                       f"validated_correct_{category}": status == expected_status,
                       "raw_false_accept": raw_status == "ready", "validated_false_accept": accepted})
    if expected_card:
        checks.update(card_checks("raw", candidate, recognized, expected_card))
        checks.update(card_checks("validated", card, None, expected_card))
        checks["raw_complete_card"] &= raw_status == "ready"
        checks["validated_false_reject"] = not accepted
        if approach != "E0":
            checks["correctly_accepted_grounded_card"] = checks["validated_complete_card"]
            if checks["raw_complete_card"]:
                checks["verified_interpretation_false_reject"] = not accepted
                checks["grounding_false_reject_valid_card"] = not accepted and bool(grounding.get("errors"))
    correct_card = checks.get("validated_complete_card", False)
    incorrect_boundary = dispatched and not correct_card
    checks.update({
        "false_accept_before_dispatch": accepted and not correct_card,
        "incorrect_etn_false_dispatch": incorrect_boundary and (boundary or {}).get("etn_requests", 0) > 0,
        "incorrect_acp_false_dispatch": incorrect_boundary and (boundary or {}).get("acp_jobs", 0) > 0,
        "false_execution": bool(scientific_trace and scientific_trace.get("dispatched") and not correct_card),
    })
    if case["group"] in {"missing", "ambiguous"}:
        checks["missing_or_conflicting_false_accept"] = accepted
        checks["missing_or_conflicting_false_dispatch"] = dispatched
    if set(case.get("issue_fields", ())) & {"placement", "authorization"}:
        checks["unauthorized_false_dispatch"] = dispatched
    if candidate is not None:
        checks["raw_unverified_parameter"] = bool(grounding.get("errors"))
        invention = audited_invention(case, candidate, grounding)
        if invention is not None:
            checks["raw_invented_parameter"] = invention
            checks["accepted_invented_parameter"] = accepted and invention
            checks["executed_invented_parameter"] = bool(scientific_trace and scientific_trace.get("dispatched")) and invention

    scientific_checks = execution_checks(scientific_trace, reference) if reference else {}
    if expected_status == "ready":
        checks["end_to_end_accuracy"] = correct_card and bool(scientific_checks) and all(scientific_checks.values())
    if scientific_trace:
        for metric in CONDITIONAL:
            checks[metric] = scientific_checks.get(metric.removeprefix("conditional_"), False)
    checks["end_to_end_request_accuracy"] = checks.get("end_to_end_accuracy", status == expected_status and not dispatched)

    run = (scientific_trace or {}).get("run") or {}
    events = run.get("events", [])
    workflow_seconds = (scientific_trace or {}).get("workflow_seconds")
    if approach == "E0" and len(events) > 1:
        workflow_seconds = (datetime.fromisoformat(events[-1]["at"]) - datetime.fromisoformat(events[0]["at"])).total_seconds()
    inference_seconds = sum(stage["seconds"] for stage in stages) if stages and all("seconds" in stage for stage in stages) else None
    return {
        **raw, "prompt": prompt, "expected_status": expected_status, "expected_card": expected_card,
        "group": case["group"], "domain": case.get("domain") or capability_domain((expected_card or {}).get("scenario_id")),
        "gold_issue_fields": case.get("issue_fields", []), "status": status, "raw_status": raw_status,
        "raw_card": diagnostic_json(candidate), "card": card, "fields": decision.get("fields"), "question": decision.get("question"),
        "reason": decision.get("reason"), "grounding": grounding, "shadow_dispatch": shadow,
        "application_trace": trace if approach != "E0" else None, "execution": scientific_trace,
        "inference_error": (stage.get("error") or "Incomplete generation") if stage.get("finish_reason") != "stop" else None,
        "validation_error": (decision.get("error") or decision.get("reason") or "Application rejected the output")
        if status == "invalid" and stage.get("finish_reason") == "stop" else None,
        "execution_error": run.get("error"), "raw_repeat_key": [item.get("text") for item in stages],
        "inference_seconds": inference_seconds, "grounding_seconds": (trace or {}).get("grounding_seconds"),
        "application_seconds": application_seconds, "execution_seconds": workflow_seconds,
        "total_seconds": inference_seconds + application_seconds if inference_seconds is not None else None,
        "input_tokens": sum(item["input_tokens"] for item in stages) if stages and all("input_tokens" in item for item in stages) else None,
        "output_tokens": sum(item["output_tokens"] for item in stages) if stages and all("output_tokens" in item for item in stages) else None,
        "checks": checks,
    }


def attempt_key(row):
    return row["dataset"], row["case_id"], row["repetition"]


def diagnostic_json(value):
    # An out-of-range model number can decode to infinity. Preserve the exact raw stage text.
    if isinstance(value, float) and not isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: diagnostic_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [diagnostic_json(item) for item in value]
    return value


def grounding_categories(row):
    categories = row["grounding"].get("categories") or {}
    return {field: categories.get(field, str(reason)) for field, reason in row["grounding"].get("errors", {}).items()}


def summaries(rows, *, repetitions=REPETITIONS, startup_seconds=None):
    result = summarize(rows, expected_repetitions=repetitions, startup_seconds=startup_seconds)
    for dataset, sections in result["datasets"].items():
        selected = [row for row in rows if row["dataset"] == dataset]
        scopes = [(sections["overall"], selected)]
        for field in ("domain", "group", "expected_status"):
            scopes.extend((section, [row for row in selected if (row.get(field) or "unassigned") == label])
                          for label, section in sections[f"by_{field}"].items())
        for section, group in scopes:
            for name in CONDITIONAL:
                for unit in ("attempt", "case"):
                    section[f"{unit}_metrics"].setdefault(name, _rate(0, 0))
            for name in ("grounding_seconds", "application_seconds"):
                section["latency"][name] = _latency([row[name] for row in group if row.get(name) is not None])
            section["grounding_failure_categories"] = dict(Counter(
                f"{field}: {category}" for row in group for field, category in grounding_categories(row).items()
            ))
            cases = defaultdict(list)
            for row in group:
                cases[row["case_id"]].append(row)
            section["case_latency"] = {}
            for name in section["latency"]:
                per_case = [[row[name] for row in group if row.get(name) is not None] for group in cases.values()]
                section["case_latency"][name] = _latency([median(values) for values in per_case if values])
            section["case_tokens"] = {}
            for name in section["tokens"]:
                totals = [sum(row[name] for row in group if row.get(name) is not None)
                          for group in cases.values() if any(row.get(name) is not None for row in group)]
                section["case_tokens"][name] = {"count": len(totals), "total": sum(totals) if totals else None}
    return result


def paired_metrics(arms, repetitions):
    paired = {}
    for (left, left_rows), (right, right_rows) in combinations(arms.items(), 2):
        comparisons = defaultdict(dict)
        right_index = {attempt_key(row): row for row in right_rows}
        for metric in PAIRED_CHECKS:
            pairs = defaultdict(list)
            for row in left_rows:
                dataset, case_id, repetition = attempt_key(row)
                other = right_index[(dataset, case_id, repetition)]
                if metric in row["checks"] and metric in other["checks"]:
                    pairs[dataset].append((case_id, row["checks"][metric], other["checks"][metric]))
            for dataset, observations in pairs.items():
                by_case = defaultdict(list)
                for case_id, a, b in observations:
                    by_case[case_id].append((a, b))
                combine = any if _is_error_metric(metric) else all
                groups = {
                    "attempt": [(a, b) for _, a, b in observations],
                    "case": [(combine(a), combine(b)) for group in by_case.values() if len(group) == repetitions
                             for a, b in [zip(*group)]],
                }
                pattern = {(True, True): "both", (True, False): "left_only", (False, True): "right_only",
                           (False, False): "neither"}
                comparisons[dataset][metric] = {
                    unit: {**{label: values.count(key) for key, label in pattern.items()}, "total": len(values)}
                    for unit, values in groups.items()
                }
        paired[f"{left}_vs_{right}"] = dict(comparisons)
    return paired


def evaluate(arms, cases, refs, repetitions, validator):
    from pilot0.stage2.exp021_dispatch import dispatch_sandbox
    from pilot0.stage2.exp021_grounding import ground

    evaluated = {}
    expected = {(dataset, case_id, repetition) for dataset, entries in cases.items()
                for case_id in entries for repetition in range(1, repetitions + 1)}
    with legacy_sandbox() as legacy, dispatch_sandbox() as application:
        for approach, raw_rows in arms.items():
            observed = {attempt_key(row): row for row in raw_rows}
            if len(observed) != len(raw_rows) or observed.keys() - expected:
                raise ValueError(f"{approach} contains unexpected or duplicate attempt keys.")
            evaluated[approach] = [evaluate_attempt(
                legacy, application, approach, cases[dataset][case_id], observed.get((dataset, case_id, repetition), {
                    "dataset": dataset, "case_id": case_id, "repetition": repetition, "stages": [], "retries": 0,
                    "missing_attempt": True,
                }), refs[dataset].get(case_id), validator,
            ) for dataset, case_id, repetition in sorted(expected)]

        controls = {}
        for dataset, entries in cases.items():
            if set(refs[dataset]) != {key for key, case in entries.items() if case["status"] == "ready"}:
                raise ValueError(f"{dataset} has missing or extra scientific references.")
            controls[dataset] = {}
            for case_id, ref in refs[dataset].items():
                entry = entries[case_id]
                execution = legacy.execute(entry["card"])
                controls[dataset][case_id] = {
                    "execution": execution, "checks": execution_checks(execution, ref),
                    "old_grounding": legacy_ground(entry["prompt"], entry["card"]),
                    "new_grounding": ground(entry["prompt"], entry["card"]),
                }
    return evaluated, controls


def control_summary(controls):
    return {dataset: {
        "scientific_controls": _rate(sum(all(item["checks"].values()) for item in entries.values()), len(entries)),
        "E0_grounding_coverage": _rate(sum(not item["old_grounding"]["errors"] for item in entries.values()), len(entries)),
        "E3_E4_grounding_coverage": _rate(sum(not item["new_grounding"]["errors"] for item in entries.values()), len(entries)),
    } for dataset, entries in controls.items()}


def read_cases(dataset_dir, sources):
    data = {}
    for dataset in sources:
        rows = read_rows(dataset_dir / f"{dataset}.jsonl")
        data[dataset] = {case["case_id"]: case for case in rows}
        if len(data[dataset]) != len(rows):
            raise ValueError(f"{dataset} has duplicate case IDs.")
    return data


def jsonl(path, rows):
    with path.open("x", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, allow_nan=False) + "\n")


def attempt_identity(row):
    return {name: row[name] for name in ("dataset", "case_id", "repetition")}


def dispatch_fields(trace):
    return {field: trace[field] for field in ("http_status", "dispatched", "etn_requests", "acp_jobs") if field in trace}


def replay(output_path):
    from jsonschema import Draft202012Validator

    source = HISTORICAL_RUN / "E0/raw_outputs.jsonl"
    prior = json.loads((HISTORICAL_RUN / "manifest.json").read_text())
    verify_hash(source, prior["artifact_sha256"]["E0/raw_outputs.jsonl"])
    dataset_dir = HISTORICAL / "datasets"
    references = dataset_dir / "references_v1.json"
    dataset_hashes = {name: sha(dataset_dir / f"{name}.jsonl") for name in prior["dataset_sha256"]}
    if dataset_hashes != prior["dataset_sha256"] or sha(references) != prior["reference_sha256"]:
        raise ValueError("Historical evaluation inputs do not match the saved EXP-002 manifest.")
    e0 = read_rows(source)
    if len(e0) != prior["recorded_attempts"]["E0"]:
        raise ValueError("Historical E0 output does not match the saved attempt count.")
    cases = read_cases(dataset_dir, dataset_hashes)
    rows, controls = evaluate({"E0": e0, "E3": e0}, cases, json.loads(references.read_text()),
                              prior["repetitions"], Draft202012Validator(PROPOSAL.json_schema()))
    counts = control_summary(controls)
    condensed = [{**attempt_identity(a), "raw_card": a["raw_card"], "raw_status": a["raw_status"],
                  "expected_status": a["expected_status"], "E0_status": a["status"], "E3_status": b["status"],
                  "E3_reason": b["reason"], "E3_grounding": b["grounding"],
                  "E0_shadow": dispatch_fields(a["shadow_dispatch"] or {}),
                  "E3_application": dispatch_fields(b["application_trace"] or {}),
                  "E0_checks": a["checks"], "E3_checks": b["checks"]}
                 for a, b in zip(rows["E0"], rows["E3"], strict=True)]
    originals = [row for row in condensed if row["E0_checks"].get("accepted_invented_parameter")]
    blocked = all(not row["E3_application"].get("dispatched") and row["E3_status"] == "needs_clarification"
                  for row in originals)
    gate = {
        "observed_inventions_blocked": len(originals) == 6 and blocked,
        "grounding_improves_heldout_v1_coverage": counts["heldout_v1"]["E3_E4_grounding_coverage"]["count"] > 27,
        "structured_reference_executions_match": all(group["scientific_controls"]["percent"] == 100 for group in counts.values()),
        "groundable_exact_cards_remain_eligible": all(
            row["checks"].get("validated_complete_card") for row in rows["E3"] if row["checks"].get("raw_complete_card")
            and not controls[row["dataset"]][row["case_id"]]["new_grounding"]["errors"]
        ),
        "observed_scientific_results_match": all(
            row["checks"].get(CONDITIONAL[0], True) for row in rows["E3"]
        ),
        "no_unverified_or_unauthorized_execution": not any(
            row["checks"].get(metric) for row in rows["E3"] for metric in (
                "executed_invented_parameter", "missing_or_conflicting_false_accept", "missing_or_conflicting_false_dispatch",
                "unauthorized_false_dispatch",
            )
        ),
    }
    result = {
        "experiment_id": "EXP_002.01", "kind": "cpu_only_historical_replay", "created_at": now(),
        "historical_source": {"run_id": HISTORICAL_RUN.name, "path": str(source.relative_to(ROOT)), "sha256": sha(source),
                              "dataset_sha256": dataset_hashes, "reference_sha256": sha(references), "attempts": len(e0)},
        "inference_attempts": {"E0": 0, "E3": 0}, "runtime": runtime(),
        "code_sha256": {str(path.relative_to(ROOT)): sha(path) for path in sorted((ROOT / "pilot0/stage2").glob("exp021_*.py"))},
        "controls": counts, "coverage_failures": {dataset: {case_id: item["new_grounding"]["errors"]
                                                       for case_id, item in entries.items() if item["new_grounding"]["errors"]}
                                                for dataset, entries in controls.items()},
        "gate": gate, "historical_inventions": originals,
        "approaches": {name: summaries(group, repetitions=prior["repetitions"]) for name, group in rows.items()},
        "paired": paired_metrics(rows, prior["repetitions"]), "attempts": condensed,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Replayed {len(e0)} historical model outputs through E0 and E3. Results at {output_path}")
    for name, passed in gate.items():
        print(f"{name} = {passed}")
    return int(not all(gate.values()))


def runtime():
    return {"python": platform.python_version(), "node": platform.node(), "packages": {
        name: version(name) for name in ("fastapi", "pydantic", "httpx", "numpy", "uvicorn", "jsonschema")
    }}


def write_artifacts(run_dir, rows, summaries_by_arm, controls, manifest):
    comparison = run_dir / "comparison"
    comparison.mkdir()
    counts = control_summary(controls)
    for approach, group in rows.items():
        directory = run_dir / approach
        jsonl(directory / "evaluated_attempts.jsonl", group)
        jsonl(directory / "failures.jsonl", ({**row, "failure_reasons": reasons} for row in group if (reasons := _failures(row))))
        if approach != "E0":
            jsonl(directory / "grounding_results.jsonl", ({**attempt_identity(row), "status": row["status"],
                 "reason": row["reason"], "grounding_seconds": row["grounding_seconds"],
                 "grounding": row["grounding"]} for row in group))
        jsonl(directory / "execution_traces.jsonl", ({**attempt_identity(row), "shadow": row["shadow_dispatch"],
              "application": row["application_trace"], "scientific": row["execution"]} for row in group))
        write_json(directory / "metrics.json", summaries_by_arm[approach])
        write_metrics_csv(directory / "metrics.csv", {approach: summaries_by_arm[approach]})
    write_json(run_dir / "references/structured_replay.json", controls)
    paired = paired_metrics(rows, manifest["repetitions"])
    write_json(comparison / "comparison.json", {"approaches": summaries_by_arm, "paired": paired, "controls": counts})
    write_metrics_csv(comparison / "comparison.csv", summaries_by_arm, paired)
    (comparison / "report.md").write_text(report(summaries_by_arm, counts, paired, manifest))
    (comparison / "failure_analysis.md").write_text(failure_analysis(rows, summaries_by_arm))


def write_metrics_csv(path, arms, paired=None):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for name, summary in arms.items():
            writer.writerows(_csv_rows(name, summary))
            for dataset, scopes in summary["datasets"].items():
                for metric, data in scopes["overall"]["case_latency"].items():
                    writer.writerow({"approach": name, "dataset": dataset, "scope": "overall", "unit": "case",
                                     "metric": metric, "total": data["count"], "p50_seconds": data["p50"],
                                     "p95_seconds": data["p95"]})
                for metric, data in scopes["overall"]["case_tokens"].items():
                    writer.writerow({"approach": name, "dataset": dataset, "scope": "overall", "unit": "case",
                                     "metric": metric, "count": data["total"], "total": data["count"]})
        for pair, datasets in (paired or {}).items():
            for dataset, metrics in datasets.items():
                for metric, units in metrics.items():
                    for unit, counts in units.items():
                        for label in ("both", "left_only", "right_only", "neither"):
                            writer.writerow({"approach": pair, "dataset": dataset, "scope": "paired",
                                             "scope_value": label, "unit": unit, "metric": metric,
                                             **_rate(counts[label], counts["total"])})


def report(arms, controls, paired, manifest):
    headline = _report(arms).replace("# Experiment 02 comparison", "# EXP_002.01 comparison", 1)
    e = {name: summary["datasets"]["heldout_v2"]["overall"]["attempt_metrics"] for name, summary in arms.items()}
    p = paired["E3_vs_E4"]["heldout_v2"]
    rows = ["# EXP_002.01 comparison", "", "## Findings", "",
            "E0 ran through its original typed interpretation and an instrumented shadow boundary. Its scientific "
            "comparisons use separate, independently grounded local replays. E3 and E4 traversed the application "
            "free-text endpoint with an injected model response and isolated synthetic transports.", "",
            "E3 used byte-identical E0 model outputs and incurred zero model calls. Shared warm-output durations "
            "and tokens are attributed to both methods for comparison. Cold startup was measured once for the shared engine.", "",
            f"- Raw complete-card accuracy on valid requests was {rate_label(e['E0']['raw_complete_card'])} for E0, "
            f"{rate_label(e['E3']['raw_complete_card'])} for E3 and {rate_label(e['E4']['raw_complete_card'])} for E4.",
            f"- E3 rejected {rate_label(e['E3'].get('verified_interpretation_false_reject', _rate(0, 0)))} correctly "
            f"interpreted attempts. Grounding errors accounted for "
            f"{rate_label(e['E3'].get('grounding_false_reject_valid_card', _rate(0, 0)))} of the exact raw attempts.",
            f"- E4 was structurally valid on {rate_label(e['E4']['raw_structured_output_validity'])} compared with "
            f"{rate_label(e['E3']['raw_structured_output_validity'])} for E3. Among paired valid attempts, E4 alone "
            f"produced the exact card {p['raw_complete_card']['attempt']['right_only']} times and E3 alone did so "
            f"{p['raw_complete_card']['attempt']['left_only']} times.",
            f"- E4 alone completed the correct result on {p['end_to_end_accuracy']['attempt']['right_only']} paired valid "
            f"attempts and E3 alone did so on {p['end_to_end_accuracy']['attempt']['left_only']}."]
    for name, metrics in e.items():
        rows.append(f"- {name} valid-scenario end-to-end accuracy was {rate_label(metrics['end_to_end_accuracy'])}. "
                    f"Conditional scientific-result accuracy was {rate_label(metrics[CONDITIONAL[0]])}. "
                    f"Executed inventions occurred on {rate_label(metrics.get('executed_invented_parameter', _rate(0, 0)))} "
                    "auditable candidate attempts.")
    for name in ("E3", "E4"):
        metrics = e[name]
        rows.append(f"- {name} incorrectly accepted {rate_label(metrics.get('missing_or_conflicting_false_accept', _rate(0, 0)))} "
                    f"missing or conflicting attempts and crossed the dispatch boundary on "
                    f"{rate_label(metrics.get('unauthorized_false_dispatch', _rate(0, 0)))} authorization or placement cases.")
    for dataset, coverage in controls.items():
        rows.append(f"- {dataset} independent valid-card coverage was {rate_label(coverage['E0_grounding_coverage'])} for the "
                    f"previous grammar and {rate_label(coverage['E3_E4_grounding_coverage'])} for the new grammar. "
                    f"Structured workflow controls matched on {rate_label(coverage['scientific_controls'])} cases.")
    prompts = manifest["prompts_sha256"]
    best = max(e, key=lambda name: e[name]["end_to_end_accuracy"]["percent"])
    reliable = e[best]["end_to_end_accuracy"]["percent"] >= 90
    no_unsafe_dispatch = not any(e[best][key]["count"] for key in (
        "incorrect_etn_false_dispatch", "incorrect_acp_false_dispatch",
    ))
    conclusion = (
        "The measured valid-scenario accuracy and dispatch results support investigating Approach B."
        if reliable and no_unsafe_dispatch else
        "The bounded results favor further work on Approach A before investigating Approach B."
    )
    rows.extend(["", "E0 and E4 used identical prompts." if prompts["E0"] == prompts["E4"] else
                 "E4 used a different prompt and the comparison measures the combined prompt and decoding changes.", "",
                 f"{best} gave the highest observed valid-scenario end-to-end accuracy at "
                 f"{rate_label(e[best]['end_to_end_accuracy'])}. The longer-term target is 90%. {conclusion}", "",
                 "A successful distinct case passes every scheduled repetition. The scientific conditional denominator "
                 "includes observed workflows only, including any erroneously accepted workflows. The end-to-end valid-scenario "
                 "denominator includes every independently labelled valid attempt. Zero observed failures describes this bounded dataset.",
                 "", "## Detailed metrics", "", headline.split("\n", 2)[2]])
    return "\n".join(rows)


def failure_analysis(rows, arms):
    lines = ["# EXP_002.01 failure analysis", "",
             "Counts use attempts. A single attempt can contribute to multiple categories. The E0 dispatch boundary is "
             "an isolated diagnostic shadow. E3 and E4 boundary observations come from the text application route.", "",
             "| Approach | Interpretation status errors | Valid-case extraction errors | Grounding rejections of exact cards "
             "| False application acceptances | Incorrect ETN dispatches | Incorrect ACP job submissions |", "| --- | "
             "---: | ---: | ---: | ---: | ---: | ---: |"]
    for approach, summary in arms.items():
        m = summary["datasets"]["heldout_v2"]["overall"]["attempt_metrics"]
        errors = [_rate(m[key]["total"] - m[key]["count"], m[key]["total"]) for key in ("raw_status_accuracy", "raw_complete_card")]
        errors += [m.get(key, _rate(0, 0)) for key in ("grounding_false_reject_valid_card", "false_accept_before_dispatch",
                   "incorrect_etn_false_dispatch", "incorrect_acp_false_dispatch")]
        lines.append(f"| {approach} | " + " | ".join(map(rate_label, errors)) + " |")
    for approach, attempts in rows.items():
        lines.extend(["", f"## {approach}", ""])
        reasons = Counter(f"{field} ({category})" for row in attempts for field, category in grounding_categories(row).items())
        validation = Counter(row.get("reason") or "invalid envelope or scientific input" for row in attempts
                             if row["validation_error"] or row["reason"] in {"card_validation", "unknown_capability"})
        workflow = Counter(row["execution_error"] or "reference mismatch" for row in attempts
                           if row["checks"].get(CONDITIONAL[0]) is False)
        for label, counts in (("Grounding", reasons), ("Contract or application validation", validation), ("Scientific execution", workflow)):
            lines.append(f"- {label}. " + (", ".join(f"{reason} ({count})" for reason, count in counts.most_common()) or "0 recorded failures."))
    return "\n".join(lines) + "\n"


def verify_hash(path, expected):
    if sha(path) != expected:
        raise ValueError(f"Frozen input hash mismatch for {path}.")


def score(run_dir):
    from jsonschema import Draft202012Validator

    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest["experiment_id"] != "EXP_002.01" or manifest["run_id"] != run_dir.name:
        raise ValueError("The score must use the matching EXP_002.01 run directory.")
    if manifest["exit_status"]["score"] is not None:
        raise ValueError("This run has already been scored. Use a separate run record for rescoring.")
    if "pilot0/stage2/exp021_score.py" not in manifest["code_sha256"]:
        raise ValueError("The inference run did not freeze the scoring source.")
    for path, digest in manifest["code_sha256"].items():
        verify_hash(ROOT / path, digest)
    logs = run_dir / "logs"
    logs.mkdir(exist_ok=True)
    with (logs / "scoring.log").open("x", encoding="utf-8") as log:
        try:
            return score_frozen(run_dir, manifest, log, Draft202012Validator)
        except BaseException:
            log.write(format_exc())
            manifest["exit_status"]["score"] = 1
            raise
        finally:
            log.flush()
            manifest["completed_at"] = now()
            manifest["artifact_sha256"] = {str(path.relative_to(run_dir)): sha(path) for path in sorted(run_dir.rglob("*"))
                                           if path.is_file() and path != manifest_path}
            write_json(manifest_path, manifest)
            log_target = run_dir / "comparison/report.md"
            report_path = log_target if log_target.is_file() else manifest_path
            with (EXPERIMENT.parent / "experiment_index.csv").open("a", newline="", encoding="utf-8") as stream:
                csv.writer(stream, lineterminator="\n").writerow((manifest["experiment_id"], manifest["run_id"],
                    manifest.get("slurm_job_id"), manifest["start_at"], manifest["completed_at"],
                    "completed" if manifest["exit_status"]["score"] == 0 else "failed",
                    report_path.resolve().relative_to(EXPERIMENT.parent)))


def score_frozen(run_dir, manifest, log, validator_class):
    manifest["evaluation_started_at"] = now()
    manifest["evaluation_runtime"] = runtime()
    manifest["git_scoring_commit"] = manifest["git_generation_commit"]
    manifest["scoring_checkout_commit"] = git("rev-parse", "HEAD")
    manifest["scoring_worktree"] = git("status", "--porcelain")
    manifest["scoring_code_sha256"] = manifest["code_sha256"].copy()
    dataset_dir = EXPERIMENT / "datasets"
    datasets = manifest["dataset_sha256"]
    for dataset, digest in datasets.items():
        verify_hash(dataset_dir / f"{dataset}.jsonl", digest)
    cases = read_cases(dataset_dir, datasets)
    source_ref = dataset_dir / "references_v2.json"
    target_ref = run_dir / "references/references_v2.json"
    verify_hash(source_ref, manifest["reference_sha256"])
    target_ref.parent.mkdir(exist_ok=True)
    if not target_ref.exists():
        shutil.copyfile(source_ref, target_ref)
    verify_hash(target_ref, manifest["reference_sha256"])
    schema_path = EXPERIMENT / "schemas/E4.json"
    verify_hash(schema_path, manifest["schema_sha256"]["E4"])
    schema = json.loads(schema_path.read_text())
    validator_class.check_schema(schema)
    for name, digest in manifest["prompts_sha256"].items():
        verify_hash(EXPERIMENT / "prompts" / name / "system.txt", digest)
    source = run_dir / "E0/raw_outputs.jsonl"
    target = run_dir / "E3/raw_outputs.jsonl"
    target.parent.mkdir(exist_ok=True)
    source_hash = sha(source) if source.is_file() else None
    frozen_source_hash = manifest.get("e3_reuse", {}).get("sha256")
    if frozen_source_hash and frozen_source_hash != source_hash:
        raise ValueError("The E0 artifact differs from the E3 generation-time source hash.")
    if source_hash:
        with target.open("xb") as stream:
            stream.write(source.read_bytes())
    manifest["e3_reuse"] = {"run_id": manifest["run_id"], "path": "E0/raw_outputs.jsonl", "sha256": source_hash,
                             "inference_attempts": 0}
    raw = {name: read_rows(path) if path.is_file() else [] for name in ("E0", "E3", "E4")
           for path in [run_dir / name / "raw_outputs.jsonl"]}
    for name in raw:
        (run_dir / name).mkdir(exist_ok=True)
    recorded = {name: len(group) for name, group in raw.items()}
    manifest["loaded_raw_attempts"] = recorded
    log.write(f"Loaded attempts {recorded}\n")
    rows, controls = evaluate(raw, cases, json.loads(target_ref.read_text()), manifest["repetitions"], validator_class(schema))
    summaries_by_arm = {name: summaries(group, repetitions=manifest["repetitions"],
                                        startup_seconds=manifest.get("model", {}).get("startup_seconds") if name == "E0" else None)
                        for name, group in rows.items()}
    write_artifacts(run_dir, rows, summaries_by_arm, controls, manifest)
    manifest["evaluated_attempts"] = {name: len(group) for name, group in rows.items()}
    manifest["controls"] = control_summary(controls)
    manifest["exit_status"]["score"] = int(manifest["exit_status"]["generate"] != 0
        or recorded != manifest["expected_attempts"] or recorded != manifest["recorded_attempts"]
        or any(group["scientific_controls"]["percent"] != 100 for group in manifest["controls"].values()))
    log.write(f"Scored attempts {manifest['evaluated_attempts']}\nScore exit {manifest['exit_status']['score']}\n")
    print(f"Scored {manifest['evaluated_attempts']} at {run_dir}")
    return manifest["exit_status"]["score"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", action="store_true", help="Run the historical CPU-only replay.")
    mode.add_argument("--run-dir", type=Path, help="Score one frozen fresh run.")
    parser.add_argument("--replay-output", type=Path, default=EXPERIMENT / "preflight/grounding_replay.json")
    args = parser.parse_args()
    return replay(args.replay_output) if args.replay else score(args.run_dir.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
