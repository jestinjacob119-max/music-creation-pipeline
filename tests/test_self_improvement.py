"""Tests for the bounded self-improvement engine (music_pipeline/self_improvement.py)."""
import pytest

from music_pipeline import self_improvement as si


@pytest.fixture(autouse=True)
def _owned_root(tmp_path, monkeypatch):
    # Keep record_* stores inside an owned root, mirroring the pipeline's path guard.
    from music_pipeline import coordinator as c
    monkeypatch.setattr(c, '_output_root_override', tmp_path, raising=False)


# --------------------------------------------------------------------------- registry
def test_registry_names_unique_and_defaults_valid():
    for stage, specs in si.PARAMETER_REGISTRY.items():
        assert stage in si.STAGES
        names = [s['name'] for s in specs]
        assert len(names) == len(set(names))
        for spec in specs:
            assert spec['kind'] in {'continuous', 'int', 'enum', 'multi', 'bool'}
            assert isinstance(spec['description'], str) and spec['description']
            si.validate_parameter(stage, spec['name'], spec['default'])


def test_every_stage_has_criteria():
    for stage in si.STAGES:
        if stage == 'meta':
            continue
        assert si.CRITERIA.get(stage), stage


def test_validate_parameter_bounds_and_kinds():
    assert si.validate_parameter('rhythm', 'syncopation', 0.5) == 0.5
    with pytest.raises(ValueError):
        si.validate_parameter('rhythm', 'syncopation', 1.5)
    with pytest.raises(ValueError):
        si.validate_parameter('composition', 'phrase_length_bars', 1)
    with pytest.raises(ValueError):
        si.validate_parameter('composition', 'motif_contour', 'spiral')
    with pytest.raises(ValueError):
        si.validate_parameter('composition', 'development_ops', ['fragment', 'fragment'])
    with pytest.raises(ValueError):
        si.validate_parameter('arrangement', 'doubling', 1)
    with pytest.raises(ValueError):
        si.validate_parameter('composition', 'nope', 1.0)


# --------------------------------------------------------------------------- plan
def _plan(**over):
    plan = si.build_plan(
        'rhythm',
        parameters=['syncopation', 'groove_variance'],
        criteria=['groove_variance', 'onset_regularity'],
        baseline={'syncopation': 0.3, 'groove_variance': 0.2},
        baseline_measures={'groove_variance': 0.20, 'onset_regularity': 0.30},
        candidates=[
            {'parameters': {'syncopation': 0.4, 'groove_variance': 0.35},
             'measures': {'groove_variance': 0.35, 'onset_regularity': 0.25}},
        ],
        budget=4,
    )
    plan.update(over)
    return plan


def test_validate_session_normalises():
    norm = si.validate_session(_plan())
    assert norm['objective'] == 'groove_variance'
    assert norm['constraints'] == ['onset_regularity']
    assert norm['baseline']['syncopation'] == 0.3


