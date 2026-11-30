"""Version 1 HTTP payloads for the temperature forecast scenario."""

from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, ValidationInfo, field_validator, model_validator

DEFAULT_INTERVAL_MINUTES = 15
HISTORY_DAYS = 30
MINUTES_PER_DAY = 24 * 60
MAX_HISTORY = HISTORY_DAYS * MINUTES_PER_DAY
MAX_HORIZON_MINUTES = 120

RoomId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")]
Horizon = Annotated[int, Field(ge=1, le=MAX_HORIZON_MINUTES)]
HistoryDays = Annotated[int, Field(ge=1, le=HISTORY_DAYS)]
SampleInterval = Annotated[int, Field(ge=1, le=MINUTES_PER_DAY)]
Temperature = Annotated[FiniteFloat, Field(ge=-80, le=100)]
Status = Literal["queued", "running", "completed", "failed"]


class ForecastSchedule(BaseModel):
    forecast_interval_minutes: Horizon = Field(
        default=DEFAULT_INTERVAL_MINUTES, description="Minutes between forecast points."
    )
    horizon_minutes: Horizon

    @field_validator("horizon_minutes")
    @classmethod
    def whole_intervals(cls, horizon: int, info: ValidationInfo) -> int:
        interval = info.data.get("forecast_interval_minutes")
        if interval and horizon % interval:
            raise ValueError("The horizon must be a multiple of the forecast interval.")
        return horizon

    @property
    def forecast_steps(self) -> int:
        return self.horizon_minutes // self.forecast_interval_minutes

    def forecast_times(self, last_reading: datetime) -> list[datetime]:
        interval = timedelta(minutes=self.forecast_interval_minutes)
        return [last_reading + step * interval for step in range(1, self.forecast_steps + 1)]


class Scenario(ForecastSchedule):
    template: Literal["room_temperature_forecast"] = "room_temperature_forecast"
    room_id: RoomId = "demo-room"
    horizon_minutes: Horizon = Field(default=60, validate_default=True)
    threshold_c: Temperature = 25.0
    history_days: HistoryDays = Field(default=HISTORY_DAYS, description="Days of history to request from ETN.")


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
    interval_minutes: SampleInterval | None = Field(
        default=None, description="Spacing of regular readings in minutes. Omit for irregular readings."
    )
    readings: list[Reading] = Field(min_length=2, max_length=MAX_HISTORY)

    @model_validator(mode="after")
    def check_timestamps(self):
        interval = timedelta(minutes=self.interval_minutes) if self.interval_minutes is not None else None
        for previous, current in zip(self.readings, self.readings[1:]):
            elapsed = current.at - previous.at
            if elapsed <= timedelta(0):
                raise ValueError("Readings must have strictly increasing timestamps.")
            if interval is not None and elapsed != interval:
                raise ValueError("Readings must match the declared interval, or omit it for irregular data.")
        return self


class ForecastJob(ForecastSchedule):
    run_id: UUID
    history: History


class ForecastPoint(BaseModel):
    at: AwareDatetime
    temperature_c: FiniteFloat


class Forecast(BaseModel):
    model: str
    training_windows: int = Field(gt=0)
    points: list[ForecastPoint] = Field(min_length=1, max_length=MAX_HORIZON_MINUTES)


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
    history_interval_minutes: SampleInterval | None = None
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
