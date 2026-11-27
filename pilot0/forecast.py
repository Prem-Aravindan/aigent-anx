"""Fit an autoregressive ridge model once and forecast all requested lead times."""

import math

import numpy as np

from pilot0.contracts import Forecast, ForecastJob, ForecastPoint, INTERVAL, INTERVAL_MINUTES

LOOKBACK = 8
RIDGE_ALPHA = 2.0


def fit_forecast(request: ForecastJob) -> Forecast:
    readings = request.history.readings
    steps = request.horizon_minutes // INTERVAL_MINUTES

    def features(end):
        window = readings[end - LOOKBACK + 1:end + 1]
        at = window[-1].at
        fraction = (at.hour * 60 + at.minute) / 1440
        phase = math.tau * fraction
        return [
            *(sample.indoor_c for sample in window),
            *(sample.outdoor_c for sample in window),
            math.sin(phase),
            math.cos(phase),
        ]

    end_indices = range(LOOKBACK - 1, len(readings) - steps)
    inputs = np.array([features(end) for end in end_indices])
    targets = np.array([
        [sample.indoor_c for sample in readings[end + 1:end + 1 + steps]]
        for end in end_indices
    ])
    mean = inputs.mean(axis=0)
    scale = inputs.std(axis=0)
    scale[scale == 0] = 1
    normalized = (inputs - mean) / scale
    target_mean = targets.mean(axis=0)
    penalty = RIDGE_ALPHA * np.eye(inputs.shape[1])
    weights = np.linalg.solve(normalized.T @ normalized + penalty, normalized.T @ (targets - target_mean))
    latest = (np.array(features(len(readings) - 1)) - mean) / scale
    prediction = latest @ weights + target_mean

    return Forecast(
        model="autoregressive-ridge-v1",
        training_windows=len(inputs),
        points=[
            ForecastPoint(at=readings[-1].at + step * INTERVAL, temperature_c=round(float(value), 2))
            for step, value in enumerate(prediction, start=1)
        ],
    )
