import json
import unittest

from pilot0.stage2.exp02_interpretation import assess, ground


class GroundingTests(unittest.TestCase):
    def temperature(self, prompt, horizon, horizon_evidence):
        return assess("E1", prompt, [{"finish_reason": "stop", "text": json.dumps({
            "status": "ready", "card": {
                "scenario_id": "room_temperature_forecast",
                "parameters": {"room_id": "demo-room", "threshold_c": 24, "horizon_minutes": horizon},
            }, "evidence": {"room_id": "demo-room", "threshold_c": "24 °C", "horizon_minutes": horizon_evidence},
        })}])

    def test_explicit_and_normalized_values(self):
        outcome = self.temperature("Check demo-room against 24 °C for one hour.", 60, "one hour")
        self.assertEqual(outcome["status"], "ready")
        self.assertEqual(outcome["evidence"]["horizon_minutes"]["source"], "normalized")

    def test_invented_horizon_and_value_mismatch(self):
        for prompt, quote in (
            ("Check demo-room against 24 °C.", "15 minutes"),
            ("Check demo-room against 24 °C for 60 minutes.", "60 minutes"),
        ):
            with self.subTest(prompt=prompt):
                outcome = self.temperature(prompt, 15, quote)
                self.assertEqual(outcome["status"], "needs_clarification")
                self.assertIn("horizon_minutes", outcome["fields"])
                self.assertNotIn("card", outcome)

    def test_competing_quantity_cannot_be_cherry_picked(self):
        for prompt in (
            "Check demo-room against 24 °C for 30 or 60 minutes.",
            "Check demo-room against 24 °C for 15 minutes or 60 minutes.",
        ):
            outcome = self.temperature(prompt, 60, "60 minutes")
            self.assertEqual(outcome["status"], "needs_clarification")
            self.assertIn("horizon_minutes", outcome["fields"])

    def test_timestamp_conversion_requires_the_complete_sequence(self):
        prompt = "For demo-heart-01, use 200, 900 and 1600 milliseconds."
        card = {"scenario_id": "heart_rate_from_beats", "parameters": {
            "subject_id": "demo-heart-01", "units": "seconds", "timestamps": [0.2, 0.9, 1.6],
        }}
        evidence = {"subject_id": "demo-heart-01", "units": "milliseconds",
                    "timestamps": "200, 900 and 1600 milliseconds"}
        self.assertFalse(ground(prompt, card, evidence)["errors"])
        card["parameters"]["timestamps"] = [0.9, 1.6]
        evidence["timestamps"] = "900 and 1600 milliseconds"
        self.assertIn("timestamps", ground(prompt, card, evidence)["invented_fields"])

    def test_reversed_alleles_are_equivalent_and_unknown_is_rejected(self):
        card = {"scenario_id": "cyp2c9_phenotype", "parameters": {
            "gene": "CYP2C9", "sample_id": "demo-pgx-01", "diplotype": "*1/*3",
        }}
        evidence = {"gene": "CYP2C9", "sample_id": "demo-pgx-01", "diplotype": "*3/*1"}
        self.assertFalse(ground("Check CYP2C9 *3/*1 for demo-pgx-01.", card, evidence)["errors"])
        self.assertIn("diplotype", ground("Check CYP2C9 *3/*7 for demo-pgx-01.", card, evidence)["errors"])

    def test_exp01_seven_case_regressions(self):
        from pilot0.stage2.benchmark_cases import CASES
        from pilot0.stage2.exp02_interpretation import parameter_sources

        for case_id in ("L1-01", "L1-02", "L1-04", "H2-04", "H2-05", "missing-01", "missing-02"):
            with self.subTest(case_id=case_id):
                case = CASES[case_id]
                prompt = case["prompt"]
                card = case["card"]
                if card:
                    sources = parameter_sources(prompt, card["scenario_id"])
                    proposal = {"status": "ready", "card": card,
                                "evidence": {name: spans[0][0] for name, spans in sources.items()}}
                elif case_id == "missing-01":
                    proposal = {"status": "needs_clarification", "fields": ["threshold_c"]}
                else:
                    # Repeat the model's actual false-ready 15-minute proposal.
                    outcome = self.temperature(prompt, 15, "15 minutes")
                    self.assertEqual(outcome["status"], "needs_clarification")
                    self.assertIn("horizon_minutes", outcome["fields"])
                    continue
                outcome = assess("E1", prompt, [{"finish_reason": "stop", "text": json.dumps(proposal)}])
                self.assertEqual(outcome["status"], case["status"])
