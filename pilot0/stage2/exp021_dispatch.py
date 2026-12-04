"""Send model output through the real free-text application and local reference services."""

import asyncio
import os
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from pilot0.anx import TEXT_RUNS, create_app
from pilot0.stage2.exp02_dispatch import _STARTUP_LOCK, _is_acp_job, _service

TEXT_TOKEN = "exp021-local-text-only"
ETN = "etn.exp021.invalid"
ACP = "acp.exp021.invalid"


@asynccontextmanager
async def running_services(acp, anx):
    async with (
        acp.router.lifespan_context(acp),
        anx.router.lifespan_context(anx),
        httpx.AsyncClient(
            base_url="http://anx.exp021.invalid", trust_env=False,
            transport=httpx.ASGITransport(app=anx),
        ) as client,
    ):
        yield client


async def submit(client, requests, prompt, authenticated):
    headers = {"Authorization": f"Bearer {TEXT_TOKEN}"} if authenticated else {}
    requests.clear()
    started = perf_counter()
    response = await client.post(TEXT_RUNS, json={"prompt": prompt}, headers=headers)
    location = response.headers.get("Location")
    state = await client.get(location, headers=headers) if response.is_success and location else None
    seconds = perf_counter() - started
    calls = requests.copy()
    body = response.json()
    run = state.json() if state is not None and state.is_success else None
    workflow_seconds = None
    if run:
        first, last = run["events"][0], run["events"][-1]
        workflow_seconds = (datetime.fromisoformat(last["at"]) - datetime.fromisoformat(first["at"])).total_seconds()
    return {
        "http_status": response.status_code,
        "body": body,
        "decision": body.get("decision"),
        "grounding_seconds": body.get("grounding_seconds"),
        "run_http_status": state.status_code if state is not None else None,
        "run": run,
        "seconds": seconds,
        "workflow_seconds": workflow_seconds,
        "partner_requests": calls,
        "etn_requests": sum(call["service"] == "etn" for call in calls),
        "acp_jobs": sum(_is_acp_job(call) for call in calls),
        "dispatched": bool(calls),
    }


@contextmanager
def dispatch_sandbox(*, semantic_enabled=False):
    """Provide execute(prompt, raw) with the server-side model response supplied in-process."""
    with TemporaryDirectory(prefix="anx-exp021-") as temporary, asyncio.Runner() as runner:
        directory = Path(temporary)
        settings = {
            "ANX_API_TOKEN": "exp021-local-legacy-only",
            "ANX_EXPERIMENT_STRUCTURED_TOKEN": "exp021-local-structured-only",
            "ANX_EXPERIMENT_TEXT_TOKEN": TEXT_TOKEN,
            "ANX_DB_PATH": str(directory / "anx.sqlite3"),
            "ANX_EXPERIMENT_DB_PATH": str(directory / "experimental.sqlite3"),
            "ETN_API_TOKEN": "exp021-local-etn-only",
            "ANX_ETN_TOKEN": "exp021-local-etn-only",
            "ACP_API_TOKEN": "exp021-local-acp-only",
            "ANX_ACP_TOKEN": "exp021-local-acp-only",
            "ETN_BASE_URL": f"http://{ETN}",
            "ACP_BASE_URL": f"http://{ACP}",
            "ACP_DB_PATH": str(directory / "acp.sqlite3"),
        }
        requests = []
        model_response = None
        semantic_response = None

        def select(_prompt, _candidate):
            return semantic_response

        def interpret(_prompt):
            return model_response

        async def route(request):
            target = partners.get(request.url.host)
            trace = {
                "service": target[0] if target else "unknown", "method": request.method,
                "path": request.url.path, "status": None,
            }
            requests.append(trace)
            if target:
                response = await target[1].handle_async_request(request)
            else:
                response = httpx.Response(403, json={"detail": "Destination outside the dispatch sandbox."})
            trace["status"] = response.status_code
            return response

        with _STARTUP_LOCK, patch.dict(os.environ, settings):
            acp = _service("acp")["app"]
            etn = _service("etn")["app"]
            partners = {ETN: ("etn", httpx.ASGITransport(app=etn)), ACP: ("acp", httpx.ASGITransport(app=acp))}
            anx = create_app(text_interpreter=interpret, text_source_selector=select if semantic_enabled else None,
                             partner_transport=httpx.MockTransport(route))

        running = running_services(acp, anx)
        client = runner.run(running.__aenter__())
        lock = Lock()

        def execute(prompt, raw, *, authenticated=True, semantic=None):
            nonlocal model_response, semantic_response
            with lock:
                model_response = raw
                semantic_response = semantic
                try:
                    return runner.run(submit(client, requests, prompt, authenticated))
                finally:
                    model_response = None
                    semantic_response = None

        try:
            yield SimpleNamespace(execute=execute)
        finally:
            runner.run(running.__aexit__(None, None, None))
