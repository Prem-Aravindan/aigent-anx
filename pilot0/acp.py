"""Reference ACP job submission, status and result API."""

import logging
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Response

from pilot0.contracts import ForecastJob, Job
from pilot0.forecast import ForecastInputError, fit_forecast
from pilot0.runtime import Store, SubmissionConflict, fingerprint, read_settings, require_token

log = logging.getLogger(__name__)


def create_app():
    settings = read_settings()
    store = Store(settings.get("ACP_DB_PATH") or ".pilot0/acp.sqlite3")
    auth = Depends(require_token(settings.get("ACP_API_TOKEN")))

    @asynccontextmanager
    async def lifespan(_):
        store.initialize()
        for job in store.incomplete():
            store.save({**job, "status": "failed", "error": "ACP restarted before the job finished."})
        yield

    app = FastAPI(title="Reference ACP", version="1.0.0", lifespan=lifespan)

    @app.get("/healthz")
    def health():
        return {"status": "ok", "service": "acp"}

    def run_job(job, request):
        job = {**job, "status": "running"}
        store.save(job)
        try:
            result = fit_forecast(request)
            store.save({**job, "status": "completed", "result": result.model_dump(mode="json")})
        except ForecastInputError as exc:
            store.save({**job, "status": "failed", "error": str(exc)})
        except Exception:
            log.exception("ACP job %s failed", job["id"])
            store.save({**job, "status": "failed", "error": "The forecast job failed."})

    @app.post("/api/v1/jobs", status_code=202, response_model=Job, dependencies=[auth])
    def create_job(request: ForecastJob, background: BackgroundTasks, response: Response):
        job = {"id": str(uuid4()), "run_id": str(request.run_id), "status": "queued"}
        try:
            job, created = store.submit(
                job, str(request.run_id), fingerprint(request, added_defaults=("forecast_interval_minutes",))
            )
        except SubmissionConflict:
            raise HTTPException(409, "A job already exists for this run ID with different inputs.") from None
        if created:
            background.add_task(run_job, job, request)
        else:
            response.status_code = 200
        response.headers["Location"] = f"/api/v1/jobs/{job['id']}"
        return job

    @app.get("/api/v1/jobs/{job_id}", response_model=Job, dependencies=[auth])
    def get_job(job_id: UUID):
        if job := store.get(job_id):
            return job
        raise HTTPException(404, "Job was not found.")

    return app


app = create_app()
