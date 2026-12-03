"""Boundary behavior guards for the static-quality audit, without model calls."""
import unittest


class QualityBoundaryRegressions(unittest.TestCase):
    def test_original_state_contract_reexports_remain_identical(self):
        from music_pipeline import contracts, state
        self.assertIs(state.create_run, contracts.create_run)
        self.assertIs(state.TransitionError, contracts.TransitionError)
        self.assertIs(state.transition, contracts.transition)

    def test_endpoint_without_hostname_is_rejected_as_value_error(self):
        from music_pipeline.engines.local_llm import validate_endpoint
        with self.assertRaises(ValueError):
            validate_endpoint('http:///v1')