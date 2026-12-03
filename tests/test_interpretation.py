import json
import unittest

from pilot0.stage2.interpretation import parse_proposal


class InterpretationTests(unittest.TestCase):
    def test_valid_proposal(self):
        raw = '{"status":"ready","card":{"scenario_id":"heart_rate_from_beats","parameters":' \
              '{"subject_id":"demo-heart-01","units":"seconds","timestamps":[0,1]}}}'
        proposal = parse_proposal(raw)
        self.assertEqual(proposal.card.parameters.timestamps, [0, 1])

    def test_unsafe_or_invalid_proposals(self):
        for raw in (
            'not JSON', '{"status":"ready"}', '{"status":"ready","status":"unsupported"}',
            '{"status":"unsupported","code":"import os"}',
            '{"status":"needs_clarification","card":null}',
            '{"status":"ready","card":{"scenario_id":"invented","parameters":{}}}',
            '{"status":"ready","card":{"scenario_id":"cyp2c9_phenotype","parameters":{}}}',
            '{"status":"ready","card":{"scenario_id":"heart_rate_from_beats","parameters":'
            '{"subject_id":"demo-heart-01","units":"seconds","timestamps":[0,NaN]}}}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal(raw)
        for status in ("unsupported", "needs_clarification"):
            self.assertEqual(parse_proposal(json.dumps({"status": status})).status, status)
