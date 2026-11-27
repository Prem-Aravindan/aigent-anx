"""Reference ETN. A partner can implement the same read-only API."""

from fastapi import Depends, FastAPI, HTTPException, Query

from pilot0.contracts import HISTORY_DAYS, MIN_HISTORY, History, RoomId, SAMPLES_PER_DAY
from pilot0.runtime import require_token
from pilot0.synthetic import ROOM, history

app = FastAPI(title="Reference ETN", version="1.0.0")


@app.get("/healthz")
def health():
    return {"status": "ok", "service": "etn"}


@app.get(
    "/api/v1/rooms/{room_id}/history",
    response_model=History,
    dependencies=[Depends(require_token("ETN_API_TOKEN"))],
)
def read_history(
    room_id: RoomId, days: int = Query(default=HISTORY_DAYS, ge=MIN_HISTORY // SAMPLES_PER_DAY, le=HISTORY_DAYS)
):
    if room_id != ROOM:
        raise HTTPException(404, "Room was not found on this ETN.")
    dataset = history()
    return dataset.model_copy(update={"readings": dataset.readings[-days * SAMPLES_PER_DAY:]})
