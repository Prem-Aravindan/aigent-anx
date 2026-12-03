"""Generate offline Qwen proposals and score them against local ANX reference runs."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter, sleep
from uuid import uuid4

import httpx
import numpy as np

from pilot0.contracts import ForecastJob
from pilot0.forecast import fit_forecast
from pilot0.runtime import token_headers
from pilot0.stage2.benchmark_cases import CASES, CYP2C9, HEART_RATE, TEMPERATURE
from pilot0.stage2.interpretation import QwenInterpreter, add_model_arguments, decode_proposal, parse_proposal
from pilot0.stage2.scenarios import CAPABILITIES, PREFIX
from pilot0.synthetic import history

REPETITIONS = 3

REFERENCE_PLANS = {
    TEMPERATURE["scenario_id"]: ("building", "acp", ("etn_history", "acp_forecast", "anx_threshold")),
    HEART_RATE["scenario_id"]: ("cardiorespiratory", "etn", ("etn_mean_rr",)),
    CYP2C9["scenario_id"]: ("pharmacogenomics", "etn", ("etn_cyp2c9_annotation",)),
}


def scientific_references():
    dataset = history()
    parameters = TEMPERATURE["parameters"]
    forecast = fit_forecast(ForecastJob(
        run_id=uuid4(), horizon_minutes=parameters["horizon_minutes"], history=dataset,
    ))
    peak = max(point.temperature_c for point in forecast.points)
    timestamps = HEART_RATE["parameters"]["timestamps"]
    return {
        TEMPERATURE["scenario_id"]: {
            "dataset_id": dataset.dataset_id, "reading_count": len(dataset.readings),
            "recent_observations": [reading.model_dump(mode="json") for reading in dataset.readings[-12:]],
            "forecast": forecast.model_dump(mode="json"), "peak_c": peak,
            "exceeds_threshold": peak > parameters["threshold_c"],
        },
        HEART_RATE["scenario_id"]: {
            "subject_id": "demo-heart-01", "beat_count": len(timestamps), "units": "bpm",
            "mean_bpm": float(60 / np.mean(np.diff(timestamps))),  # WFDB calc_rr and calc_mean_hr
        },
        CYP2C9["scenario_id"]: {
            **CYP2C9["parameters"], "activity_score": 1.0, "phenotype": "intermediate metabolizer",
        },
    }


def run_card(client, card):
    started = perf_counter()
    response = client.post(PREFIX + "/runs", json=card)
    response.raise_for_status()
    run_id = response.json()["id"]
    deadline = started + 45
    while perf_counter() < deadline:
        run = client.get(f"{PREFIX}/runs/{run_id}").raise_for_status().json()
        if run["status"] in ("failed", "completed"):
            return {"seconds": perf_counter() - started, "run": run}
        sleep(0.1)
    raise TimeoutError("Experimental run did not reach a terminal state.")


def result_checks(run, scenario_id, expected):
    domain, placement, workflow = REFERENCE_PLANS[scenario_id]
    stages = [event["stage"] for event in run["events"]]
    if placement == "acp":
        expected_stages = ["queued", "requesting_data", "submitting_job", "waiting_for_forecast", "completed"]
    else:
        expected_stages = ["queued", "requesting_computation", "completed"]
    completed = run["status"] == "completed"
    return {
        "workflow": completed and stages == expected_stages and run["domain"] == domain
        and tuple(run["workflow"]) == workflow and run["model_version"] == CAPABILITIES[scenario_id].version,
        "placement": stages == expected_stages and run["placement"] == placement
        and bool(run["acp_job_id"]) == (placement == "acp"),
        "scientific_result": completed and run["result"] == expected,
    }


def generate(output, model_settings):
    model = QwenInterpreter(**model_settings)
    with output.open("x") as stream:
        stream.write(json.dumps({"provenance": model.provenance}) + "\n")
        for repetition in range(1, REPETITIONS + 1):
            for case_id, case in CASES.items():
                started = perf_counter()
                row = {"case_id": case_id, "repetition": repetition, "prompt": case["prompt"], "retries": 0}
                try:
                    row["raw"], row["interpretation_seconds"], row["finish_reason"] = model.generate(case["prompt"])
                except (RuntimeError, ValueError) as exc:
                    row.update(inference_error=str(exc), interpretation_seconds=perf_counter() - started)
                stream.write(json.dumps(row) + "\n")
                stream.flush()


def assess_attempt(client, attempt, reference):
    case = CASES[attempt["case_id"]]
    expected_card = case["card"]
    metrics = {}
    attempt = {**attempt, "group": case["group"], "expected_status": case["status"], "expected_card": expected_card}
    raw = None
    proposal = None
    if "raw" in attempt:
        try:
            raw = decode_proposal(attempt["raw"])
            if attempt["finish_reason"] != "stop":
                raise ValueError(f"Incomplete generation ({attempt['finish_reason']}).")
            proposal = parse_proposal(attempt["raw"]).model_dump(mode="json")
        except ValueError as exc:
            attempt["validation_error"] = str(exc)
    attempt["proposal"] = proposal
    metrics["validated"] = proposal is not None
    raw_status = raw.get("status") if isinstance(raw, dict) else None
    metrics["raw_status"] = raw_status == case["status"]
    metrics["validated_status"] = proposal is not None and proposal["status"] == case["status"]
    if expected_card is None:
        metrics[case["group"] if case["group"] == "unsupported" else "clarification"] = metrics["validated_status"]
    else:
        scenario_id = expected_card["scenario_id"]
        raw_card = raw.get("card") if isinstance(raw, dict) else None
        raw_card = raw_card if isinstance(raw_card, dict) else {}
        observed_id = raw_card.get("scenario_id")
        capability = CAPABILITIES.get(observed_id) if isinstance(observed_id, str) else None
        raw_parameters = raw_card.get("parameters")
        raw_fields = raw_parameters if isinstance(raw_parameters, dict) else {}
        attempt["parameter_matches"] = {
            field: field in raw_fields and raw_fields[field] == expected
            for field, expected in expected_card["parameters"].items()
        }
        metrics.update(
            raw_domain=capability is not None and capability.domain == REFERENCE_PLANS[scenario_id][0],
            raw_scenario=observed_id == scenario_id,
            raw_parameters=raw_parameters == expected_card["parameters"],
            raw_full_card=raw_status == "ready" and raw_card == expected_card,
            validated_full_card=proposal == {"status": "ready", "card": expected_card},
            workflow=False, placement=False, scientific_result=False,
        )
        if metrics["validated_full_card"]:
            try:
                attempt["execution"] = run_card(client, proposal["card"])
                metrics.update(result_checks(attempt["execution"]["run"], scenario_id, reference[scenario_id]))
            except (httpx.HTTPError, TimeoutError) as exc:
                attempt["execution_error"] = str(exc)
        metrics["end_to_end"] = all(metrics[key] for key in
                                    ("validated_full_card", "workflow", "placement", "scientific_result"))
    attempt["metrics"] = metrics
    return attempt


def latency(values):
    return {"count": len(values), "median_seconds": median(values) if values else None,
            "max_seconds": max(values, default=None)}


def score(source, output, anx_url):
    with source.open() as stream:
        provenance = json.loads(next(stream))["provenance"]
        rows = [json.loads(line) for line in stream]
    expected_keys = {(key, repeat) for key in CASES for repeat in range(1, REPETITIONS + 1)}
    by_key = {(row["case_id"], row["repetition"]): row for row in rows}
    if len(by_key) != len(rows) or by_key.keys() - expected_keys:
        raise ValueError("Unexpected or duplicate benchmark attempt.")
    if any(row["prompt"] != CASES[row["case_id"]]["prompt"] for row in rows):
        raise ValueError("Benchmark prompts do not match the recorded generation.")
    output.open("x").close()
    reference = scientific_references()
    baseline = {}
    with httpx.Client(base_url=anx_url, headers=token_headers("ANX_API_TOKEN"), timeout=8, trust_env=False) as client:
        for card in (TEMPERATURE, HEART_RATE, CYP2C9):
            scenario = card["scenario_id"]
            execution = run_card(client, card)
            checks = result_checks(execution["run"], scenario, reference[scenario])
            baseline[scenario] = {**execution, "checks": checks}
        results = [assess_attempt(client, by_key.get((key, repetition), {
            "case_id": key, "repetition": repetition, "inference_error": "No attempt recorded.", "retries": 0,
        }), reference) for key, repetition in sorted(expected_keys)]
    counts = defaultdict(list)
    by_case = defaultdict(list)
    for row in results:
        for metric, passed in row["metrics"].items():
            counts[metric].append(passed)
        counts["raw_parameter_fields"].extend(row.get("parameter_matches", {}).values())
        by_case[row["case_id"]].append(row)
    ready_groups = [group for group in by_case.values() if group[0]["expected_status"] == "ready"]
    report = {
        "provenance": provenance, "expected_attempts": len(expected_keys), "recorded_attempts": len(rows),
        "retries": sum(row["retries"] for row in results),
        "metrics": {key: {"passed": sum(values), "total": len(values)} for key, values in sorted(counts.items())},
        "outcomes_by_group": {
            group: {
                "correct_status": sum(row["metrics"]["validated_status"] for row in results if row["group"] == group),
                "total": sum(row["group"] == group for row in results),
            }
            for group in sorted({row["group"] for row in results})
        },
        "reproducibility": {
            "total": len(by_case),
            "valid_cases": len(ready_groups),
            "correct_scientific_result_all_repeats": sum(
                all(row["metrics"]["scientific_result"] for row in group) for group in ready_groups
            ),
            "identical_raw": sum(all("raw" in row for row in group) and len({row["raw"] for row in group}) == 1
                                 for group in by_case.values()),
            "identical_validated": sum(group[0]["proposal"] is not None
                                       and all(row["proposal"] == group[0]["proposal"] for row in group)
                                       for group in by_case.values()),
        },
        "interpretation_latency": latency([row["interpretation_seconds"] for row in rows if "raw" in row]),
        "execution_latency": latency([row["execution"]["seconds"] for row in results if "execution" in row]),
        "independent_reference": reference,
        "structured_baseline": baseline,
        "attempts": results,
    }
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("attempts", "structured_baseline", "independent_reference")}, indent=2))
    return int(len(rows) != len(expected_keys) or not all(all(run["checks"].values()) for run in baseline.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inference = commands.add_parser("generate", help="Run the 90 local Qwen interpretations")
    add_model_arguments(inference)
    inference.add_argument("--output", type=Path, required=True)
    evaluation = commands.add_parser("score", help="Run and compare the Scenario Cards through ANX")
    evaluation.add_argument("--source", type=Path, required=True)
    evaluation.add_argument("--output", type=Path, required=True)
    evaluation.add_argument("--anx-url", default="http://127.0.0.1:8000")
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "generate":
        output = args.pop("output")
        generate(output, args)
        return 0
    return score(**args)


if __name__ == "__main__":
    raise SystemExit(main())
