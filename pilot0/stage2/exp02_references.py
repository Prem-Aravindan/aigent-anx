"""Reproduce the frozen Experiment 02 reference outputs without Qwen or ANX."""

import json
from fractions import Fraction
from pathlib import Path
from uuid import UUID

from pilot0.contracts import ForecastJob
from pilot0.forecast import fit_forecast
from pilot0.synthetic import history

DATASETS = Path(__file__).resolve().parents[2] / "results/EXP-002_interpretation_optimization/datasets"

REFERENCE_PLANS = {
    "room_temperature_forecast": ("acp", ("etn_history", "acp_forecast", "anx_threshold")),
    "heart_rate_from_beats": ("etn", ("etn_mean_rr",)),
    "cyp2c9_phenotype": ("etn", ("etn_cyp2c9_annotation",)),
}

# CPIC 2020 CYP2C9 and NSAID guideline, Table 1.
# https://files.cpicpgx.org/data/guideline/publication/NSAID/2020/32189324.pdf#page=2
ALLELE_ACTIVITY = {"*1": 1.0, "*2": 0.5, "*3": 0.0}
METABOLIZER_CLASS = {
    2.0: "normal metabolizer",
    1.5: "intermediate metabolizer",
    1.0: "intermediate metabolizer",
    0.5: "poor metabolizer",
    0.0: "poor metabolizer",
}


def scientific_result(scenario_id, parameters):
    if scenario_id == "room_temperature_forecast":
        dataset = history()
        forecast = fit_forecast(ForecastJob(
            run_id=UUID(int=0), horizon_minutes=parameters["horizon_minutes"], history=dataset,
        ))
        peak = max(point.temperature_c for point in forecast.points)
        return {
            "dataset_id": dataset.dataset_id, "reading_count": len(dataset.readings),
            "recent_observations": [reading.model_dump(mode="json") for reading in dataset.readings[-12:]],
            "forecast": forecast.model_dump(mode="json"), "peak_c": peak,
            "exceeds_threshold": peak > parameters["threshold_c"],
        }
    if scenario_id == "heart_rate_from_beats":
        # WFDB calc_rr and calc_mean_hr compute 60 / mean RR in seconds.
        # The sum of adjacent intervals is the elapsed time between the first and last beat.
        # https://wfdb.readthedocs.io/en/latest/processing.html#heart-rate
        timestamps = parameters["timestamps"]
        elapsed = Fraction(str(timestamps[-1])) - Fraction(str(timestamps[0]))
        return {
            "subject_id": parameters["subject_id"], "beat_count": len(timestamps),
            "units": "bpm", "mean_bpm": float(60 * (len(timestamps) - 1) / elapsed),
        }
    if scenario_id == "cyp2c9_phenotype":
        score = sum(ALLELE_ACTIVITY[allele] for allele in parameters["diplotype"].split("/"))
        return {**parameters, "activity_score": score, "phenotype": METABOLIZER_CLASS[score]}
    raise ValueError(f"No independent reference for {scenario_id!r}.")


def build_references(dataset_dir=DATASETS):
    references = {}
    for stem in ("regression_v1", "heldout_v1"):
        expected = {}
        with (dataset_dir / f"{stem}.jsonl").open(encoding="utf-8") as file:
            for line in file:
                row = json.loads(line)
                if row["status"] != "ready":
                    continue
                scenario_id = row["card"]["scenario_id"]
                placement, workflow = REFERENCE_PLANS[scenario_id]
                expected[row["case_id"]] = {
                    "workflow": list(workflow),
                    "placement": placement,
                    "result": scientific_result(scenario_id, row["card"]["parameters"]),
                }
        references[stem] = expected
    return references


if __name__ == "__main__":
    print(json.dumps(build_references(), indent=2))