def test_validate_session_rejects_bad_inputs():
    with pytest.raises(ValueError):
        si.validate_session(_plan(stage='nope'))
    with pytest.raises(ValueError):
        si.validate_session(_plan(budget=0))
    with pytest.raises(ValueError):
        si.validate_session(_plan(criteria=['not_a_criterion']))
    with pytest.raises(ValueError):
        si.validate_session(_plan(objective='onset_regularity', constraints=['unknown']))
    with pytest.raises(ValueError):
        # baseline_measures must cover every declared criterion
        si.validate_session(_plan(baseline_measures={'groove_variance': 0.2}))
    with pytest.raises(ValueError):
        # candidates exceed budget
        si.validate_session(_plan(candidates=[{'parameters': {}, 'measures': {}}] * 5))
    with pytest.raises(ValueError):
        si.validate_session(_plan(mapping={'syncopation': 'rhythm_id', 'ghost': 'x'}))
    with pytest.raises(ValueError):
        # candidate must measure every criterion
        si.validate_session(_plan(candidates=[{'parameters': {'syncopation': 0.4},
                                                'measures': {'groove_variance': 0.35}}]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(exploration_fraction=0.9))


# --------------------------------------------------------------------------- decide
def test_decide_accepts_strict_improvement():
    plan = _plan(candidates=[
        {'parameters': {'groove_variance': 0.35}, 'measures': {'groove_variance': 0.35, 'onset_regularity': 0.28}},
        {'parameters': {'groove_variance': 0.30}, 'measures': {'groove_variance': 0.30, 'onset_regularity': 0.29}},
    ])
    out = si.decide(plan)
    assert out['improved'] is True
    assert out['accepted_parameters'] == {'groove_variance': 0.35}
    assert out['receipt']['model_retraining'] is False
    assert out['receipt']['trend_following'] is False
    assert len(out['receipt']['digest']) == 64


def test_decide_rejects_equal_candidate_keeps_baseline():
    plan = _plan(candidates=[
        {'parameters': {'groove_variance': 0.20}, 'measures': {'groove_variance': 0.20, 'onset_regularity': 0.30}},
    ])
    out = si.decide(plan)
    assert out['improved'] is False
    assert out['accepted_parameters'] is None


def test_decide_rejects_constraint_regression_even_if_objective_better():
    plan = _plan(candidates=[
        # groove_variance up (objective better) but onset_regularity worse -> regression -> rejected
        {'parameters': {'groove_variance': 0.9}, 'measures': {'groove_variance': 0.90, 'onset_regularity': 0.80}},
    ])
    out = si.decide(plan)
    assert out['improved'] is False
    assert out['ranking'][0]['regressions'] == ['onset_regularity']


def test_decide_prefers_best_admissible():
    plan = _plan(candidates=[
        {'parameters': {'groove_variance': 0.30}, 'measures': {'groove_variance': 0.30, 'onset_regularity': 0.20}},
        {'parameters': {'groove_variance': 0.55}, 'measures': {'groove_variance': 0.55, 'onset_regularity': 0.19}},
    ])
    out = si.decide(plan)
    assert out['accepted_parameters'] == {'groove_variance': 0.55}


def test_decide_with_no_candidates_keeps_baseline():
    out = si.decide(_plan(candidates=[]))
    assert out['improved'] is False


# --------------------------------------------------------------------------- mapping
def test_apply_mapping_noop_without_mapping():
    choice = {'rhythm_id': 'spacious_quarters', 'development': ['fragment']}
    receipt = si.decide(_plan())['receipt']
    out = si.apply_mapping(choice, receipt, allowed_keys={'development'})
    assert out == choice
    assert out is not choice
    out['development'].append('augment')
    assert choice['development'] == ['fragment']


def test_apply_mapping_applies_allowed_keys_only_and_copies():
    choice = {'rhythm_id': 'a', 'development': ['fragment']}
    plan = si.build_plan(
        'composition',
        parameters=['development_ops', 'phrase_length_bars'],
        criteria=['tonal_coherence', 'novelty_distance'],
        baseline={'development_ops': ['fragment'], 'phrase_length_bars': 4},
        baseline_measures={'tonal_coherence': 0.5, 'novelty_distance': 0.5},
        candidates=[
            {'parameters': {'development_ops': ['augment'], 'phrase_length_bars': 6},
             'measures': {'tonal_coherence': 0.8, 'novelty_distance': 0.6}},
        ],
        budget=2,
        mapping={'development_ops': 'development', 'phrase_length_bars': 'rhythm_id'},
    )
    receipt = si.decide(plan)['receipt']
    updated = si.apply_mapping(choice, receipt, allowed_keys={'development'})
    assert updated == {'rhythm_id': 'a', 'development': ['augment']}
    assert choice['development'] == ['fragment']  # input untouched
    updated['development'].append('inversion')
    assert receipt['accepted_parameters']['development_ops'] == ['augment']


def test_apply_mapping_ignores_rejected_receipt():
    choice = {'development': ['fragment']}
    receipt = si.decide(_plan(candidates=[], mapping={'groove_variance': 'development'}))['receipt']
    assert receipt['accepted'] is False
    out = si.apply_mapping(choice, receipt, allowed_keys={'development'})
    assert out == choice
    assert out is not choice
    out['development'].append('augment')
    assert choice['development'] == ['fragment']


# --------------------------------------------------------------------------- references
def test_record_and_load_reference(tmp_path):
    event = si.record_reference(tmp_path / 'refs', {
        'source': 'creative-commons', 'title': 'Folk field recordings',
        'license': 'CC-BY-4.0', 'genre_or_tradition': 'folk',
        'sha256': 'a' * 64, 'note': 'acoustic guitar, brushed drums'})
    assert event['kind'] == 'reference_study'
    assert event['trend_following'] is False
    rows = si.load_references(tmp_path / 'refs')
    assert len(rows) == 1 and rows[0]['title'] == 'Folk field recordings'


def test_record_reference_rejects_unattributed(tmp_path):
    with pytest.raises(ValueError):
        si.record_reference(tmp_path / 'refs', {'source': 'random', 'title': 'x',
                                                'license': 'y', 'genre_or_tradition': 'z', 'sha256': 'a' * 64})
    with pytest.raises(ValueError):
        si.record_reference(tmp_path / 'refs', {'source': 'human', 'title': 'x',
                                                'license': 'y', 'genre_or_tradition': 'z', 'sha256': 'short'})


# --------------------------------------------------------------------------- trends
def _trend(**over):
    base = {'source': 'market-report', 'genre_or_tradition': 'pop', 'axis': 'spectral_tilt',
            'direction': 'up', 'magnitude': 0.8, 'weight': 1.0, 'observed_date': '2026-12-01'}
    base.update(over)
    return base


def test_record_trend_valid_and_rejects_bad(tmp_path):
    event = si.record_trend(tmp_path / 'trends', _trend())
    assert event['kind'] == 'trend_signal' and event['auto_applied'] is False
    with pytest.raises(ValueError):
        si.record_trend(tmp_path / 'trends', _trend(source='scraped'))
    with pytest.raises(ValueError):
        si.record_trend(tmp_path / 'trends', _trend(axis='not_a_param'))
    with pytest.raises(ValueError):
        si.record_trend(tmp_path / 'trends', _trend(direction='sideways'))
    with pytest.raises(ValueError):
        si.record_trend(tmp_path / 'trends', _trend(magnitude=2.0))
    assert len(si.load_trends(tmp_path / 'trends')) == 1


def test_trend_prior_recency_decay_and_genre_filter():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    fresh = _trend(observed_date='2026-12-10', magnitude=1.0)     # ~1 day -> ~full weight
    stale = _trend(observed_date='2024-12-10', magnitude=1.0)     # ~2 years -> ~0
    other = _trend(observed_date='2026-12-10', magnitude=1.0, genre_or_tradition='jazz')
    prior = si.trend_prior([fresh, stale], 'mix', now=now, genre='pop')['prior']
    assert prior['spectral_tilt'] > 0.9
    prior_stale = si.trend_prior([stale], 'mix', now=now, genre='pop')['prior']
    assert prior_stale.get('spectral_tilt', 0.0) < 0.1
    prior_filtered = si.trend_prior([other], 'mix', now=now, genre='pop')['prior']
    assert 'spectral_tilt' not in prior_filtered


def test_trend_bias_values_bounded_and_enum_untouched():
    out = si.trend_bias_values('mix', {'spectral_tilt': 0.0}, {'spectral_tilt': 1.0}, si.MAX_TREND_INFLUENCE)
    assert out['spectral_tilt'] <= si.MAX_TREND_INFLUENCE * 2.0 + 1e-9  # <= influence * full span
    assert out['spectral_tilt'] > 0.0
    # enum parameters are not nudged
    out2 = si.trend_bias_values('arrangement', {'section_texture': 'balanced'}, {'section_texture': 1.0}, si.MAX_TREND_INFLUENCE)
    assert out2['section_texture'] == 'balanced'
    with pytest.raises(ValueError):
        si.trend_bias_values('mix', {'spectral_tilt': 0.0}, {'spectral_tilt': 1.0}, 0.9)


def _trend_plan(**over):
    plan = si.build_plan(
        'mix',
        parameters=['spectral_tilt'],
        criteria=['spectral_tilt_error', 'integrated_lufs_error'],
        baseline={'spectral_tilt': 0.0},
        baseline_measures={'spectral_tilt_error': 0.20, 'integrated_lufs_error': 0.10},
        candidates=[
            {'parameters': {'spectral_tilt': 0.30},
             'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
        ],
        budget=4, exploration_fraction=0.2,
        trend_prior={'spectral_tilt': 1.0}, trend_influence=0.2, trend_ids=['t1'],
    )
    plan.update(over)
    return plan


def test_trend_following_requires_exploration_floor():
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(exploration_fraction=0.0))
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(trend_influence=0.9))
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(trend_prior={'ghost': 1.0}))


