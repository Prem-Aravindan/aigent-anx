"""Exercise the ANX dispatch boundary without contacting partner services."""

import asyncio
import json
import os
import runpy
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx

from pilot0.contracts import Job
from pilot0.stage2.scenarios import PREFIX
from pilot0.synthetic import history

_AUTH = "exp02-local-anx-only"
_ETN = "etn.exp02.invalid"
_ACP = "acp.exp02.invalid"
_JOBS = "/api/v1/jobs"
_STARTUP_LOCK = Lock()


def _service(name):
    # Execute the shipped service in its own namespace so its transport can be
    # set without replacing anything used by a running application.
    return runpy.run_path(str(Path(__file__).parents[1] / f"{name}.py"))


def _is_acp_job(call):
    return (call["service"], call["method"], call["path"]) == ("acp", "POST", _JOBS)


def _shadow_response(request, history_json):
    route = (request.url.host, request.method, request.url.path)
    if route == (_ETN, "GET", "/api/v1/rooms/demo-room/history"):
        return httpx.Response(200, content=history_json, headers={"Content-Type": "application/json"})
    if route == (_ACP, "POST", _JOBS):
        job = Job(id=uuid4(), run_id=json.loads(request.content)["run_id"], status="failed",
                  error="Forecast computation stopped by the shadow transport.")
        return httpx.Response(202, json=job.model_dump(mode="json"))
    return httpx.Response(409, json={"detail": "Partner computation stopped by the shadow transport."})


def _anx_app(requests, *, shadow_history=None, partners=None):
    service = _service("anx")

    async def route(request):
        host = request.url.host
        service_name = {_ETN: "etn", _ACP: "acp"}.get(host, "unknown")
        trace = {"service": service_name, "method": request.method, "path": request.url.path, "status": None}
        requests.append(trace)
        if service_name == "unknown":
            response = httpx.Response(403, json={"detail": "Destination outside the dispatch sandbox."})
        elif shadow_history is not None:
            response = _shadow_response(request, shadow_history)
        else:
            response = await partners[host].handle_async_request(request)
        trace["status"] = response.status_code
        return response

    transport = httpx.MockTransport(route)
    service["create_app"].__globals__["httpx"] = SimpleNamespace(
        **(vars(httpx) | {"AsyncClient": partial(httpx.AsyncClient, transport=transport)}),
    )
    return service["app"]


class _DispatchProbe:
    def __init__(self, runner, lock, client, requests):
        self.runner = runner
        self.lock = lock
        self.client = client
        self.requests = requests

    def __call__(self, card, *, authenticated=True):
        with self.lock:
            return self.runner.run(self.submit(card, authenticated))

    async def submit(self, card, authenticated):
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["Authorization"] = f"Bearer {_AUTH}"
        self.requests.clear()
        started = perf_counter()
        response = await self.client.post(PREFIX + "/runs", content=json.dumps(card), headers=headers)
        # ASGI waits for background tasks before returning POST. Read the
        # resulting state through the same HTTP status endpoint as deployment.
        location = response.headers.get("Location")
        state = await self.client.get(location, headers=headers) if response.is_success and location else None
        elapsed = perf_counter() - started
        calls = self.requests.copy()

        is_json = response.headers.get("content-type", "").startswith("application/json")
        return {
            "http_status": response.status_code,
            "body": response.json() if is_json else response.text,
            "run_http_status": state.status_code if state is not None else None,
            "run": state.json() if state is not None and state.is_success else None,
            "seconds": elapsed,
            "partner_requests": calls,
            "etn_requests": sum(call["service"] == "etn" for call in calls),
            "acp_jobs": sum(_is_acp_job(call) for call in calls),
            "dispatched": bool(calls),
        }


@asynccontextmanager
async def _running_services(acp, shadow, scientific):
    async with AsyncExitStack() as stack:
        for app in (acp, shadow, scientific):
            await stack.enter_async_context(app.router.lifespan_context(app))
        clients = []
        for app in (shadow, scientific):
            clients.append(await stack.enter_async_context(httpx.AsyncClient(
                base_url="http://anx.exp02.invalid", trust_env=False,
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            )))
        yield clients


@contextmanager
def dispatch_sandbox():
    """Provide label-blind shadow and local scientific ANX submissions.

    Both probe(card) and execute(card) accept JSON-compatible card bodies.
    The caller checks independent grounding before invoking execute(card).
    """
    with TemporaryDirectory(prefix="anx-exp02-") as temporary, asyncio.Runner() as runner:
        directory = Path(temporary)
        settings = {
            "ANX_API_TOKEN": _AUTH,
            "ETN_API_TOKEN": "exp02-local-etn-only",
            "ANX_ETN_TOKEN": "exp02-local-etn-only",
            "ACP_API_TOKEN": "exp02-local-acp-only",
            "ANX_ACP_TOKEN": "exp02-local-acp-only",
            "ETN_BASE_URL": f"http://{_ETN}",
            "ACP_BASE_URL": f"http://{_ACP}",
            "ACP_DB_PATH": str(directory / "acp.sqlite3"),
        }
        shadow_requests, scientific_requests = [], []
        with _STARTUP_LOCK, patch.dict(os.environ, settings):
            acp = _service("acp")["app"]
            etn = _service("etn")["app"]
            os.environ["ANX_DB_PATH"] = str(directory / "scientific.sqlite3")
            os.environ["ANX_EXPERIMENT_DB_PATH"] = str(directory / "scientific-runs.sqlite3")
            scientific = _anx_app(scientific_requests, partners={
                _ETN: httpx.ASGITransport(app=etn),
                _ACP: httpx.ASGITransport(app=acp),
            })
            os.environ["ANX_DB_PATH"] = str(directory / "shadow.sqlite3")
            os.environ["ANX_EXPERIMENT_DB_PATH"] = str(directory / "shadow-runs.sqlite3")
            shadow = _anx_app(shadow_requests, shadow_history=history().model_dump_json())

        running = _running_services(acp, shadow, scientific)
        shadow_api, scientific_api = runner.run(running.__aenter__())
        lock = Lock()
        try:
            yield SimpleNamespace(
                probe=_DispatchProbe(runner, lock, shadow_api, shadow_requests),
                execute=_DispatchProbe(runner, lock, scientific_api, scientific_requests),
            )
        finally:
            runner.run(running.__aexit__(None, None, None))
