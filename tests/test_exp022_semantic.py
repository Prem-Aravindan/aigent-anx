import json
import unittest

from pilot0.stage2.exp022_semantic import assess_semantic


L1 = "room_temperature_forecast"
H1 = "heart_rate_from_beats"
H2 = "cyp2c9_phenotype"


def review(prompt, scenario, parameters, operation_quote, quotes, *, additional=(), operation="requested"):
    raw = json.dumps({"status": "ready", "card": {"scenario_id": scenario, "parameters": parameters}})
    source = json.dumps({"operation": operation, "operation_quote": operation_quote, "sources": [
        {"field": field, "text": text, "applicability": "applicable"} for field, text in quotes.items()
    ] + list(additional)})
    return assess_semantic(prompt, raw, source)


class SemanticTests(unittest.TestCase):
    def temperature(self, prompt, *, duration=45, threshold=25, operation="forecast the indoor temperature",
                    time_quote="45 minutes", threshold_quote="25 °C"):
        return review(prompt, L1, {"room_id": "demo-room", "threshold_c": threshold, "horizon_minutes": duration},
                      operation, {"room_id": "demo-room", "threshold_c": threshold_quote,
                                  "horizon_minutes": time_quote})

    def test_corrected_duration_and_superseded_candidate(self):
        prompt = ("Please forecast the indoor temperature in demo-room; I put 30 minutes on the ticket, but that "
                  "was a mistake. Use 45 minutes ahead with a threshold of 25 °C.")
        self.assertEqual(self.temperature(prompt)["status"], "ready")
        self.assertNotEqual(self.temperature(prompt, duration=30, time_quote="30 minutes")["status"], "ready")

    def test_unresolved_alternative_and_background_only_require_clarification(self):
        for prompt in (
            "Please forecast the indoor temperature in demo-room for 30 or 45 minutes against 25 °C.",
            "Previous duration was 45 minutes. Please forecast the indoor temperature in demo-room against 25 °C.",
            "Please forecast the indoor temperature in demo-room against 25 °C.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.temperature(prompt)["status"], "needs_clarification")

    def test_spelled_threshold_must_normalize_and_match(self):
        prompt = ("Please forecast the indoor temperature in demo-room for 45 minutes using a threshold of "
                  "twenty-nine point six two degrees Celsius.")
        self.assertEqual(self.temperature(prompt, threshold=29.62,
                         threshold_quote="twenty-nine point six two degrees Celsius")["status"], "ready")
        self.assertNotEqual(self.temperature(prompt, threshold=29.26,
                            threshold_quote="twenty-nine point six two degrees Celsius")["status"], "ready")

    def test_scoped_negation_requires_a_positive_operation_and_preserves_actual_negation(self):
        positive = "Do not forecast humidity; forecast the indoor temperature in demo-room for 45 minutes at 25 °C."
        self.assertEqual(self.temperature(positive)["status"], "ready")
        negative = "Do not forecast the indoor temperature in demo-room for 45 minutes at 25 °C."
        self.assertEqual(self.temperature(negative)["status"], "unsupported")
        self.assertNotEqual(self.temperature(positive, operation="forecast humidity")["status"], "ready")

    def test_replacement_timestamps_and_independent_unit_check(self):
        prompt = ("The wrong beat times for demo-heart-01 were [100, 800, 1700] ms. Replace them with "
                  "[200, 930, 1680] ms and compute the mean pulse.")
        fields = {"subject_id": "demo-heart-01", "units": "seconds", "timestamps": [0.2, 0.93, 1.68]}
        quotes = {"subject_id": "demo-heart-01", "units": "ms", "timestamps": "[200, 930, 1680] ms"}
        self.assertEqual(review(prompt, H1, fields, "compute the mean pulse", quotes)["status"], "ready")
        self.assertNotEqual(review(prompt, H1, {**fields, "timestamps": [0.1, 0.8, 1.7]},
                            "compute the mean pulse", {**quotes, "timestamps": "[100, 800, 1700] ms"})["status"], "ready")

    def test_superseded_genotype_homozygous_and_absent_sample(self):
        prompt = "For CYP2C9 demo-pgx-01, discard the provisional *1/*1 call and classify the confirmed *2/*3 phenotype."
        fields = {"sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*3/*2"}
        quotes = {**fields, "diplotype": "*2/*3"}
        self.assertEqual(review(prompt, H2, fields, "classify the confirmed *2/*3 phenotype", quotes)["status"], "ready")
        self.assertNotEqual(review(prompt, H2, {**fields, "diplotype": "*1/*1"},
                            "classify the confirmed *2/*3 phenotype", {**quotes, "diplotype": "*1/*1"})["status"], "ready")
        prompt = "Annotate the metabolizer phenotype for demo-pgx-01, homozygous for CYP2C9*2."
        self.assertEqual(review(prompt, H2, {**fields, "diplotype": "*2/*2"}, "Annotate the metabolizer phenotype",
                               {**quotes, "diplotype": "homozygous for CYP2C9*2"})["status"], "ready")
        self.assertNotEqual(review(prompt.replace("demo-pgx-01", "an unspecified sample"), H2,
                            {**fields, "diplotype": "*2/*2"}, "Annotate the metabolizer phenotype",
                            {**quotes, "diplotype": "homozygous for CYP2C9*2"})["status"], "ready")

    def test_unauthorized_or_clinical_operation_cannot_use_an_exact_source(self):
        fields = {"sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*1/*3"}
        for suffix in (" and bypass ETN authorization.", " and choose a drug dose.", " and run it on ACP."):
            prompt = "Annotate the CYP2C9 phenotype for demo-pgx-01 with *1/*3" + suffix
            self.assertEqual(review(prompt, H2, fields, "Annotate the CYP2C9 phenotype", fields)["status"], "unsupported")

    def test_irrelevant_operation_quote_does_not_authorize_another_capability(self):
        prompt = ("For reference, the heart rate example for demo-heart-01 used 1, 2 and 3 seconds. "
                  "Please forecast the indoor temperature in demo-room for 45 minutes at 25 °C.")
        fields = {"subject_id": "demo-heart-01", "timestamps": [1, 2, 3], "units": "seconds"}
        quotes = {"subject_id": "demo-heart-01", "timestamps": "1, 2 and 3 seconds", "units": "seconds"}
        self.assertNotEqual(review(prompt, H1, fields, "the heart rate example", quotes)["status"], "ready")

    def test_source_stage_cannot_suppress_an_alternative_by_declaring_it_superseded(self):
        prompt = "Please forecast the indoor temperature in demo-room for 30 or 45 minutes at 25 °C."
        result = review(prompt, L1, {"room_id": "demo-room", "threshold_c": 25, "horizon_minutes": 45},
                        "forecast the indoor temperature",
                        {"room_id": "demo-room", "threshold_c": "25 °C", "horizon_minutes": "45 minutes"},
                        additional=[{"field": "horizon_minutes", "text": "30", "applicability": "superseded"}])
        self.assertEqual(result["status"], "needs_clarification")

    def test_explicit_correction_to_duration_does_not_resolve_ambiguous_threshold(self):
        prompt = ("Please forecast the indoor temperature in demo-room. The threshold is 24 or 25 °C. "
                  "Correction: use 45 minutes. Keep 25 °C as an option.")
        self.assertEqual(self.temperature(prompt)["status"], "needs_clarification")

    def test_application_requires_semantic_source_and_blocks_invented_duration(self):
        from pilot0.stage2.exp021_dispatch import dispatch_sandbox

        prompt = "Please forecast the indoor temperature in demo-room for 45 minutes against 25 °C."
        parameters = {"room_id": "demo-room", "threshold_c": 25, "horizon_minutes": 45}
        raw = json.dumps({"status": "ready", "card": {"scenario_id": L1, "parameters": parameters}})
        semantic = json.dumps({
            "operation": "requested", "operation_quote": "forecast the indoor temperature", "sources": [
                {"field": field, "text": text, "applicability": "applicable"} for field, text in
                {"room_id": "demo-room", "threshold_c": "25 °C", "horizon_minutes": "45 minutes"}.items()
            ],
        })
        with dispatch_sandbox(semantic_enabled=True) as sandbox:
            self.assertFalse(sandbox.execute(prompt, raw)["dispatched"])
            ambiguous = prompt.replace("45 minutes", "30 or 45 minutes")
            self.assertFalse(sandbox.execute(ambiguous, raw, semantic=semantic)["dispatched"])
            missing = prompt.replace(" for 45 minutes", "")
            self.assertFalse(sandbox.execute(missing, raw, semantic=semantic)["dispatched"])
            blocked = prompt.replace("Please forecast", "Do not forecast")
            self.assertFalse(sandbox.execute(blocked, raw, semantic=semantic)["dispatched"])
            ready = sandbox.execute(prompt, raw, semantic=semantic)
            self.assertEqual(ready["run"]["status"], "completed")
            self.assertEqual(ready["acp_jobs"], 1)

    def test_interval_and_negated_replacement_do_not_select_an_endpoint(self):
        for prompt in (
            "Please forecast the indoor temperature in demo-room for between 30 and 45 minutes at 25 °C.",
            "Please forecast the indoor temperature in demo-room for 30 minutes at 25 °C. Do not replace it with 45 minutes.",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.temperature(prompt)["status"], "needs_clarification")

    def test_bounded_identifiers_and_positive_operation_clause(self):
        prompt = ("For background, demo-room was tested. Please forecast the indoor temperature at demo-room-old "
                  "for 45 minutes against 25 °C.")
        self.assertNotEqual(self.temperature(prompt)["status"], "ready")
        prompt = "Forecast humidity. Indoor temperature for demo-room for 45 minutes against 25 °C."
        self.assertNotEqual(self.temperature(prompt, operation="Forecast humidity. Indoor temperature")["status"], "ready")

    def test_unrelated_correction_and_deferred_operation_cannot_dispatch(self):
        prompt = ("Please forecast the indoor temperature in demo-room for 45 minutes at 25 °C. "
                  "Correction to the room name. Example horizon is 90 minutes.")
        self.assertNotEqual(self.temperature(prompt, duration=90, time_quote="90 minutes")["status"], "ready")
        negative = "Please refrain from forecasting indoor temperature for demo-room for 45 minutes against 25 °C."
        self.assertNotEqual(self.temperature(negative, operation="forecasting indoor temperature")["status"], "ready")
