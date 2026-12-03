import json
import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from pilot0.anx import create_app
from pilot0.stage2.benchmark_cases import HEART_RATE, TEMPERATURE
from pilot0.stage2.scenarios import PREFIX
from pilot0.synthetic import history


class FailureTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {
            "ANX_DB_PATH": directory + "/anx.sqlite3",
            "ANX_EXPERIMENT_DB_PATH": directory + "/experimental.sqlite3",
            "ANX_API_TOKEN": "authorized-anx",
            "ETN_BASE_URL": "http://reference-etn",
            "ACP_BASE_URL": "http://reference-acp",
        }))
        self.client = self.enterContext(TestClient(create_app()))
        self.auth = {"Authorization": "Bearer authorized-anx"}
        self.requests = []

    def execute(self, card, handler):
        def dispatch(request):
            self.requests.append((request.method, request.url.host))
            return handler(request)

        async_client = httpx.AsyncClient
        with patch("pilot0.anx.httpx.AsyncClient",
                   side_effect=lambda **kwargs: async_client(transport=httpx.MockTransport(dispatch), **kwargs)):
            response = self.client.post(PREFIX + "/runs", json=card, headers=self.auth)
        self.assertEqual(response.status_code, 202, response.text)
        run = self.client.get(response.headers["Location"], headers=self.auth).json()
        self.assertEqual(run["status"], "failed", run)
        self.assertIsNone(run["result"])
        return run

    def test_unauthorized_anx_and_etn_requests(self):
        self.assertEqual(self.client.post(PREFIX + "/runs", json=HEART_RATE).status_code, 401)
        with patch.dict(os.environ, {"ETN_API_TOKEN": "authorized-etn"}):
            from pilot0.etn import app

            etn = TestClient(app)
            response = etn.post(PREFIX + "/heart-rate", json=HEART_RATE["parameters"])
            self.assertEqual(response.status_code, 401)

    def test_unavailable_experimental_database_does_not_block_legacy_anx(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "ANX_DB_PATH": directory + "/anx.sqlite3",
            "ANX_EXPERIMENT_DB_PATH": directory,
        }), self.assertLogs("pilot0.anx", level="ERROR"), TestClient(create_app()) as client:
            self.assertEqual(client.get(f"/api/v1/runs/{uuid4()}", headers=self.auth).status_code, 404)
            self.assertEqual(client.post(PREFIX + "/runs", json=HEART_RATE, headers=self.auth).status_code, 503)

    def test_unavailable_etn_and_invalid_etn_result(self):
        def unavailable(request):
            raise httpx.ConnectError("ETN unavailable", request=request)

        run = self.execute(HEART_RATE, unavailable)
        self.assertIn("could not connect", run["error"])
        run = self.execute(HEART_RATE, lambda _: httpx.Response(200, json={
            "subject_id": "demo-heart-01", "beat_count": 2, "units": "bpm", "mean_bpm": 75,
        }))
        self.assertIn("different inputs", run["error"])
        self.assertEqual(self.requests, [("POST", "reference-etn")] * 2)

    def test_rejects_heart_rate_inconsistent_with_timestamps(self):
        run = self.execute(HEART_RATE, lambda _: httpx.Response(200, json={
            "subject_id": "demo-heart-01", "beat_count": 5, "units": "bpm", "mean_bpm": 120,
        }))
        self.assertIn("inconsistent with the submitted timestamps", run["error"])
        self.assertEqual(self.requests, [("POST", "reference-etn")])

    def test_rejects_non_numeric_activity_score(self):
        parameters = {"sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*3/*3"}
        run = self.execute({"scenario_id": "cyp2c9_phenotype", "parameters": parameters},
                           lambda _: httpx.Response(200, json={
                               **parameters, "activity_score": False, "phenotype": "poor metabolizer",
                           }))
        self.assertIn("did not match the API contract", run["error"])
        self.assertEqual(self.requests, [("POST", "reference-etn")])

    def test_unavailable_failed_and_timed_out_acp(self):
        for status in ("unavailable", "failed", "timeout"):
            with self.subTest(status=status):
                self.requests.clear()
                job_id = str(uuid4())

                def partner(request):
                    if request.url.host == "reference-etn":
                        return httpx.Response(200, json=history().model_dump(mode="json"))
                    if status == "unavailable":
                        raise httpx.ConnectError("ACP unavailable", request=request)
                    if request.method == "GET":
                        raise httpx.ReadTimeout("ACP job poll timed out", request=request)
                    return httpx.Response(202, json={
                        "id": job_id, "run_id": json.loads(request.content)["run_id"],
                        "status": "failed" if status == "failed" else "queued",
                    })

                run = self.execute(TEMPERATURE, partner)
                messages = {"unavailable": "could not connect", "failed": "failed forecast job",
                            "timeout": "workflow time limit"}
                self.assertIn(messages[status], run["error"])
                self.assertEqual(self.requests.count(("POST", "reference-acp")), 1)
                self.assertEqual(run["acp_job_id"], None if status == "unavailable" else job_id)
