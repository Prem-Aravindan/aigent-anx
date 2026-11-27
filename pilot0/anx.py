"""ANX Scenario Studio and the workflow for a room temperature forecast."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from pilot0.contracts import (
    ForecastJob, HISTORY_DAYS, History, INTERVAL, INTERVAL_MINUTES, Job,
    Run, RunResult, Scenario,
)
from pilot0.runtime import Store, SubmissionConflict, fingerprint, require_token, token_headers

log = logging.getLogger(__name__)
WEB = Path(__file__).with_name("web")


class WorkflowError(Exception):
    """An expected integration failure whose message can be shown to the caller."""


def event(run, stage, message):
    run["stage"] = stage
    run["events"].append({"at": datetime.now(UTC).isoformat(), "stage": stage, "message": message})


def create_app():
    store = Store(os.environ.get("ANX_DB_PATH", ".pilot0/anx.sqlite3"))
    auth = Depends(require_token("ANX_API_TOKEN"))
    etn_url = os.environ.get("ETN_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
    acp_url = os.environ.get("ACP_BASE_URL", "http://127.0.0.1:8002").rstrip("/")
    etn_headers = token_headers("ANX_ETN_TOKEN")
    acp_headers = token_headers("ANX_ACP_TOKEN")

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

    @app.get("/", include_in_schema=False)
    def studio():
        return FileResponse(WEB / "index.html")

    @app.get("/healthz")
    def health():
        return {"status": "ok", "service": "anx"}

    def update(run, stage, message):
        event(run, stage, message)
        store.save(run)

    async def orchestrate(run, scenario):
        run["status"] = "running"
        try:
            async with asyncio.timeout(40), httpx.AsyncClient(timeout=8, trust_env=False) as client:
                update(run, "requesting_data", "Requested sensor history from ETN.")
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

                request = ForecastJob(
                    run_id=run["id"], horizon_minutes=scenario.horizon_minutes, history=history
                )
                update(run, "submitting_job", f"Validated {len(history.readings):,} readings. Submitting one ACP job.")
                response = await client.post(
                    f"{acp_url}/api/v1/jobs", json=request.model_dump(mode="json"), headers=acp_headers
                )
                response.raise_for_status()
                job = Job.model_validate(response.json())
                if job.run_id != request.run_id:
                    raise WorkflowError("ACP acknowledged a different run.")
                run["acp_job_id"] = str(job.id)
                update(run, "waiting_for_forecast", "ACP accepted the job. Waiting for the forecast.")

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
            background.add_task(orchestrate, run, scenario)
        else:
            response.status_code = 200
        response.headers["Location"] = f"/api/v1/runs/{run['id']}"
        return run

    @app.get("/api/v1/runs/{run_id}", response_model=Run, dependencies=[auth])
    def get_run(run_id: UUID):
        if run := store.get(run_id):
            return run
        raise HTTPException(404, "Run was not found.")

    return app


app = create_app()
