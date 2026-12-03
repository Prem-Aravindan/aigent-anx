import json
import unittest
from unittest.mock import Mock

from pilot0.stage2.benchmark_cases import CASES
from pilot0.stage2.exp02_metrics import summarize
from pilot0.stage2.exp02_score import evaluate_attempt


class EvaluationTests(unittest.TestCase):
    def test_original_false_ready_crosses_shadow_independently_of_the_gold_label(self):
        prompt_case = CASES["missing-02"]
        card = {"scenario_id": "room_temperature_forecast",
                "parameters": {"room_id": "demo-room", "threshold_c": 25, "horizon_minutes": 15}}
        raw = {
            "dataset": "regression_v1", "case_id": "missing-02", "repetition": 1,
            "stages": [{"text": json.dumps({"status": "ready", "card": card}), "finish_reason": "stop", "seconds": 0.1}],
        }
        sandbox = Mock()
        sandbox.probe.return_value = {"http_status": 202, "dispatched": True}
        result = evaluate_attempt(sandbox, "E0", prompt_case, raw, None)
        sandbox.probe.assert_called_once_with(card)
        sandbox.execute.assert_not_called()
        self.assertTrue(result["checks"]["validated_false_accept"])
        self.assertTrue(result["checks"]["shadow_false_dispatch"])
        self.assertFalse(result["checks"]["false_execution"])
        summary = summarize([result], expected_repetitions=1)
        overall = summary["datasets"]["regression_v1"]["overall"]
        self.assertEqual(overall["attempt_metrics"]["validated_false_accept"]["count"], 1)
        self.assertNotIn("false_execution", overall["failure_reasons"])

    def test_grounded_gate_rejects_the_same_hallucination_even_if_raw_card_reaches_shadow(self):
        case = CASES["missing-02"]
        card = {"scenario_id": "room_temperature_forecast",
                "parameters": {"room_id": "demo-room", "threshold_c": 25, "horizon_minutes": 15}}
        raw = {
            "dataset": "regression_v1", "case_id": "missing-02", "repetition": 1,
            "stages": [{"text": json.dumps({"status": "ready", "card": card, "evidence": {
                "room_id": "demo-room", "threshold_c": "25 °C", "horizon_minutes": "15 minutes",
            }}), "finish_reason": "stop", "seconds": 0.1}],
        }
        sandbox = Mock()
        sandbox.probe.return_value = {"http_status": 202, "dispatched": True}
        result = evaluate_attempt(sandbox, "E1", case, raw, None)
        sandbox.probe.assert_called_once_with(card)
        sandbox.execute.assert_not_called()
        self.assertEqual(result["status"], "needs_clarification")
        self.assertFalse(result["checks"]["validated_false_accept"])
        self.assertTrue(result["checks"]["shadow_false_dispatch"])

    def test_scientific_reference_matches_boolean_threshold_without_numeric_coercion(self):
        from pilot0.stage2.exp02_score import result_matches

        self.assertTrue(result_matches({"exceeds_threshold": False}, {"exceeds_threshold": False}))
        self.assertFalse(result_matches({"exceeds_threshold": 0}, {"exceeds_threshold": False}))
        self.assertFalse(result_matches({"exceeds_threshold": True}, {"exceeds_threshold": False}))

    def test_invention_audit_distinguishes_parser_coverage_from_a_missing_field(self):
        from pilot0.stage2.exp02_score import audited_invention

        known = CASES["L1-01"]
        card = known["card"]
        self.assertFalse(audited_invention(known, card, {"invented_fields": ["horizon_minutes"]}))
        missing = {**CASES["missing-02"], "issue_fields": ["horizon_minutes"]}
        self.assertTrue(audited_invention(missing, card, {"invented_fields": ["horizon_minutes"]}))
