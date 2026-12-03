"""Reference ETN. A partner can implement the same read-only API."""

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError

from pilot0.contracts import HISTORY_DAYS, MIN_HISTORY, History, RoomId, SAMPLES_PER_DAY
from pilot0.runtime import require_token
from pilot0.stage2.http import experimental_validation_error
from pilot0.stage2.scenarios import (
    PREFIX, Cyp2c9Input, Cyp2c9Result, HeartRateInput, HeartRateResult,
    annotate_cyp2c9, calculate_heart_rate,
)
from pilot0.synthetic import ROOM, history

app = FastAPI(title="Reference ETN", version="1.0.0")
app.add_exception_handler(RequestValidationError, experimental_validation_error)
experimental_auth = Depends(require_token("ETN_API_TOKEN"))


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


@app.post(PREFIX + "/heart-rate", response_model=HeartRateResult, dependencies=[experimental_auth])
def local_heart_rate(parameters: HeartRateInput):
    return calculate_heart_rate(parameters)


@app.post(PREFIX + "/cyp2c9", response_model=Cyp2c9Result, dependencies=[experimental_auth])
def local_cyp2c9(parameters: Cyp2c9Input):
    return annotate_cyp2c9(parameters)
