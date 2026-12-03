import sqlite3
from uuid import uuid4

from pilot0.contracts import ForecastJob
from pilot0.forecast import fit_forecast
from pilot0.synthetic import history
from test_integration import ServiceTests


class Stage2Tests(ServiceTests):
    def submit(self, scenario_id, parameters, key=None):
        return self.client.post(
            self.urls["anx"] + "/api/experimental/v1/runs",
            json={"scenario_id": scenario_id, "parameters": parameters},
            headers={"Idempotency-Key": key or str(uuid4())},
        )

    def job_count(self):
        with sqlite3.connect(self.acp_database) as db:
            return db.execute("SELECT COUNT(*) FROM records").fetchone()[0]

    def test_scientific_references_and_repeatability(self):
        forecast = fit_forecast(ForecastJob(run_id=uuid4(), horizon_minutes=60, history=history()))
        cases = [
            ("room_temperature_forecast", {"room_id": "demo-room", "horizon_minutes": 60,
                                          "threshold_c": 25}, "acp", 1),
            ("heart_rate_from_beats", {"subject_id": "demo-heart-01", "units": "seconds",
                                      "timestamps": [0, 0.8, 1.6, 2.4, 3.2]}, "etn", 0),
            ("cyp2c9_phenotype", {"sample_id": "demo-pgx-01", "gene": "CYP2C9",
                                  "diplotype": "*1/*3"}, "etn", 0),
        ]
        for scenario_id, parameters, placement, jobs in cases:
            with self.subTest(scenario=scenario_id):
                before = self.job_count()
                key = str(uuid4())
                first = self.finished(self.submit(scenario_id, parameters, key))
                duplicate = self.submit(scenario_id, parameters, key)
                repeat = self.finished(self.submit(scenario_id, parameters))
                self.assertEqual(duplicate.status_code, 200)
                self.assertEqual(duplicate.json()["id"], first["id"])
                self.assertEqual(first["placement"], placement)
                self.assertEqual(bool(first["acp_job_id"]), bool(jobs))
                self.assertEqual(first["status"], "completed", first)
                self.assertEqual(first["result"], repeat["result"])
                self.assertEqual(self.job_count() - before, 2 * jobs)
                result = first["result"]
                if jobs:
                    self.assertEqual(result["forecast"], forecast.model_dump(mode="json"))
                    self.assertEqual(result["peak_c"], max(p.temperature_c for p in forecast.points))
                    self.assertEqual(result["exceeds_threshold"], result["peak_c"] > 25)
                elif scenario_id == "heart_rate_from_beats":
                    self.assertEqual(result["mean_bpm"], 75)
                else:
                    self.assertEqual(result["activity_score"], 1)
                    self.assertEqual(result["phenotype"], "intermediate metabolizer")

    def test_invalid_cards_do_not_start_runs(self):
        heart = {"subject_id": "demo-heart-01", "units": "seconds", "timestamps": [0, 1]}
        before = self.job_count()
        for changes in ({"units": "milliseconds"}, {"timestamps": [0, 0]}, {"timestamps": [1]},
                        {"timestamps": [2, 1]}, {"timestamps": [0, 5e-324]},
                        {"subject_id": "private-patient"}, {"url": "https://example.org"}):
            self.assertEqual(self.submit("heart_rate_from_beats", heart | changes).status_code, 422)
        self.assertEqual(self.submit("heart_rate_from_beats", {}).status_code, 422)
        self.assertEqual(self.submit("unknown", {}).status_code, 422)
        self.assertEqual(self.submit("room_temperature_forecast",
                         {"room_id": "other-room", "threshold_c": 25, "horizon_minutes": 60}).status_code, 422)
        self.assertEqual(self.submit("cyp2c9_phenotype",
                         {"sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*1/*7"}).status_code, 422)
        for timestamp in ("NaN", "1e309"):
            response = self.client.post(
                self.urls["anx"] + "/api/experimental/v1/runs",
                content='{"scenario_id":"heart_rate_from_beats","parameters":'
                        '{"subject_id":"demo-heart-01","units":"seconds","timestamps":[0,' + timestamp + ']}}',
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.job_count(), before)
