"""ANX Scenario Studio and the workflow for a room temperature forecast."""

import asyncio
import logging
import os
import shlex
import sqlite3
import subprocess
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from functools import partial
from math import isclose, isfinite
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, TypeAdapter, ValidationError

from pilot0.contracts import (
    ForecastJob, HISTORY_DAYS, History, INTERVAL, INTERVAL_MINUTES, Job,
    Run, RunResult, Scenario,
)
from pilot0.runtime import Store, SubmissionConflict, fingerprint, require_token, token_headers
from pilot0.stage2.exp021_grounding import assess_grounded
from pilot0.stage2.exp022_semantic import assess_semantic
from pilot0.stage2.interpretation import parse_proposal
from pilot0.stage2.http import experimental_validation_error
from pilot0.stage2.scenarios import (
    PREFIX, Contract, Cyp2c9Result, ExperimentalRun, HeartRateResult, ScenarioCard, compile_card,
)

log = logging.getLogger(__name__)
WEB = Path(__file__).with_name("web")
TEXT_RUNS = PREFIX + "/text-runs"
STRUCTURED_RUNS = PREFIX + "/runs"
TEXT_INTERPRETER_TIMEOUT = 240
CARD = TypeAdapter(ScenarioCard)


class TextRunRequest(Contract):
    prompt: str = Field(min_length=1, max_length=4_000, pattern=r"\S")


class WorkflowError(Exception):
    """An expected integration failure whose message can be shown to the caller."""


def event(run, stage, message):
    run["stage"] = stage
    run["events"].append({"at": datetime.now(UTC).isoformat(), "stage": stage, "message": message})


def command_interpreter(command, prompt):
    token_variables = {
        "ANX_API_TOKEN", "ANX_EXPERIMENT_STRUCTURED_TOKEN", "ANX_EXPERIMENT_TEXT_TOKEN",
        "ANX_ETN_TOKEN", "ANX_ACP_TOKEN", "ETN_API_TOKEN", "ACP_API_TOKEN",
    }
    return subprocess.run(
        command, input=prompt, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
        check=True, timeout=TEXT_INTERPRETER_TIMEOUT,
        env={key: value for key, value in os.environ.items() if key not in token_variables},
    ).stdout


