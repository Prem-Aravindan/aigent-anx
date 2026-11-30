"""Repeatable synthetic indoor and outdoor sensor readings for one room."""

import math
from datetime import UTC, datetime, timedelta
from functools import cache
from random import Random

from pilot0.contracts import DEFAULT_INTERVAL_MINUTES, MAX_HISTORY, History, Reading

ROOM = "demo-room"
DATASET = "synthetic-temperature-v1"


@cache
def history(interval_minutes=DEFAULT_INTERVAL_MINUTES):
    rng = Random(42)
    origin = datetime(2026, 10, 1, 14, tzinfo=UTC)
    end = origin + timedelta(minutes=MAX_HISTORY - DEFAULT_INTERVAL_MINUTES)
    interval = timedelta(minutes=interval_minutes)
    count = (MAX_HISTORY + interval_minutes - 1) // interval_minutes
    start = end - (count - 1) * interval
    response = 1 - 0.9 ** (interval_minutes / DEFAULT_INTERVAL_MINUTES)
    inside = 22.5
    readings = []
    for index in range(count):
        at = start + index * interval
        day = (at - origin) / timedelta(days=1)
        hour = at.hour + at.minute / 60
        daily_cycle = math.cos(math.tau * (hour - 15) / 24)
        warm_spells = 4 * math.sin(math.tau * day / 9) + 5 * math.exp(-((day - 30) / 2.3) ** 2)
        outside = 22 + 6 * daily_cycle + warm_spells + rng.gauss(0, 0.45)
        equilibrium = 21 + 0.41 * (outside - 17) + (0.7 if 9 <= hour < 18 else 0)
        inside += response * (equilibrium - inside) + rng.gauss(0, 0.08)
        readings.append(Reading(at=at, indoor_c=round(inside, 2), outdoor_c=round(outside, 2)))
    dataset_id = DATASET if interval_minutes == DEFAULT_INTERVAL_MINUTES else f"{DATASET}-{interval_minutes}min"
    return History(
        dataset_id=dataset_id, room_id=ROOM, synthetic=True, interval_minutes=interval_minutes, readings=readings
    )
