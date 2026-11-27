"""Repeatable synthetic indoor and outdoor sensor readings for one room."""

import math
from datetime import UTC, datetime
from functools import cache
from random import Random

from pilot0.contracts import History, INTERVAL, MAX_HISTORY, Reading, SAMPLES_PER_DAY

ROOM = "demo-room"
DATASET = "synthetic-temperature-v1"


@cache
def history():
    rng = Random(42)
    start = datetime(2026, 10, 1, 14, tzinfo=UTC)
    inside = 22.5
    readings = []
    for index in range(MAX_HISTORY):
        at = start + index * INTERVAL
        day = index / SAMPLES_PER_DAY
        hour = at.hour + at.minute / 60
        daily_cycle = math.cos(math.tau * (hour - 15) / 24)
        warm_spells = 4 * math.sin(math.tau * day / 9) + 5 * math.exp(-((day - 30) / 2.3) ** 2)
        outside = 22 + 6 * daily_cycle + warm_spells + rng.gauss(0, 0.45)
        equilibrium = 21 + 0.41 * (outside - 17) + (0.7 if 9 <= hour < 18 else 0)
        inside += 0.1 * (equilibrium - inside) + rng.gauss(0, 0.08)
        readings.append(Reading(at=at, indoor_c=round(inside, 2), outdoor_c=round(outside, 2)))
    return History(dataset_id=DATASET, room_id=ROOM, synthetic=True, interval_minutes=15, readings=readings)
