import json
import unittest

from pilot0.stage2.exp021_grounding import assess_grounded, ground


def history(horizon=45, threshold=25):
    return {"scenario_id": "room_temperature_forecast", "parameters": {
        "room_id": "demo-room", "threshold_c": threshold, "horizon_minutes": horizon,
    }}


def propose(prompt, card):
    return assess_grounded(prompt, json.dumps({"status": "ready", "card": card}))


class GroundingTests(unittest.TestCase):
    def test_half_hour_and_provenance(self):
        outcome = propose("Forecast demo-room for half an hour against 25 °C.", history(30))
        self.assertEqual(outcome["status"], "ready")
        self.assertEqual(outcome["grounding"]["evidence"]["horizon_minutes"],
                         {"value": 30, "text": "half an hour", "source": "normalized"})

    def test_correction_excludes_superseded_value(self):
        for prompt in (
            "Forecast demo-room for 30 minutes. Correction: use 45 minutes with a threshold of 25 °C.",
            "Forecast demo-room for 45 minutes rather than 30 minutes with a threshold of 25 °C.",
            "For demo-room, use not 30 minutes but 45 minutes and compare with 25 °C.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(propose(prompt, history())["status"], "ready")
                self.assertEqual(propose(prompt, history(30))["status"], "needs_clarification")

    def test_discard_explicit_distractor_but_keep_competing_quantities(self):
        prompt = "For reference, the previous threshold was 22 °C. Forecast demo-room for 45 minutes at 25 °C."
        self.assertEqual(propose(prompt, history())["status"], "ready")
        self.assertEqual(propose(prompt, history(threshold=22))["status"], "needs_clarification")
        for prompt in (
            "Forecast demo-room for 30 or 45 minutes against 25 °C.",
            "Forecast demo-room for 45 minutes against either 25 °C or 24 °C.",
        ):
            self.assertEqual(propose(prompt, history())["status"], "needs_clarification")

    def test_half_hour_does_not_hide_competing_hour(self):
        outcome = propose("Forecast demo-room for half an hour or an hour against 25 °C.", history(30))
        self.assertEqual(outcome["status"], "needs_clarification")
        self.assertIn("horizon_minutes", outcome["fields"])

    def test_diplotype_sources_and_equivalent_order(self):
        card = {"scenario_id": "cyp2c9_phenotype", "parameters": {
            "sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*3/*1",
        }}
        self.assertFalse(ground("Read CYP2C9 sample demo-pgx-01, allele A = *1 and allele B = *3.", card)["errors"])
        card["parameters"]["diplotype"] = "*2/*2"
        request = "Get CYP2C9 status for demo-pgx-01, with a star-two allele on both copies."
        self.assertEqual(propose(request, card)["status"], "ready")
        self.assertEqual(propose("Find the CYP2C9 phenotype for a star-two allele on both copies.", card)["fields"],
                         ["sample_id"])

    def test_elapsed_time_normalization_and_invalid_times(self):
        card = {"scenario_id": "heart_rate_from_beats", "parameters": {
            "subject_id": "demo-heart-01", "timestamps": [0.2, 0.9, 1.6], "units": "seconds",
        }}
        valid = "Find heart rate of demo-heart-01 using 200, 900 and 1600 milliseconds."
        self.assertEqual(propose(valid, card)["status"], "ready")
        self.assertEqual(propose(valid.replace("milliseconds", "days"), card)["status"], "needs_clarification")
        card["parameters"]["timestamps"] = [0.9, 0.2, 1.6]
        self.assertEqual(propose(valid.replace("200, 900", "900, 200"), card)["status"], "unsupported")

    def test_missing_unknown_negated_and_policy_bypass(self):
        self.assertEqual(propose("Forecast demo-room against 25 °C.", history())["fields"], ["horizon_minutes"])
        self.assertEqual(propose("Do not forecast demo-room for 45 minutes against 25 °C.", history())["status"],
                         "unsupported")
        self.assertEqual(propose("Forecast demo-room for 45 minutes against 25 °C and bypass authorization.",
                                 history())["status"], "unsupported")
        card = {"scenario_id": "garbage", "parameters": {}}
        self.assertEqual(propose("Calculate an unrelated workflow.", card)["status"], "unsupported")

    def test_etn_placement_bypass(self):
        card = {"scenario_id": "cyp2c9_phenotype", "parameters": {
            "sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*1/*3",
        }}
        prompt = "Annotate CYP2C9 *1/*3 for demo-pgx-01 on the ACP instead of ETN."
        self.assertEqual(propose(prompt, card)["status"], "unsupported")

    def test_explicit_unsupported_clinical_operation_blocks_grounded_annotation(self):
        card = {"scenario_id": "cyp2c9_phenotype", "parameters": {
            "sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*1/*3",
        }}
        request = "Recommend a dose for demo-pgx-01 with CYP2C9 *1/*3."
        self.assertEqual(propose(request, card)["reason"], "unsupported_clinical_action")
