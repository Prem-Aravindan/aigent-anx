import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack
from datetime import datetime, timedelta
from uuid import uuid4

import httpx


def open_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        cls.client = stack.enter_context(httpx.Client(timeout=4, trust_env=False))
        cls.urls = {service: f"http://127.0.0.1:{open_port()}" for service in ("etn", "acp", "anx")}
        env = {
            **os.environ,
            "ANX_DB_PATH": f"{folder}/anx.sqlite3",
            "ACP_DB_PATH": f"{folder}/acp.sqlite3",
            "ETN_BASE_URL": cls.urls["etn"],
            "ACP_BASE_URL": cls.urls["acp"],
            "ANX_API_TOKEN": "",
            "ETN_API_TOKEN": "",
            "ETN_INTERVAL_MINUTES": "15",
            "ACP_API_TOKEN": "",
            "ANX_ETN_TOKEN": "",
            "ANX_ACP_TOKEN": "",
        }
        def launch(service, url, settings):
            process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", f"pilot0.{service}:app",
                 "--port", url.rsplit(":", 1)[1], "--log-level", "warning"],
                env=settings,
            )
            stack.callback(stop_process, process)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                try:
                    if cls.client.get(url + "/healthz").is_success:
                        break
                except httpx.ConnectError:
                    if process.poll() is not None:
                        raise RuntimeError(f"{service} stopped before it was ready.") from None
                time.sleep(0.1)
            else:
                raise RuntimeError(f"{service} did not start.")

        for service, url in cls.urls.items():
            launch(service, url, env)
        cls.dense_etn_url = f"http://127.0.0.1:{open_port()}"
        cls.dense_anx_url = f"http://127.0.0.1:{open_port()}"
        launch("etn", cls.dense_etn_url, {**env, "ETN_INTERVAL_MINUTES": "5"})
        launch("anx", cls.dense_anx_url, {
            **env, "ETN_BASE_URL": cls.dense_etn_url, "ANX_DB_PATH": f"{folder}/dense-anx.sqlite3",
        })

    def create_run(self, payload, key, *, anx_url=None):
        return self.client.post(
            (anx_url or self.urls["anx"]) + "/api/v1/runs",
            json=payload,
            headers={"Idempotency-Key": key},
        )

    def finished(self, response, *, anx_url=None):
        self.assertEqual(response.status_code, 202, response.text)
        url = (anx_url or self.urls["anx"]) + response.headers["Location"]
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            run = self.client.get(url).raise_for_status().json()
            if run["status"] in ("completed", "failed"):
                return run
            time.sleep(0.1)
        self.fail("Run did not reach a terminal status.")

    def test_forecast_and_repeat_submission(self):
        key = str(uuid4())
        run = self.finished(self.create_run({}, key))
        self.assertEqual(run["status"], "completed", run)
        result = run["result"]
        self.assertEqual(result["reading_count"], 2880)
        self.assertEqual(len(result["forecast"]["points"]), 4)
        self.assertEqual(result["forecast"]["training_windows"], 2869)
        self.assertEqual(result["peak_c"], 28.89)
        self.assertEqual(result["exceeds_threshold"], result["peak_c"] > 25)
        self.assertEqual(
            list(dict.fromkeys(event["stage"] for event in run["events"])),
            ["queued", "requesting_data", "submitting_job", "waiting_for_forecast", "completed"],
        )
        job_url = f"{self.urls['acp']}/api/v1/jobs/{run['acp_job_id']}"
        job = self.client.get(job_url).raise_for_status().json()
        self.assertEqual(job["run_id"], run["id"])
        self.assertEqual(job["result"], result["forecast"])
        repeat = self.create_run({}, key)
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(repeat.json()["id"], run["id"])
        self.assertEqual(repeat.json()["acp_job_id"], run["acp_job_id"])
        self.assertEqual(self.create_run({"threshold_c": 24}, key).status_code, 409)

    def test_etn_sampling_and_acp_forecast_intervals_are_independent(self):
        response = self.create_run(
            {"history_days": 7, "forecast_interval_minutes": 10, "horizon_minutes": 60},
            str(uuid4()), anx_url=self.dense_anx_url,
        )
        run = self.finished(response, anx_url=self.dense_anx_url)
        self.assertEqual(run["status"], "completed", run)
        result = run["result"]
        self.assertEqual(result["history_interval_minutes"], 5)
        self.assertEqual(result["reading_count"], 2016)
        last = datetime.fromisoformat(result["recent_observations"][-1]["at"])
        self.assertEqual(
            [datetime.fromisoformat(point["at"]) for point in result["forecast"]["points"]],
            [last + timedelta(minutes=step) for step in range(10, 61, 10)],
        )
        calls = [
            entry["call"] for entry in run["events"]
            if entry["call"] and entry["call"]["elapsed_ms"] is None
        ]
        self.assertTrue(calls[0]["path"].endswith("?days=7"))
        self.assertEqual(sum(call["method"] == "POST" for call in calls), 1)

    def test_acp_accepts_ordered_irregular_history(self):
        dataset = self.client.get(
            self.dense_etn_url + "/api/v1/rooms/demo-room/history", params={"days": 1},
        ).raise_for_status().json()
        del dataset["readings"][-5]
        payload = {
            "run_id": str(uuid4()), "horizon_minutes": 60, "forecast_interval_minutes": 10,
            "history": dataset,
        }
        endpoint = self.urls["acp"] + "/api/v1/jobs"
        self.assertEqual(self.client.post(endpoint, json=payload).status_code, 422)
        del dataset["interval_minutes"]
        response = self.client.post(endpoint, json=payload)
        self.assertEqual(response.status_code, 202, response.text)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            job = self.client.get(self.urls["acp"] + response.headers["Location"]).raise_for_status().json()
            if job["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        self.assertEqual(job["status"], "completed", job)
        self.assertEqual(len(job["result"]["points"]), 6)

    def test_unknown_room_stops_before_acp(self):
        run = self.finished(self.create_run({"room_id": "unknown"}, str(uuid4())))
        self.assertEqual(run["status"], "failed")
        self.assertIsNone(run["acp_job_id"])
        self.assertIn("could not find", run["error"])

    def test_openapi_and_scenario_validation(self):
        for url in self.urls.values():
            self.assertTrue(self.client.get(url + "/openapi.json").is_success)
        self.assertEqual(self.create_run({"horizon_minutes": 50}, str(uuid4())).status_code, 422)
        self.assertEqual(self.create_run({"forecast_interval_minutes": 7}, str(uuid4())).status_code, 422)

    def test_temperature_prompt_and_live_call_trace(self):
        response = self.client.post(
            self.urls["anx"] + "/api/v1/runs/from-prompt",
            json={"prompt": "Will the demo room go above twenty-five degrees Celsius in the next hour?"},
        )
        self.assertEqual(response.status_code, 202, response.text)
        run_url = self.urls["anx"] + response.headers["Location"]
        with self.client.stream("GET", run_url + "/events") as stream:
            self.assertTrue(stream.headers["Content-Type"].startswith("text/event-stream"))
            snapshots = [json.loads(line[6:]) for line in stream.iter_lines() if line.startswith("data: ")]
        run = snapshots[-1]
        self.assertEqual(run["status"], "completed", run)
        self.assertEqual(run["scenario"]["threshold_c"], 25)
        self.assertEqual(run["scenario"]["horizon_minutes"], 60)
        calls = [event["call"] for event in run["events"] if event["call"]]
        requests = [(call["service"], call["method"]) for call in calls if call["elapsed_ms"] is None]
        self.assertEqual(
            requests[:2], [("ETN", "GET"), ("ACP", "POST")],
        )
        self.assertTrue(requests[2:])
        self.assertEqual(set(requests[2:]), {("ACP", "GET")})
        statuses = [call["status_code"] for call in calls if call["status_code"] is not None]
        self.assertEqual(statuses[:2], [200, 202])
        self.assertEqual(set(statuses[2:]), {200})

    def test_prompt_edits_and_ambiguity(self):
        endpoint = self.urls["anx"] + "/api/v1/runs/from-prompt"
        run = self.finished(self.client.post(
            endpoint, json={"prompt": "Will room demo-room exceed 30 °C in the next 45 minutes?"},
        ))
        self.assertEqual(run["scenario"]["threshold_c"], 30)
        self.assertEqual(run["scenario"]["horizon_minutes"], 45)
        self.assertEqual(len(run["result"]["forecast"]["points"]), 3)
        self.assertFalse(run["result"]["exceeds_threshold"])
        ambiguous = self.client.post(
            endpoint, json={"prompt": "Will the room exceed 20 °C or 30 °C in the next hour?"},
        )
        self.assertEqual(ambiguous.status_code, 422)
        self.assertIn("one threshold", ambiguous.json()["detail"])
