"""Version 1 HTTP payloads for the temperature forecast scenario."""

from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, model_validator

INTERVAL_MINUTES = 15
HISTORY_DAYS = 30
SAMPLES_PER_DAY = 24 * 60 // INTERVAL_MINUTES
MIN_HISTORY = 7 * SAMPLES_PER_DAY
MAX_HISTORY = HISTORY_DAYS * SAMPLES_PER_DAY
INTERVAL = timedelta(minutes=INTERVAL_MINUTES)

RoomId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")]
Horizon = Annotated[int, Field(ge=15, le=120, multiple_of=15)]
Temperature = Annotated[FiniteFloat, Field(ge=-80, le=100)]
Status = Literal["queued", "running", "completed", "failed"]


class Scenario(BaseModel):
    template: Literal["room_temperature_forecast"] = "room_temperature_forecast"
    room_id: RoomId = "demo-room"
    horizon_minutes: Horizon = 60
    threshold_c: Temperature = 25.0


class ScenarioPrompt(BaseModel):
    prompt: str = Field(min_length=1, max_length=600)


class Reading(BaseModel):
    at: AwareDatetime
    indoor_c: Temperature
    outdoor_c: Temperature


class History(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=128)
    room_id: RoomId
    synthetic: Literal[True]
    interval_minutes: Literal[15]
    readings: list[Reading] = Field(min_length=MIN_HISTORY, max_length=MAX_HISTORY)

    @model_validator(mode="after")
    def evenly_spaced(self):
        for previous, current in zip(self.readings, self.readings[1:]):
            if current.at - previous.at != INTERVAL:
                raise ValueError("Readings must be ordered at 15-minute intervals without gaps.")
        return self


class ForecastJob(BaseModel):
    run_id: UUID
    horizon_minutes: Horizon
    history: History


class ForecastPoint(BaseModel):
    at: AwareDatetime
    temperature_c: FiniteFloat


class Forecast(BaseModel):
    model: str
    training_windows: int = Field(gt=0)
    points: list[ForecastPoint] = Field(min_length=1, max_length=8)


class Job(BaseModel):
    id: UUID
    run_id: UUID
    status: Status
    result: Forecast | None = None
    error: str | None = None


class PartnerCall(BaseModel):
    service: Literal["ETN", "ACP"]
    method: Literal["GET", "POST"]
    path: str
    status_code: int | None = None
    elapsed_ms: int | None = None


class RunEvent(BaseModel):
    at: AwareDatetime
    stage: str
    message: str
    call: PartnerCall | None = None


class RunResult(BaseModel):
    dataset_id: str
    reading_count: int
    recent_observations: list[Reading]
    forecast: Forecast
    peak_c: FiniteFloat
    exceeds_threshold: bool


class Run(BaseModel):
    id: UUID
    scenario: Scenario
    status: Status
    stage: str
    events: list[RunEvent]
    acp_job_id: UUID | None = None
    result: RunResult | None = None
    error: str | None = None
