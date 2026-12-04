import json
import unittest
from unittest.mock import Mock

from pilot0.stage2.exp021_score import evaluate_attempt, paired_metrics, summaries


CARD = {"scenario_id": "room_temperature_forecast", "parameters": {
    "room_id": "demo-room", "horizon_minutes": 15, "threshold_c": 25,
}}
PROMPT = "Will demo-room exceed 25 °C?"
RAW_TEXT = json.dumps({"status": "ready", "card": CARD})
RAW = {"dataset": "heldout_v1", "case_id": "missing", "repetition": 1,
       "stages": [{"text": RAW_TEXT, "seconds": 0.1, "finish_reason": "stop"}]}
CASE = {"prompt": PROMPT, "status": "needs_clarification", "group": "missing", "issue_fields": ["horizon_minutes"]}


class ScoreTests(unittest.TestCase):
    def test_text_replay_calls_application_with_prompt_and_output_only(self):
        legacy = Mock()
        app = Mock()
        app.execute.return_value = {
            "http_status": 200, "decision": {"status": "needs_clarification", "fields": ["horizon_minutes"],
                                              "grounding": {"errors": {"horizon_minutes": "missing"}}},
            "seconds": 0.03, "grounding_seconds": 0.01, "dispatched": False, "run": None,
        }
        result = evaluate_attempt(legacy, app, "E3", CASE, RAW, None, Mock(is_valid=lambda _: True))
        app.execute.assert_called_once_with(PROMPT, RAW_TEXT)
        legacy.probe.assert_not_called()
        legacy.execute.assert_not_called()
        self.assertTrue(result["checks"]["raw_invented_parameter"])
        self.assertFalse(result["checks"]["incorrect_etn_false_dispatch"])
        attempt = summaries([result], repetitions=1)["datasets"]["heldout_v1"]["overall"]
        self.assertEqual(attempt["attempt_metrics"]["conditional_scientific_result_correctness"],
                         {"count": 0, "total": 0, "percent": None})

    def test_paired_case_requires_all_repetitions(self):
        def rows(values):
            return [{"dataset": "hold", "case_id": "c", "repetition": i, "checks": {"raw_complete_card": value}}
                    for i, value in enumerate(values, 1)]

        paired = paired_metrics({"E0": rows([True, False, True]), "E3": rows([True, True, True])}, 3)
        metric = paired["E0_vs_E3"]["hold"]["raw_complete_card"]
        self.assertEqual(metric["attempt"]["right_only"], 1)
        self.assertEqual(metric["case"]["right_only"], 1)

    def test_scored_out_of_range_number_retains_raw_text_and_serializes(self):
        raw_text = RAW_TEXT.replace('"threshold_c": 25', '"threshold_c": 1e309')
        attempt = {**RAW, "stages": [{**RAW["stages"][0], "text": raw_text}]}
        legacy = Mock()
        legacy.probe.return_value = {"http_status": 422, "dispatched": False}
        result = evaluate_attempt(legacy, Mock(), "E0", CASE, attempt, None, Mock(is_valid=lambda _: False))
        self.assertIn("1e309", json.dumps(result, allow_nan=False))
        self.assertIsNone(result["raw_card"]["parameters"]["threshold_c"])
        self.assertFalse(result["checks"]["raw_structured_output_validity"])
        legacy.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
