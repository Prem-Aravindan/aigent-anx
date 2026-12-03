"""Typed Scenario Cards and the allowlisted Approach A workflow registry."""

from dataclasses import dataclass
from math import isfinite
from statistics import mean
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from pilot0.contracts import Horizon, RunEvent, RunResult, Status, Temperature
from pilot0.synthetic import DATASET

PREFIX = "/api/experimental/v1"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class TemperatureInput(Contract):
    room_id: Literal["demo-room"]
    horizon_minutes: Horizon
    threshold_c: Temperature


class HeartRateInput(Contract):
    subject_id: Literal["demo-heart-01"]
    units: Literal["seconds"]
    timestamps: list[FiniteFloat] = Field(min_length=2, max_length=10000)

    @model_validator(mode="after")
    def valid_intervals(self):
        if self.timestamps[0] < 0:
            raise ValueError("Elapsed timestamps must be nonnegative.")
        if any(current <= previous for previous, current in zip(self.timestamps, self.timestamps[1:])):
            raise ValueError("Timestamps must be strictly increasing.")
        mean_interval = (self.timestamps[-1] - self.timestamps[0]) / (len(self.timestamps) - 1)
        if mean_interval == 0 or not isfinite(60 / mean_interval):
            raise ValueError("Mean heart rate must be finite.")
        return self


Diplotype = Literal["*1/*1", "*1/*2", "*1/*3", "*2/*1", "*2/*2",
                   "*2/*3", "*3/*1", "*3/*2", "*3/*3"]
Phenotype = Literal["normal metabolizer", "intermediate metabolizer", "poor metabolizer"]


class Cyp2c9Input(Contract):
    sample_id: Literal["demo-pgx-01"]
    gene: Literal["CYP2C9"]
    diplotype: Diplotype


class HeartRateResult(Contract):
    subject_id: Literal["demo-heart-01"]
    beat_count: int = Field(ge=2, le=10000)
    units: Literal["bpm"]
    mean_bpm: FiniteFloat = Field(gt=0)


class Cyp2c9Result(Cyp2c9Input):
    activity_score: FiniteFloat
    phenotype: Phenotype

    @model_validator(mode="after")
    def valid_annotation(self):
        if (self.activity_score, self.phenotype) != cpic_annotation(self.diplotype):
            raise ValueError("Annotation disagrees with the registered CPIC mapping.")
        return self


class TemperatureCard(Contract):
    scenario_id: Literal["room_temperature_forecast"]
    parameters: TemperatureInput


class HeartRateCard(Contract):
    scenario_id: Literal["heart_rate_from_beats"]
    parameters: HeartRateInput


class Cyp2c9Card(Contract):
    scenario_id: Literal["cyp2c9_phenotype"]
    parameters: Cyp2c9Input


ScenarioCard = Annotated[TemperatureCard | HeartRateCard | Cyp2c9Card, Field(discriminator="scenario_id")]

# CPIC 2020 NSAID guideline, Table 1, limited to *1, *2, and *3.
CPIC_TABLE = {
    "*1/*1": (2.0, "normal metabolizer"),
    "*1/*2": (1.5, "intermediate metabolizer"),
    "*1/*3": (1.0, "intermediate metabolizer"),
    "*2/*2": (1.0, "intermediate metabolizer"),
    "*2/*3": (0.5, "poor metabolizer"),
    "*3/*3": (0.0, "poor metabolizer"),
}


def cpic_annotation(diplotype: Diplotype) -> tuple[float, Phenotype]:
    return CPIC_TABLE["/".join(sorted(diplotype.split("/")))]


def calculate_heart_rate(parameters: HeartRateInput) -> HeartRateResult:
    intervals = [current - previous for previous, current in
                 zip(parameters.timestamps, parameters.timestamps[1:])]
    return HeartRateResult(subject_id=parameters.subject_id, beat_count=len(parameters.timestamps),
                           units="bpm", mean_bpm=60 / mean(intervals))


def annotate_cyp2c9(parameters: Cyp2c9Input) -> Cyp2c9Result:
    score, phenotype = cpic_annotation(parameters.diplotype)
    return Cyp2c9Result(**parameters.model_dump(), activity_score=score, phenotype=phenotype)


@dataclass(frozen=True)
class Capability:
    domain: str
    description: str
    input_schema: type[Contract]
    output_schema: type[BaseModel]
    method: str
    reference: str
    version: str
    placement: Literal["etn", "acp"]
    data_scope: str
    workflow: tuple[str, ...]
    etn_path: str | None = None


CAPABILITIES = {
    "room_temperature_forecast": Capability(
        "building", "Forecast indoor temperature in demo-room and compare the peak to a Celsius threshold.",
        TemperatureInput, RunResult, "Autoregressive ridge regression",
        "pilot0/forecast.py", "autoregressive-ridge-v1", "acp", DATASET,
        ("etn_history", "acp_forecast", "anx_threshold"),
    ),
    "heart_rate_from_beats": Capability(
        "cardiorespiratory", "Calculate mean heart rate for synthetic subject demo-heart-01 "
        "from explicit elapsed beat timestamps in seconds.",
        HeartRateInput, HeartRateResult, "60 divided by mean RR interval in seconds",
        "https://wfdb.readthedocs.io/en/latest/processing.html", "mean-rr-v1", "etn",
        "synthetic-demo-heart-01", ("etn_mean_rr",), PREFIX + "/heart-rate",
    ),
    "cyp2c9_phenotype": Capability(
        "pharmacogenomics", "Annotate a CYP2C9 diplotype of *1, *2 or *3 for synthetic sample demo-pgx-01.",
        Cyp2c9Input, Cyp2c9Result, "CPIC Table 1 diplotype-to-phenotype lookup",
        "https://files.cpicpgx.org/data/guideline/publication/NSAID/2020/32189324.pdf#page=2",
        "cpic-cyp2c9-nsaid-2020-table1-v1", "etn", "synthetic-demo-pgx-01",
        ("etn_cyp2c9_annotation",), PREFIX + "/cyp2c9",
    ),
}


def compile_card(card: ScenarioCard) -> Capability:
    """Resolve the validated card to a fixed capability and placement."""
    return CAPABILITIES[card.scenario_id]


class ExperimentalRun(BaseModel):
    id: UUID
    scenario: ScenarioCard
    status: Status
    stage: str
    events: list[RunEvent]
    domain: str
    placement: Literal["etn", "acp"]
    model_version: str
    data_scope: str
    workflow: list[str]
    acp_job_id: UUID | None = None
    result: RunResult | HeartRateResult | Cyp2c9Result | None = None
    error: str | None = None
