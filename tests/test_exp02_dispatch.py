import unittest

from pilot0.stage2.exp02_dispatch import dispatch_sandbox


TEMPERATURE = {
    "scenario_id": "room_temperature_forecast",
    "parameters": {"room_id": "demo-room", "horizon_minutes": 15, "threshold_c": 25},
}
HEART_RATE = {
    "scenario_id": "heart_rate_from_beats",
    "parameters": {"subject_id": "demo-heart-01", "units": "seconds", "timestamps": [0, 0.8, 1.6]},
}


class DispatchSandboxTests(unittest.TestCase):
    def test_invented_horizon_reaches_instrumented_acp_for_a_structurally_valid_card(self):
        # A model invented the 15-minute horizon for a prompt that omitted it.
        with dispatch_sandbox() as sandbox:
            report = sandbox.probe(TEMPERATURE)

        self.assertEqual(report["http_status"], 202)
        self.assertTrue(report["dispatched"])
        self.assertEqual(report["etn_requests"], 1)
        self.assertEqual(report["acp_jobs"], 1)
        self.assertEqual(report["run"]["placement"], "acp")
        self.assertIn("submitting_job", [event["stage"] for event in report["run"]["events"]])
        self.assertIsNone(report["run"]["result"])

    def test_anx_validation_and_authorization_block_dispatch(self):
        missing = {"scenario_id": TEMPERATURE["scenario_id"], "parameters": {"room_id": "demo-room"}}
        with dispatch_sandbox() as sandbox:
            for report, status in ((sandbox.probe(missing), 422),
                                   (sandbox.probe(HEART_RATE, authenticated=False), 401)):
                with self.subTest(status=status):
                    self.assertEqual(report["http_status"], status)
                    self.assertFalse(report["dispatched"])
                    self.assertEqual(report["partner_requests"], [])
                    self.assertIsNone(report["run"])

    def test_heart_rate_dispatch_stays_at_etn_in_both_modes(self):
        with dispatch_sandbox() as sandbox:
            shadow = sandbox.probe(HEART_RATE)
            scientific = sandbox.execute(HEART_RATE)

        for report in (shadow, scientific):
            self.assertEqual(report["http_status"], 202)
            self.assertEqual(report["run"]["placement"], "etn")
            self.assertEqual(report["etn_requests"], 1)
            self.assertEqual(report["acp_jobs"], 0)
            self.assertIsNone(report["run"]["acp_job_id"])
        self.assertIsNone(shadow["run"]["result"])
        self.assertEqual(scientific["run"]["status"], "completed")
        self.assertEqual(scientific["run"]["result"]["mean_bpm"], 75)

    def test_scientific_forecast_runs_through_reference_acp(self):
        with dispatch_sandbox() as sandbox:
            report = sandbox.execute(TEMPERATURE)

        self.assertEqual(report["http_status"], 202)
        self.assertEqual(report["run"]["status"], "completed")
        self.assertEqual(report["acp_jobs"], 1)
        self.assertEqual(report["etn_requests"], 1)
        self.assertAlmostEqual(report["run"]["result"]["peak_c"], 28.62, places=2)
        self.assertEqual(len(report["run"]["result"]["forecast"]["points"]), 1)
