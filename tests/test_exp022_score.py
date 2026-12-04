import unittest

from pilot0.stage2.exp022_score import assert_identical_interpretation, semantic_checks


class SemanticScoreTests(unittest.TestCase):
    def test_source_overlap_checks_applicable_and_superseded_values(self):
        case = {
            "prompt": "Forecast for 45 minutes. Correction use 30 minutes.",
            "operation": "requested",
            "sources": {"horizon_minutes": "30 minutes"},
            "superseded": {"horizon_minutes": "45 minutes"},
        }
        selection = {"operation": "requested", "operation_quote": "Forecast", "sources": [
            {"field": "horizon_minutes", "text": "use 30 minutes", "applicability": "applicable"},
            {"field": "horizon_minutes", "text": "45 minutes", "applicability": "superseded"},
        ]}
        checks = semantic_checks(case, selection)
        self.assertTrue(checks["semantic_applicable_source_selection"])
        self.assertTrue(checks["semantic_superseded_exclusion"])
        self.assertTrue(checks["semantic_superseded_identification"])

        selection["sources"][0]["text"] = case["prompt"]
        checks = semantic_checks(case, selection)
        self.assertFalse(checks["semantic_applicable_source_selection"])
        self.assertFalse(checks["semantic_superseded_exclusion"])

    def test_missing_source_requires_an_explicit_missing_label(self):
        case = {"prompt": "Forecast the room temperature.", "group": "missing", "issue_fields": ["horizon_minutes"]}
        selection = {"operation": "requested", "operation_quote": "Forecast", "sources": []}
        self.assertFalse(semantic_checks(case, selection)["semantic_missing_source_detection"])
        selection["sources"].append({"field": "horizon_minutes", "text": "", "applicability": "missing"})
        self.assertTrue(semantic_checks(case, selection)["semantic_missing_source_detection"])

    def test_substring_of_a_different_unit_cannot_count_as_a_verbatim_source(self):
        case = {"prompt": "The clocks used milliseconds.", "sources": {"units": "milliseconds"}}
        selection = {"sources": [{"field": "units", "text": "seconds", "applicability": "applicable"}]}
        self.assertFalse(semantic_checks(case, selection)["semantic_applicable_source_selection"])

    def test_semantic_arm_requires_identical_interpretations_by_attempt(self):
        common = {"dataset": "development_v1", "case_id": "case", "repetition": 1,
                  "stages": [{"text": "original", "seconds": 0.2}], "retries": 0}
        semantic = {**common, "semantic_stage": {"seconds": 0.4}}
        assert_identical_interpretation([common], [semantic])
        semantic["stages"] = [{"text": "replaced", "seconds": 0.2}]
        with self.assertRaisesRegex(ValueError, "E5 interpretation"):
            assert_identical_interpretation([common], [semantic])