def create_app(
    *,
    text_interpreter: Callable[[str], str] | None = None,
    text_source_selector: Callable[[str, dict], str | None] | None = None,
    partner_transport: httpx.AsyncBaseTransport | None = None,
):
    store = Store(os.environ.get("ANX_DB_PATH", ".pilot0/anx.sqlite3"))
    experimental_store = Store(os.environ.get(
        "ANX_EXPERIMENT_DB_PATH", str(store.path.with_name(f"{store.path.stem}.experimental.sqlite3")),
    ))
    experimental_online = False
    structured_token_variable = "ANX_EXPERIMENT_STRUCTURED_TOKEN"
    text_token_variable = "ANX_EXPERIMENT_TEXT_TOKEN"
    tokens = [os.environ.get(name) for name in ("ANX_API_TOKEN", structured_token_variable, text_token_variable)]
    if text_interpreter is None:
        try:
            command = shlex.split(os.environ.get("ANX_EXPERIMENT_TEXT_COMMAND", ""))
        except ValueError:
            log.error("ANX_EXPERIMENT_TEXT_COMMAND could not be parsed.")
        else:
            if command:
                text_interpreter = partial(command_interpreter, command)
    text_online = text_interpreter is not None and all(token and token.strip() for token in tokens) \
        and len(set(tokens)) == len(tokens)
    auth = Depends(require_token("ANX_API_TOKEN"))
    structured_auth = Depends(require_token(structured_token_variable)) if tokens[1] else auth
    etn_url = os.environ.get("ETN_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
    acp_url = os.environ.get("ACP_BASE_URL", "http://127.0.0.1:8002").rstrip("/")
    etn_headers = token_headers("ANX_ETN_TOKEN")
    acp_headers = token_headers("ANX_ACP_TOKEN")
    partner_options = {"transport": partner_transport} if partner_transport is not None else {}

    def initialize_runs(database):
        database.initialize()
        for run in database.incomplete():
            message = "ANX restarted before this run finished."
            run.update(status="failed", error=message)
            event(run, "failed", message)
            database.save(run)

    @asynccontextmanager
    async def lifespan(_):
        nonlocal experimental_online
        initialize_runs(store)
        try:
            if store.path.resolve() == experimental_store.path.resolve():
                raise ValueError("ANX_DB_PATH and ANX_EXPERIMENT_DB_PATH must identify separate databases.")
            initialize_runs(experimental_store)
        except (OSError, sqlite3.Error, ValueError):
            log.exception("The experimental ANX database could not be initialized.")
        else:
            experimental_online = True
        try:
            yield
        finally:
            experimental_online = False

    def require_experimental_store():
        if not experimental_online:
            raise HTTPException(503, "The experimental run database is unavailable.")

    def require_text_interpreter():
        if not text_online:
            raise HTTPException(503, "The experimental text interpreter is unavailable.")

    experimental_auth = [structured_auth, Depends(require_experimental_store)]
    text_auth = [
        Depends(require_text_interpreter), Depends(require_token(text_token_variable)), Depends(require_experimental_store),
    ]

    app = FastAPI(
        title="AIGENT Nexus API",
        description="Create and track a room temperature forecasting scenario across ETN and ACP.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_exception_handler(RequestValidationError, experimental_validation_error)
    app.mount("/assets", StaticFiles(directory=WEB), name="assets")

    @app.get("/", include_in_schema=False)
    def studio():
        return FileResponse(WEB / "index.html")

    @app.get("/healthz")
    def health():
        return {"status": "ok", "service": "anx"}

    async def forecast_workflow(client, run, scenario, update, capability):
        update("requesting_data", "Requested sensor history from ETN.")
        response = await client.get(
            f"{etn_url}/api/v1/rooms/{scenario.room_id}/history",
            params={"days": HISTORY_DAYS},
            headers=etn_headers,
        )
        if response.status_code == 404:
            raise WorkflowError("ETN could not find the scenario's room.")
        response.raise_for_status()
        history = History.model_validate(response.json())
        if history.room_id != scenario.room_id:
            raise WorkflowError("ETN returned data for a different room.")
        if capability and history.dataset_id != capability.data_scope:
            raise WorkflowError("ETN returned a dataset outside the experimental scope.")

        request = ForecastJob(
            run_id=run["id"], horizon_minutes=scenario.horizon_minutes, history=history
        )
        update("submitting_job", f"Validated {len(history.readings):,} readings. Submitting one ACP job.")
        response = await client.post(
            f"{acp_url}/api/v1/jobs", json=request.model_dump(mode="json"), headers=acp_headers
        )
        response.raise_for_status()
        job = Job.model_validate(response.json())
        if job.run_id != request.run_id:
            raise WorkflowError("ACP acknowledged a different run.")
        run["acp_job_id"] = str(job.id)
        update("waiting_for_forecast", "ACP accepted the job. Waiting for the forecast.")

        while job.status in ("queued", "running"):
            await asyncio.sleep(0.35)
            response = await client.get(f"{acp_url}/api/v1/jobs/{run['acp_job_id']}", headers=acp_headers)
            response.raise_for_status()
            job = Job.model_validate(response.json())
            if job.run_id != request.run_id or str(job.id) != run["acp_job_id"]:
                raise WorkflowError("ACP returned status for a different job.")

        if job.status == "failed":
            raise WorkflowError("ACP reported a failed forecast job.")
        if not job.result:
            raise WorkflowError("ACP completed without a forecast.")
        if capability and job.result.model != capability.version:
            raise WorkflowError("ACP returned a different forecasting model.")
        expected = [
            history.readings[-1].at + (index + 1) * INTERVAL
            for index in range(scenario.horizon_minutes // INTERVAL_MINUTES)
        ]
        if [point.at for point in job.result.points] != expected:
            raise WorkflowError("ACP returned forecast timestamps that do not match the scenario.")

        peak = max(point.temperature_c for point in job.result.points)
        result = RunResult(
            dataset_id=history.dataset_id,
            reading_count=len(history.readings),
            recent_observations=history.readings[-12:],
            forecast=job.result,
            peak_c=peak,
            exceeds_threshold=peak > scenario.threshold_c,
        )
        return result

    async def etn_workflow(client, parameters, capability, update):
        update("requesting_computation", "Requested an authorized local calculation from ETN.")
        response = await client.post(
            etn_url + capability.etn_path, json=parameters.model_dump(mode="json"), headers=etn_headers,
        )
        response.raise_for_status()
        result = capability.output_schema.model_validate(response.json())
        if isinstance(result, HeartRateResult):
            if result.subject_id != parameters.subject_id or result.beat_count != len(parameters.timestamps):
                raise WorkflowError("ETN returned a heart rate for different inputs.")
            elapsed = parameters.timestamps[-1] - parameters.timestamps[0]
            if not isclose(result.mean_bpm * elapsed, 60 * (result.beat_count - 1), rel_tol=1e-12):
                raise WorkflowError("ETN returned a heart rate inconsistent with the submitted timestamps.")
        if isinstance(result, Cyp2c9Result) and result.model_dump(include=set(type(parameters).model_fields)) != (
            parameters.model_dump()
        ):
            raise WorkflowError("ETN returned a CYP2C9 annotation for different inputs.")
        return result

    async def orchestrate(run, parameters, database, capability=None):
        def update(stage, message):
            event(run, stage, message)
            database.save(run)

        run["status"] = "running"
        try:
            async with asyncio.timeout(40), httpx.AsyncClient(timeout=8, trust_env=False, **partner_options) as client:
                if capability and capability.placement == "etn":
                    result = await etn_workflow(client, parameters, capability, update)
                    message = "ETN returned a validated local result."
                else:
                    result = await forecast_workflow(client, run, parameters, update, capability)
                    message = "Forecast received and evaluated against the scenario threshold."
                run.update(status="completed", result=result.model_dump(mode="json"))
                update("completed", message)
                return
        except WorkflowError as exc:
            message = str(exc)
        except (TimeoutError, httpx.TimeoutException):
            message = "A partner service did not respond within the workflow time limit."
        except httpx.HTTPStatusError as exc:
            message = f"A partner service returned HTTP {exc.response.status_code}."
        except httpx.RequestError:
            message = "ANX could not connect to a partner service."
        except (ValidationError, ValueError):
            message = "A partner returned data that did not match the API contract."
        except Exception:
            log.exception("ANX run %s failed", run["id"])
            message = "ANX could not finish this run."
        failed_stage = run["stage"]
        run.update(status="failed", error=message)
        update("failed", f"{failed_stage.replace('_', ' ').capitalize()}. {message}")

    @app.post("/api/v1/runs", status_code=202, response_model=Run, dependencies=[auth])
    def create_run(
        scenario: Scenario,
        background: BackgroundTasks,
        response: Response,
        idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
    ):
        run = {
            "id": str(uuid4()), "scenario": scenario.model_dump(mode="json"),
            "status": "queued", "events": [],
        }
        event(run, "queued", "Scenario accepted. ANX selected the temperature forecasting workflow.")
        try:
            run, created = store.submit(run, idempotency_key, fingerprint(scenario))
        except SubmissionConflict:
            raise HTTPException(409, "This idempotency key is already used for a different scenario.") from None
        if created:
            background.add_task(orchestrate, run, scenario, store)
        else:
            response.status_code = 200
        response.headers["Location"] = f"/api/v1/runs/{run['id']}"
        return run

    @app.get("/api/v1/runs/{run_id}", response_model=Run, dependencies=[auth])
    def get_run(run_id: UUID):
        if run := store.get(run_id):
            return run
        raise HTTPException(404, "Run was not found.")

    def issue_experimental_run(card, background, response, idempotency_key=None, *, from_text=False):
        capability = compile_card(card)
        run = {
            "id": str(uuid4()), "scenario": card.model_dump(mode="json"),
            "status": "queued", "events": [], "domain": capability.domain,
            "placement": capability.placement, "model_version": capability.version,
            "data_scope": capability.data_scope, "workflow": list(capability.workflow),
        }
        if from_text:
            run["intake"] = "text"
        event(run, "queued", "ANX compiled the scenario using the experimental registry.")
        try:
            run, created = experimental_store.submit(run, idempotency_key, fingerprint(card))
        except SubmissionConflict:
            raise HTTPException(409, "This idempotency key is already used for a different scenario.") from None
        if created:
            background.add_task(orchestrate, run, card.parameters, experimental_store, capability)
        else:
            response.status_code = 200
        path = TEXT_RUNS if from_text else STRUCTURED_RUNS
        response.headers["Location"] = f"{path}/{run['id']}"
        return run

    def read_experimental_run(run_id, *, from_text=False):
        run = experimental_store.get(run_id)
        if run and (run.get("intake") == "text") == from_text:
            return run
        raise HTTPException(404, "Run was not found.")

    @app.post(STRUCTURED_RUNS, status_code=202, response_model=ExperimentalRun, dependencies=experimental_auth)
    def create_experimental_run(
        card: ScenarioCard,
        background: BackgroundTasks,
        response: Response,
        idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
    ):
        return issue_experimental_run(card, background, response, idempotency_key)

    @app.get(STRUCTURED_RUNS + "/{run_id}", response_model=ExperimentalRun, dependencies=experimental_auth)
    def get_experimental_run(run_id: UUID):
        return read_experimental_run(run_id)

    @app.post(TEXT_RUNS, dependencies=text_auth, include_in_schema=text_online)
    def create_experimental_text_run(request: TextRunRequest, background: BackgroundTasks, response: Response):
        try:
            raw = text_interpreter(request.prompt)
            if not isinstance(raw, str):
                raise TypeError("The interpreter must return text.")
        except Exception:
            log.warning("The experimental text interpreter failed to produce a response.")
            raise HTTPException(503, "The experimental text interpreter could not complete the request.") from None

        if text_source_selector is None:
            decision = assess_grounded(request.prompt, raw)
        else:
            selection = None
            try:
                candidate = parse_proposal(raw)
            except ValueError:
                candidate = None
            if candidate is not None and candidate.status == "ready":
                try:
                    selection = text_source_selector(request.prompt, candidate.card.model_dump(mode="json"))
                except Exception:
                    log.warning("The experimental semantic source selector failed to produce a response.")
            decision = assess_semantic(request.prompt, raw, selection)
        # Keep malformed values in the diagnostic raw card safe for JSON serialization.
        encoded = jsonable_encoder(decision, custom_encoder={
            float: lambda value: value if isfinite(value) else None,
            str: lambda value: value.encode("utf-8", "backslashreplace").decode("utf-8"),
        })
        result = {
            "decision": encoded,
            "grounding_seconds": decision["grounding_seconds"],
        }
        if decision["status"] == "ready":
            card = CARD.validate_python(decision["card"])
            run = issue_experimental_run(card, background, response, from_text=True)
            result["run"] = ExperimentalRun.model_validate(run).model_dump(mode="json")
            response.status_code = 202
        return result

    @app.get(TEXT_RUNS + "/{run_id}", response_model=ExperimentalRun, dependencies=text_auth,
             include_in_schema=text_online)
    def get_experimental_text_run(run_id: UUID):
        return read_experimental_run(run_id, from_text=True)

    return app


app = create_app()
