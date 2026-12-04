"""Reference ETN. A partner can implement the same read-only API."""

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import TypeAdapter

from pilot0.contracts import DEFAULT_INTERVAL_MINUTES, HISTORY_DAYS, MINUTES_PER_DAY, History, RoomId, SampleInterval
from pilot0.runtime import read_settings, require_token
from pilot0.synthetic import ROOM, history

app = FastAPI(title="Reference ETN", version="1.0.0")
settings = read_settings()
sample_interval = TypeAdapter(SampleInterval).validate_python(
    settings.get("ETN_INTERVAL_MINUTES") or DEFAULT_INTERVAL_MINUTES
)


@app.get("/healthz")
def health():
    return {"status": "ok", "service": "etn"}


@app.get(
    "/api/v1/rooms/{room_id}/history",
    response_model=History,
    dependencies=[Depends(require_token(settings.get("ETN_API_TOKEN")))],
)
def read_history(
    room_id: RoomId, days: Annotated[int, Query(ge=1, le=HISTORY_DAYS)] = HISTORY_DAYS
):
    if room_id != ROOM:
        raise HTTPException(404, "Room was not found on this ETN.")
    count = (days * MINUTES_PER_DAY + sample_interval - 1) // sample_interval
    if count < 2:
        raise HTTPException(422, "Request a longer window for this ETN sampling interval.")
    dataset = history(sample_interval)
    return dataset.model_copy(update={"readings": dataset.readings[-count:]})
