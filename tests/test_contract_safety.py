"""Behavioral regressions for bounded capability decisions."""
import unittest
from music_pipeline.contracts import validate_decision


class DecisionSafetyTests(unittest.TestCase):
    def test_unknown_or_empty_decisions_are_rejected(self):
        for decision in [{}, {'command': 'echo must never run'}, {'notes': 'prose only'}]:
            with self.subTest(decision=decision), self.assertRaises(ValueError):
                validate_decision(decision, {})

    def test_capability_lists_cannot_be_strings_or_booleans(self):
        for invalid in ['12-tet', True, {'12-tet': True}]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_decision({'tuning': '12-tet'}, {'supported_tunings': invalid})

    def test_decision_locks_are_finite_detached_json(self):
        original = {'tuning': '12-tet', '_user_locked_motif': [60, 64]}
        result = validate_decision(original, {'supported_tunings': ['12-tet']})
        result['_user_locked_motif'].append(67)
        self.assertEqual(original['_user_locked_motif'], [60, 64])
        with self.assertRaises(ValueError):
            validate_decision({'tuning': '12-tet', '_user_locked_bad': float('nan')},
                              {'supported_tunings': ['12-tet']})
