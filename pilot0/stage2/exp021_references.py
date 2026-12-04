"""Reproduce the EXP_002.01 scientific references from manually labeled cards."""

import json
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from pilot0.contracts import INTERVAL, INTERVAL_MINUTES, Forecast, ForecastPoint
from pilot0.stage2.exp02_references import REFERENCE_PLANS, scientific_result
from pilot0.synthetic import history

DATASET = (
    Path(__file__).resolve().parents[2]
    / "results/EXP_002.01_grounded_interpretation/datasets/heldout_v2.jsonl"
)


def temperature_result(parameters):
    """Solve the frozen ridge specification by augmented least squares."""
    data = history()
    readings = data.readings
    indoor = np.array([reading.indoor_c for reading in readings])
    outdoor = np.array([reading.outdoor_c for reading in readings])
    lookback = 8
    steps = parameters["horizon_minutes"] // INTERVAL_MINUTES
    phase = np.array([reading.at.hour * 60 + reading.at.minute for reading in readings[lookback - 1:]])
    phase = 2 * np.pi * phase / 1440
    features = np.column_stack((
        sliding_window_view(indoor, lookback),
        sliding_window_view(outdoor, lookback),
        np.sin(phase),
        np.cos(phase),
    ))
    targets = sliding_window_view(indoor[lookback:], steps)
    train = features[:len(targets)]
    center, scale = train.mean(axis=0), train.std(axis=0)
    scale[scale == 0] = 1
    target_mean = targets.mean(axis=0)
    penalty_rows = np.sqrt(2.0) * np.eye(train.shape[1])
    ridge_weights = np.linalg.lstsq(
        np.vstack(((train - center) / scale, penalty_rows)),
        np.vstack((targets - target_mean, np.zeros((train.shape[1], steps)))),
        rcond=None,
    )[0]
    prediction = ((features[-1] - center) / scale) @ ridge_weights + target_mean
    forecast = Forecast(
        model="autoregressive-ridge-v1",
        training_windows=len(train),
        points=[
            ForecastPoint(at=readings[-1].at + step * INTERVAL, temperature_c=round(float(value), 2))
            for step, value in enumerate(prediction, start=1)
        ],
    )
    peak = max(point.temperature_c for point in forecast.points)
    return {
        "dataset_id": data.dataset_id,
        "reading_count": len(readings),
        "recent_observations": [reading.model_dump(mode="json") for reading in readings[-12:]],
        "forecast": forecast.model_dump(mode="json"),
        "peak_c": peak,
        "exceeds_threshold": peak > parameters["threshold_c"],
    }


def build_references(dataset=DATASET):
    references = {}
    with dataset.open(encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            if row["status"] != "ready":
                continue
            card = row["card"]
            scenario_id, parameters = card["scenario_id"], card["parameters"]
            placement, workflow = REFERENCE_PLANS[scenario_id]
            result = (
                temperature_result(parameters)
                if scenario_id == "room_temperature_forecast"
                else scientific_result(scenario_id, parameters)
            )
            references[row["case_id"]] = {"workflow": list(workflow), "placement": placement, "result": result}
    return {dataset.stem: references}


if __name__ == "__main__":
    print(json.dumps(build_references(), indent=2))