def test_decide_applies_bounded_trend_bias():
    out = si.decide(_trend_plan())
    assert out['improved'] is True
    assert out['accepted_parameters'] == {'spectral_tilt': 0.30}
    assert out['biased_parameters']['spectral_tilt'] > out['accepted_parameters']['spectral_tilt']
    assert out['biased_parameters']['spectral_tilt'] <= 1.0  # clamped to param bounds
    assert out['receipt']['trend_following'] is True
    assert out['receipt']['trend_ids'] == ['t1']
    assert out['receipt']['model_retraining'] is False


def test_trend_breaks_ties_but_never_lets_a_worse_candidate_pass():
    # Two admissible candidates tie on the objective; the more trend-aligned wins.
    plan = _trend_plan(candidates=[
        {'parameters': {'spectral_tilt': 0.10}, 'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
        {'parameters': {'spectral_tilt': 0.40}, 'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
    ])
    out = si.decide(plan)
    assert out['accepted_parameters'] == {'spectral_tilt': 0.40}  # closer to the 'up' trend
    # A candidate that does NOT improve the objective is still rejected despite a trend.
    no_improve = _trend_plan(candidates=[
        {'parameters': {'spectral_tilt': 0.30}, 'measures': {'spectral_tilt_error': 0.20, 'integrated_lufs_error': 0.10}},
    ])
    assert si.decide(no_improve)['improved'] is False


def test_apply_mapping_prefers_biased_values():
    receipt = si.decide(_trend_plan(mapping={'spectral_tilt': 'spectral_tilt'}))['receipt']
    out = si.apply_mapping({'spectral_tilt': 0.1}, receipt, allowed_keys={'spectral_tilt'})
    assert out['spectral_tilt'] == receipt['biased_parameters']['spectral_tilt']
    assert out['spectral_tilt'] > receipt['accepted_parameters']['spectral_tilt']


# --------------------------------------------------------------------------- hardening & edge cases
@pytest.mark.parametrize('bad', [float('nan'), float('inf'), float('-inf'), 10**400, True, False])
def test_nonfinite_and_bool_rejected_in_numbers_influence_and_measures(bad):
    with pytest.raises(ValueError):
        si.validate_parameter('mix', 'spectral_tilt', bad)
    with pytest.raises(ValueError):
        si.trend_bias_values('mix', {'spectral_tilt': 0.0}, {'spectral_tilt': 1.0}, bad)
    with pytest.raises(ValueError):
        si.trend_bias_values('mix', {'spectral_tilt': 0.0}, {'spectral_tilt': bad}, 0.1)
    with pytest.raises(ValueError):
        si.validate_session(_plan(baseline_measures={'groove_variance': bad, 'onset_regularity': 0.30}))
    with pytest.raises(ValueError):
        si.validate_session(_plan(candidates=[
            {'parameters': {'syncopation': 0.4}, 'measures': {'groove_variance': bad, 'onset_regularity': 0.25}},
        ]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(exploration_fraction=bad))
    with pytest.raises(ValueError):
        si.validate_session(_plan(tolerance=bad))
    with pytest.raises(ValueError):
        si.validate_session(_plan(epsilon=bad))
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(trend_influence=bad))
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(trend_prior={'spectral_tilt': bad}))
    with pytest.raises(ValueError):
        si.trend_prior([_trend(magnitude=bad)], 'mix')
    with pytest.raises(ValueError):
        si.trend_prior([_trend(weight=bad)], 'mix')
    with pytest.raises(ValueError):
        si.trend_prior([_trend()], 'mix', half_life_days=bad)


def test_validate_session_bad_container_and_element_types_raise_value_error():
    with pytest.raises(ValueError):
        si.validate_session(_plan(epsilon=-0.01))
    with pytest.raises(ValueError):
        si.validate_session(_plan(parameters=[['unhashable']]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(parameters='syncopation'))
    with pytest.raises(ValueError):
        si.validate_session(_plan(baseline=[]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(baseline={'syncopation': 0.3}))  # missing key
    with pytest.raises(ValueError):
        si.validate_session(_plan(baseline={'syncopation': 0.3, 'groove_variance': 0.2, 'density': 0.5}))  # extra key
    with pytest.raises(ValueError):
        si.validate_session(_plan(constraints='onset_regularity'))
    with pytest.raises(ValueError):
        si.validate_session(_plan(constraints=[['unhashable']]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(objective=''))
    with pytest.raises(ValueError):
        si.validate_session(_plan(mapping=[]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(trend_prior=[]))
    with pytest.raises(ValueError):
        si.validate_session(_plan(trend_ids='t1'))
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(trend_ids=['']))

    # Explicit empty constraints=[] and epsilon=0.0 must not be overridden by falsy defaults.
    plan = si.build_plan(
        'rhythm',
        parameters=['syncopation', 'groove_variance'],
        criteria=['groove_variance', 'onset_regularity'],
        objective='groove_variance',
        constraints=[],
        baseline={'syncopation': 0.3, 'groove_variance': 0.2},
        baseline_measures={'groove_variance': 0.20, 'onset_regularity': 0.30},
        candidates=[
            {'parameters': {'groove_variance': 0.9}, 'measures': {'groove_variance': 0.90, 'onset_regularity': 0.99}},
        ],
        budget=2,
        epsilon=0.0,
    )
    norm = si.validate_session(plan)
    assert norm['constraints'] == []
    assert norm['epsilon'] == 0.0
    assert si.decide(plan)['improved'] is True


def test_trend_bias_values_validates_stage_prior_and_int_rounding():
    with pytest.raises(ValueError):
        si.trend_bias_values('nope', {'spectral_tilt': 0.0}, {'spectral_tilt': 1.0}, 0.2)
    # Unknown or cross-stage parameter in prior must fail even when omitted from params.
    with pytest.raises(ValueError):
        si.trend_bias_values('mix', {'spectral_tilt': 0.0}, {'ghost': 1.0}, 0.2)
    with pytest.raises(ValueError):
        si.trend_bias_values('mix', {'spectral_tilt': 0.0}, {'section_texture': 1.0}, 0.2)

    # Int rounding must never move farther than influence * span (phrase_length_bars span = 6).
    out_small = si.trend_bias_values('composition', {'phrase_length_bars': 4}, {'phrase_length_bars': 1.0}, 0.1)
    assert out_small['phrase_length_bars'] == 4  # 0.1 * 6 = 0.6 < 1, must not round up to 5
    out_half = si.trend_bias_values('composition', {'phrase_length_bars': 4}, {'phrase_length_bars': 1.0}, 0.25)
    assert out_half['phrase_length_bars'] == 5  # 0.25 * 6 = 1.5, must not round-to-even to 6
    out_down = si.trend_bias_values('composition', {'phrase_length_bars': 4}, {'phrase_length_bars': -1.0}, 0.25)
    assert out_down['phrase_length_bars'] == 3

    for influence in (0.0, 0.01, 0.1, 0.25, si.MAX_TREND_INFLUENCE):
        for target in (-1.0, -0.5, 0.5, 1.0):
            nudged = si.trend_bias_values('arrangement', {'part_count': 10}, {'part_count': target}, influence)
            assert abs(nudged['part_count'] - 10) <= influence * 63 + 1e-12


def test_trend_influence_zero_cannot_bypass_floor_or_tiebreak():
    # Non-empty prior with trend_influence=0.0 disables trends completely (no tie-break, no floor bypass).
    plan = si.build_plan(
        'mix',
        parameters=['spectral_tilt'],
        criteria=['spectral_tilt_error', 'integrated_lufs_error'],
        baseline={'spectral_tilt': 0.0},
        baseline_measures={'spectral_tilt_error': 0.20, 'integrated_lufs_error': 0.10},
        candidates=[
            {'parameters': {'spectral_tilt': 0.10}, 'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
            {'parameters': {'spectral_tilt': 0.40}, 'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
        ],
        budget=4,
        exploration_fraction=0.0,
        trend_prior={'spectral_tilt': 1.0},
        trend_influence=0.0,
        trend_ids=[],
    )
    out = si.decide(plan)
    assert out['accepted_parameters'] == {'spectral_tilt': 0.10}  # index 0 wins; no unsanctioned tie-break
    assert all(row['trend_alignment'] == 0.0 for row in out['ranking'])
    assert out['biased_parameters'] is None
    assert out['receipt']['trend_following'] is False
    assert out['receipt']['trend_prior'] == {}
    assert out['receipt']['trend_ids'] == []
    assert out['receipt']['trend_influence'] == 0.0

    # Active trends still require non-empty trend_ids.
    with pytest.raises(ValueError):
        si.validate_session(_trend_plan(trend_ids=[]))


def test_trend_alignment_uses_baseline_for_omitted_params():
    baseline = {'spectral_tilt': 0.9, 'reverb_amount': 0.5}
    score_high = si._trend_alignment('mix', {'reverb_amount': 0.6}, {'spectral_tilt': 1.0}, baseline=baseline)
    score_low = si._trend_alignment('mix', {'reverb_amount': 0.6}, {'spectral_tilt': 1.0}, baseline={'spectral_tilt': -0.9, 'reverb_amount': 0.5})
    assert score_high == pytest.approx(0.9)
    assert score_low == pytest.approx(-0.9)

    plan = si.build_plan(
        'mix',
        parameters=['spectral_tilt', 'reverb_amount'],
        criteria=['spectral_tilt_error', 'integrated_lufs_error'],
        baseline={'spectral_tilt': 0.8, 'reverb_amount': 0.3},
        baseline_measures={'spectral_tilt_error': 0.20, 'integrated_lufs_error': 0.10},
        candidates=[
            # Explicitly sets spectral_tilt lower (0.1)
            {'parameters': {'spectral_tilt': 0.1, 'reverb_amount': 0.4},
             'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
            # Omits spectral_tilt -> effective value is baseline 0.8 -> higher alignment
            {'parameters': {'reverb_amount': 0.4},
             'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},
        ],
        budget=4, exploration_fraction=0.2,
        trend_prior={'spectral_tilt': 1.0}, trend_influence=0.2, trend_ids=['t1'],
    )
    out = si.decide(plan)
    assert out['accepted_parameters'] == {'reverb_amount': 0.4}


def test_trend_prior_validation_and_surviving_ids_only():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        si.trend_prior([_trend()], 'nope', now=now)
    with pytest.raises(ValueError):
        si.trend_prior([_trend()], 'mix', now=now, half_life_days=0.0)
    with pytest.raises(ValueError):
        si.trend_prior([_trend(direction='sideways')], 'mix', now=now)
    with pytest.raises(ValueError):
        si.trend_prior([_trend(magnitude=1.5)], 'mix', now=now)
    with pytest.raises(ValueError):
        si.trend_prior([_trend(weight=-0.1)], 'mix', now=now)

    # Cancelling trends drop out of prior AND trend_ids.
    up = _trend(id='t-up', direction='up', magnitude=0.8, observed_date='2026-12-10')
    down = _trend(id='t-down', direction='down', magnitude=0.8, observed_date='2026-12-10')
    cancelled = si.trend_prior([up, down], 'mix', now=now)
    assert cancelled['prior'] == {}
    assert cancelled['trend_ids'] == []

    # Decayed-below-EPS trends drop out of prior AND trend_ids.
    ancient = _trend(id='t-old', direction='up', magnitude=1.0, observed_date='2000-01-01')
    decayed = si.trend_prior([ancient], 'mix', now=now)
    assert decayed['prior'] == {}
    assert decayed['trend_ids'] == []


def test_record_reference_rejects_non_hex_sha256(tmp_path):
    for bad_hex in ('g' * 64, 'A' * 64, '!' * 64, 'a' * 63):
        with pytest.raises(ValueError):
            si.record_reference(tmp_path / 'refs', {
                'source': 'human', 'title': 'x', 'license': 'y',
                'genre_or_tradition': 'z', 'sha256': bad_hex,
            })


def test_load_trends_and_references_security_boundaries(tmp_path, monkeypatch):
    import json
    import os
    from pathlib import Path

    # Outside owned root rejected
    outside = tmp_path.parent / (tmp_path.name + '-outside')
    with pytest.raises(ValueError):
        si.load_trends(outside)
    with pytest.raises(ValueError):
        si.load_references(outside)

    # Trends
    t_store = tmp_path / 'trends'
    t_event = si.record_trend(t_store, _trend())
    assert t_event['model_retraining'] is False
    assert t_event['trusted_instructions'] is False
    assert len(si.load_trends(t_store)) == 1

    t_path = Path(t_event['record_path'])
    original_t = t_path.read_text()

    # Tampered semantic / provenance fields rejected
    for patch_fields in (
        {'auto_applied': True},
        {'model_retraining': True},
        {'trusted_instructions': True},
        {'kind': 'command'},
        {'record_path': str(t_store / 'other.json')},
        {'id': '0' * 32},
        {'extra': 'injected'},
    ):
        tampered = {**t_event, **patch_fields}
        t_path.write_text(json.dumps(tampered))
        with pytest.raises(ValueError):
            si.load_trends(t_store)

    # Duplicate JSON key & oversize rejected
    t_path.write_text(original_t.replace('"source":', '"source": "human", "source":'))
    with pytest.raises(ValueError):
        si.load_trends(t_store)
    t_path.write_bytes(b' ' * (si.MAX_RECORD_BYTES + 1))
    with pytest.raises(ValueError):
        si.load_trends(t_store)
    t_path.write_text(original_t)

    # Hardlink & symlink rejected
    alias_hl = t_store / 'trend-hardlink.json'
    os.link(t_path, alias_hl)
    with pytest.raises(ValueError):
        si.load_trends(t_store)
    alias_hl.unlink()

    target = t_store / 'target.json'
    t_path.rename(target)
    t_path.symlink_to(target)
    with pytest.raises((ValueError, OSError)):
        si.load_trends(t_store)
    t_path.unlink()
    target.rename(t_path)

    dir_link = tmp_path / 'trends-link'
    dir_link.symlink_to(t_store, target_is_directory=True)
    with pytest.raises((ValueError, OSError)):
        si.load_trends(dir_link)

    # MAX_EVENTS cap enforced
    monkeypatch.setattr(si, 'MAX_EVENTS', 1)
    with pytest.raises(ValueError):
        si.record_trend(t_store, _trend())
    t_extra = t_store / ('trend-' + ('b' * 32) + '.json')
    t_extra.write_text(original_t)
    with pytest.raises(ValueError):
        si.load_trends(t_store)
    t_extra.unlink()

    # References
    r_store = tmp_path / 'refs'
    r_event = si.record_reference(r_store, {
        'source': 'creative-commons', 'title': 'Study', 'license': 'CC-BY-4.0',
        'genre_or_tradition': 'folk', 'sha256': 'a' * 64,
    })
    assert r_event['model_retraining'] is False
    assert r_event['trusted_instructions'] is False
    r_path = Path(r_event['record_path'])
    original_r = r_path.read_text()

    for patch_fields in (
        {'trend_following': True},
        {'model_retraining': True},
        {'trusted_instructions': True},
        {'kind': 'trend_signal'},
        {'record_path': str(r_store / 'other.json')},
        {'sha256': 'g' * 64},
    ):
        r_path.write_text(json.dumps({**r_event, **patch_fields}))
        with pytest.raises(ValueError):
            si.load_references(r_store)
    r_path.write_text(original_r)

    r_link = tmp_path / 'refs-link'
    r_link.symlink_to(r_store, target_is_directory=True)
    with pytest.raises((ValueError, OSError)):
        si.load_references(r_link)


def test_receipt_digest_changes_with_provenance_and_apply_mapping_validates():
    plan = _trend_plan(mapping={'spectral_tilt': 'spectral_tilt'})
    out = si.decide(plan)
    receipt = out['receipt']

    # Digest changes whenever any provenance/policy/payload field changes.
    for field, alt in (
        ('provenance', 'tampered provenance'),
        ('budget', 99),
        ('exploration_fraction', 0.0),
        ('trend_ids', ['t1', 't2']),
        ('model_retraining', True),
        ('accepted_parameters', {'spectral_tilt': 0.99}),
    ):
        altered = dict(receipt, **{field: alt})
        assert si._receipt_digest(altered) != receipt['digest']
        with pytest.raises(ValueError):
            si.apply_mapping({'spectral_tilt': 0.1}, altered, allowed_keys={'spectral_tilt'})

    # Non-dict / non-collection / str/bytes allowed_keys / truthy accepted rejected.
    with pytest.raises(ValueError):
        si.apply_mapping(['not-a-dict'], receipt, allowed_keys={'spectral_tilt'})
    with pytest.raises(ValueError):
        si.apply_mapping({'spectral_tilt': 0.1}, ['not-a-receipt'], allowed_keys={'spectral_tilt'})
    with pytest.raises(ValueError):
        si.apply_mapping({'spectral_tilt': 0.1}, receipt, allowed_keys='spectral_tilt')
    with pytest.raises(ValueError):
        si.apply_mapping({'spectral_tilt': 0.1}, receipt, allowed_keys=b'spectral_tilt')
    with pytest.raises(ValueError):
        si.apply_mapping({'spectral_tilt': 0.1}, {**receipt, 'kind': 'other'}, allowed_keys={'spectral_tilt'})
    with pytest.raises(ValueError):
        si.apply_mapping({'spectral_tilt': 0.1}, {**receipt, 'accepted': 1}, allowed_keys={'spectral_tilt'})


def test_decide_deep_copies_outputs_and_sorts_ranking_best_first():
    plan = _trend_plan(candidates=[
        {'parameters': {'spectral_tilt': 0.25}, 'measures': {'spectral_tilt_error': 0.25, 'integrated_lufs_error': 0.90}},  # inadmissible
        {'parameters': {'spectral_tilt': 0.10}, 'measures': {'spectral_tilt_error': 0.15, 'integrated_lufs_error': 0.09}},  # worse admissible
        {'parameters': {'spectral_tilt': 0.20}, 'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},  # tied best, lower align
        {'parameters': {'spectral_tilt': 0.50}, 'measures': {'spectral_tilt_error': 0.10, 'integrated_lufs_error': 0.09}},  # best
    ])
    out = si.decide(plan)
    assert [row['index'] for row in out['ranking']] == [3, 2, 1, 0]

    # Mutating returned dicts must not mutate receipt.
    saved_acc = out['receipt']['accepted_parameters']['spectral_tilt']
    saved_bias = out['receipt']['biased_parameters']['spectral_tilt']
    saved_base = out['receipt']['baseline_measures']['spectral_tilt_error']
    out['accepted_parameters']['spectral_tilt'] = -999.0
    out['biased_parameters']['spectral_tilt'] = -999.0
    out['baseline_measures']['spectral_tilt_error'] = -999.0
    out['ranking'][0]['parameters']['spectral_tilt'] = -999.0
    assert out['receipt']['accepted_parameters']['spectral_tilt'] == saved_acc
    assert out['receipt']['biased_parameters']['spectral_tilt'] == saved_bias
    assert out['receipt']['baseline_measures']['spectral_tilt_error'] == saved_base

