"""Fit an autoregressive ridge model once and forecast all requested lead times."""

import math
from datetime import timedelta

import numpy as np

from pilot0.contracts import Forecast, ForecastJob, ForecastPoint, Reading

LOOKBACK = 8
RIDGE_ALPHA = 2.0


class ForecastInputError(ValueError):
    """The reference model cannot train at the requested resolution."""


def training_readings(request: ForecastJob) -> list[Reading]:
    history = request.history
    if history.interval_minutes == request.forecast_interval_minutes:
        return history.readings

    last = history.readings[-1].at
    seconds = request.forecast_interval_minutes * 60
    offsets = np.array([(point.at - last).total_seconds() for point in history.readings])
    # Use the latest segment with observations close enough to interpolate.
    gaps = np.flatnonzero(np.diff(offsets) > seconds)
    start = gaps[-1] + 1 if gaps.size else 0
    intervals = int(-offsets[start] // seconds)
    grid = np.arange(-intervals, 1) * seconds
    indoor = np.interp(grid, offsets, [point.indoor_c for point in history.readings])
    outdoor = np.interp(grid, offsets, [point.outdoor_c for point in history.readings])
    return [
        Reading(at=last + timedelta(seconds=float(offset)), indoor_c=inside, outdoor_c=outside)
        for offset, inside, outside in zip(grid, indoor, outdoor)
    ]


def fit_forecast(request: ForecastJob) -> Forecast:
    readings = training_readings(request)
    steps = request.forecast_steps
    if len(readings) < LOOKBACK + steps:
        raise ForecastInputError(
            f"The reference ACP needs {LOOKBACK + steps} consecutive training samples at "
            f"{request.forecast_interval_minutes}-minute resolution. Request a longer history, "
            "use a coarser forecast interval, or supply denser ETN data."
        )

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
            ForecastPoint(at=at, temperature_c=round(float(value), 2))
            for at, value in zip(request.forecast_times(readings[-1].at), prediction)
        ],
    )
