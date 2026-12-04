"""ANX Scenario Studio and the workflow for a room temperature forecast."""

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response, Security
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from pilot0.browser_session import BrowserSession, require_same_origin
from pilot0.contracts import (
    ForecastJob, History, Job,
    Run, RunResult, Scenario, ScenarioPrompt,
)
from pilot0.prompts import PromptError, scenario_from_prompt
from pilot0.runtime import Store, SubmissionConflict, fingerprint, read_settings, require_token, token_headers

log = logging.getLogger(__name__)
WEB = Path(__file__).with_name("web")
BEARER = HTTPBearer(auto_error=False)


class WorkflowError(Exception):
    """An expected integration failure whose message can be shown to the caller."""


def event(run, stage, message, call=None):
    run["stage"] = stage
    run["events"].append({
        "at": datetime.now(UTC).isoformat(), "stage": stage, "message": message, "call": call,
    })


def partner_connection(settings: dict[str, str], service: str, demo_url: str):
    url = settings.get(f"{service}_BASE_URL", "").strip().rstrip("/")
    if url:
        return url, token_headers(settings.get(f"ANX_{service}_TOKEN"))
    return demo_url, token_headers(settings.get(f"{service}_API_TOKEN"))


def create_app():
    settings = read_settings()
    store = Store(settings.get("ANX_DB_PATH") or ".pilot0/anx.sqlite3")
    anx_token = settings.get("ANX_API_TOKEN") or os.environ.get("ANX_API_TOKEN")
    require_bearer = require_token(anx_token)
    browser_session = BrowserSession(anx_token)
    etn_url, etn_headers = partner_connection(settings, "ETN", "http://127.0.0.1:8001")
    acp_url, acp_headers = partner_connection(settings, "ACP", "http://127.0.0.1:8002")

    @asynccontextmanager
    async def lifespan(_):
        store.initialize()
        for run in store.incomplete():
            message = "ANX restarted before this run finished."
            run.update(status="failed", error=message)
            event(run, "failed", message)
            store.save(run)
        yield

    app = FastAPI(
        title="AIGENT Nexus API",
        description="Create and track a room temperature forecasting scenario across ETN and ACP.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.mount("/assets", StaticFiles(directory=WEB), name="assets")

    def authorize(
        request: Request, response: Response,
        credentials: HTTPAuthorizationCredentials | None = Security(BEARER),
    ):
        response.headers["Cache-Control"] = "no-store"
        if "authorization" not in request.headers and browser_session.active(request):
            if request.method not in ("GET", "HEAD"):
                require_same_origin(request)
            return
        require_bearer(credentials)

    auth = Depends(authorize)

    @app.get("/", include_in_schema=False)
    def studio():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/healthz")
    def health():
        return {"status": "ok", "service": "anx"}

    @app.get("/api/v1/session", include_in_schema=False)
    def session_state(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        return {"active": browser_session.active(request)}

    @app.post("/api/v1/session", status_code=204, include_in_schema=False, dependencies=[Depends(require_bearer)])
    def start_browser_session(request: Request, response: Response):
        require_same_origin(request)
        response.headers["Cache-Control"] = "no-store"
        browser_session.remember(response)

    @app.delete("/api/v1/session", status_code=204, include_in_schema=False)
    def end_browser_session(request: Request, response: Response):
        require_same_origin(request)
        response.headers["Cache-Control"] = "no-store"
        browser_session.forget(response)

    def update(run, stage, message, call=None):
        event(run, stage, message, call)
        store.save(run)

    async def partner_call(run, client, service, stage, method, url, path, message, **kwargs):
        query = str(httpx.QueryParams(kwargs.get("params")))
        call = {"service": service, "method": method, "path": f"{path}?{query}" if query else path}
        update(run, stage, message, call)
        started = monotonic()
        try:
            response = await client.request(method, f"{url}{path}", **kwargs)
        except httpx.RequestError:
            update(run, stage, f"{service} could not be reached.", {
                **call, "elapsed_ms": round((monotonic() - started) * 1000),
            })
            raise
        update(run, stage, f"{service} replied.", {
            **call, "status_code": response.status_code,
            "elapsed_ms": round((monotonic() - started) * 1000),
        })
        return response

    async def orchestrate(run, scenario):
        run["status"] = "running"
        try:
            async with asyncio.timeout(40), httpx.AsyncClient(timeout=8, trust_env=False) as client:
                response = await partner_call(
                    run, client, "ETN", "requesting_data", "GET", etn_url,
                    f"/api/v1/rooms/{scenario.room_id}/history", "Requesting sensor history from ETN.",
                    params={"days": scenario.history_days},
                    headers=etn_headers,
                )
                if response.status_code == 404:
                    raise WorkflowError("ETN could not find the scenario's room.")
                response.raise_for_status()
                history = History.model_validate(response.json())
                if history.room_id != scenario.room_id:
                    raise WorkflowError("ETN returned data for a different room.")

                request = ForecastJob(
                    run_id=run["id"],
                    horizon_minutes=scenario.horizon_minutes,
                    forecast_interval_minutes=scenario.forecast_interval_minutes,
                    history=history,
                )
                cadence = (
                    f" at {history.interval_minutes}-minute intervals"
                    if history.interval_minutes is not None else ""
                )
                response = await partner_call(
                    run, client, "ACP", "submitting_job", "POST", acp_url, "/api/v1/jobs",
                    f"Validated {len(history.readings):,} readings{cadence}. "
                    f"Submitting one ACP job with {request.forecast_interval_minutes}-minute forecast points.",
                    json=request.model_dump(mode="json"), headers=acp_headers,
                )
                response.raise_for_status()
                job = Job.model_validate(response.json())
                if job.run_id != request.run_id:
                    raise WorkflowError("ACP acknowledged a different run.")
                run["acp_job_id"] = str(job.id)
                update(run, "waiting_for_forecast", "ACP accepted the job. Waiting for the forecast.")

                while job.status in ("queued", "running"):
                    await asyncio.sleep(0.35)
                    response = await partner_call(
                        run, client, "ACP", "waiting_for_forecast", "GET", acp_url,
                        f"/api/v1/jobs/{run['acp_job_id']}", "Checking ACP job status.", headers=acp_headers,
                    )
                    response.raise_for_status()
                    job = Job.model_validate(response.json())
                    if job.run_id != request.run_id or str(job.id) != run["acp_job_id"]:
                        raise WorkflowError("ACP returned status for a different job.")

                if job.status == "failed":
                    raise WorkflowError("ACP reported a failed forecast job.")
                if not job.result:
                    raise WorkflowError("ACP completed without a forecast.")
                expected = request.forecast_times(history.readings[-1].at)
                if [point.at for point in job.result.points] != expected:
                    raise WorkflowError("ACP returned forecast timestamps that do not match the scenario.")

                peak = max(point.temperature_c for point in job.result.points)
                result = RunResult(
                    dataset_id=history.dataset_id,
                    reading_count=len(history.readings),
                    history_interval_minutes=history.interval_minutes,
                    recent_observations=history.readings[-12:],
                    forecast=job.result,
                    peak_c=peak,
                    exceeds_threshold=peak > scenario.threshold_c,
                )
                run.update(status="completed", result=result.model_dump(mode="json"))
                update(run, "completed", "Forecast received and evaluated against the scenario threshold.")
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
        update(run, "failed", f"{failed_stage.replace('_', ' ').capitalize()}. {message}")

    def submit(scenario, background, response, idempotency_key, message):
        run = {
            "id": str(uuid4()), "scenario": scenario.model_dump(mode="json"),
            "status": "queued", "events": [],
        }
        event(run, "queued", message)
        try:
            run, created = store.submit(
                run, idempotency_key, fingerprint(scenario, added_defaults=("forecast_interval_minutes", "history_days"))
            )
        except SubmissionConflict:
            raise HTTPException(409, "This idempotency key is already used for a different scenario.") from None
        if created:
            background.add_task(orchestrate, run, scenario)
        else:
            response.status_code = 200
        response.headers["Location"] = f"/api/v1/runs/{run['id']}"
        return run

    @app.post("/api/v1/runs", status_code=202, response_model=Run, dependencies=[auth])
    def create_run(
        scenario: Scenario,
        background: BackgroundTasks,
        response: Response,
        idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
    ):
        return submit(
            scenario, background, response, idempotency_key,
            "Scenario accepted. ANX selected the temperature forecasting workflow.",
        )

    @app.post("/api/v1/runs/from-prompt", status_code=202, response_model=Run, dependencies=[auth])
    def create_prompt_run(
        request: ScenarioPrompt,
        background: BackgroundTasks,
        response: Response,
        idempotency_key: Annotated[str | None, Header(min_length=1, max_length=128)] = None,
    ):
        try:
            scenario = scenario_from_prompt(request.prompt)
        except PromptError as exc:
            raise HTTPException(422, str(exc)) from exc
        return submit(
            scenario, background, response, idempotency_key,
            "ANX extracted a scenario card and selected the temperature forecasting workflow.",
        )

    @app.get("/api/v1/runs/{run_id}", response_model=Run, dependencies=[auth])
    def get_run(run_id: UUID):
        if run := store.get(run_id):
            return run
        raise HTTPException(404, "Run was not found.")

    @app.get(
        "/api/v1/runs/{run_id}/events", response_class=StreamingResponse, dependencies=[auth],
        responses={200: {"content": {"text/event-stream": {}}}},
    )
    def stream_run(run_id: UUID):
        initial = get_run(run_id)

        async def snapshots():
            run = initial
            event_count = -1
            deadline = monotonic() + 48
            heartbeat = monotonic() + 10
            while monotonic() < deadline and run:
                if len(run["events"]) != event_count:
                    event_count = len(run["events"])
                    yield f"data: {Run.model_validate(run).model_dump_json()}\n\n"
                if run["status"] in ("completed", "failed"):
                    return
                if monotonic() >= heartbeat:
                    yield ": keep-alive\n\n"
                    heartbeat = monotonic() + 10
                await asyncio.sleep(0.12)
                run = store.get(run_id)

        return StreamingResponse(
            snapshots(), media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    return app


app = create_app()
