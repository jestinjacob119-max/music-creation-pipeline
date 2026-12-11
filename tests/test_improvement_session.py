"""Tests for wiring the pure engine to real takes (music_pipeline/improvement_session.py)."""
import pytest

from music_pipeline import analysis
from music_pipeline import improvement_session as IS


BASELINE = {'target_lufs': -20.0, 'true_peak_db': -1.0, 'spectral_tilt': 0.0, 'stereo_width': 0.5}


def _measure_linear(full):
    """A deterministic stand-in measurement (real measurement is analysis.measure_mix)."""
    return {
        'integrated_lufs_error': abs(full['target_lufs'] + 14.0),
        'true_peak_db': full['true_peak_db'] + 1.0,
        'spectral_tilt_error': abs(full['spectral_tilt']),
        'stereo_balance_error': 0.0,
    }


# --------------------------------------------------------------------------- propose
def test_propose_candidates_deterministic_and_bounded():
    a = IS.propose_mix_candidates(BASELINE, budget=6, exploration_fraction=0.2, seed=7)
    b = IS.propose_mix_candidates(BASELINE, budget=6, exploration_fraction=0.2, seed=7)
    assert a == b
    assert 0 < len(a) <= 6
    for candidate in a:
        assert isinstance(candidate, dict) and candidate
        assert set(candidate) <= set(analysis.MIX_PARAM_KEYS)
        for name, value in candidate.items():
            low, high = analysis.MIX_PARAM_BOUNDS[name]
            assert low <= value <= high


def test_propose_candidates_vary_and_respect_seed():
    varied = IS.propose_mix_candidates(BASELINE, budget=6, exploration_fraction=0.2, seed=7)
    assert len({tuple(sorted(c.items())) for c in varied}) > 1
    one = IS.propose_mix_candidates(BASELINE, budget=6, exploration_fraction=0.5, seed=1)
    two = IS.propose_mix_candidates(BASELINE, budget=6, exploration_fraction=0.5, seed=2)
    assert one != two


# --------------------------------------------------------------------------- session
def test_session_accepts_strict_improvement():
    out = IS.run_mix_session(BASELINE, measure=_measure_linear, budget=1,
                             candidates=[{'target_lufs': -14.0}])
    assert out['improved'] is True
    assert out['accepted_parameters'] == {'target_lufs': -14.0}
    assert out['receipt']['stage'] == 'mix'
    assert len(out['receipt']['digest']) == 64


def test_session_keeps_baseline_when_no_improvement():
    out = IS.run_mix_session(BASELINE, measure=_measure_linear, budget=1,
                             candidates=[{'target_lufs': -20.0}])
    assert out['improved'] is False
    assert out['accepted_parameters'] is None


def test_session_measures_baseline_and_each_candidate():
    calls = []

    def measure(full):
        calls.append(dict(full))
        return _measure_linear(full)

    IS.run_mix_session(BASELINE, measure=measure, budget=2,
                       candidates=[{'target_lufs': -14.0}, {'true_peak_db': -2.0}])
    assert len(calls) == 3  # one baseline + two candidates


def test_session_rejects_incomplete_measurement():
    def measure(full):
        return {'integrated_lufs_error': 0.0}  # missing the other declared criteria

    with pytest.raises(ValueError):
        IS.run_mix_session(BASELINE, measure=measure, budget=1, candidates=[{'target_lufs': -15.0}])


def test_session_requires_every_realizable_baseline_parameter():
    with pytest.raises(ValueError):
        IS.run_mix_session({'target_lufs': -14.0}, measure=_measure_linear, budget=1,
                           candidates=[{'target_lufs': -15.0}])


def test_session_rejects_candidates_over_budget():
    with pytest.raises(ValueError):
        IS.run_mix_session(BASELINE, measure=_measure_linear, budget=1,
                           candidates=[{'target_lufs': -14.0}, {'true_peak_db': -2.0}])
