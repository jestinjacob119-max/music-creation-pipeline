"""Parent-authored executable spec; pure validators, no model/audio/network.

Copied verbatim from .superpowers/sdd/task_plan/task_1_contract_acceptance.py
into tests/ to replace any prior draft. All tests must pass against
music_pipeline.specialists.validate_specialist.
"""

import copy
from typing import Any

import pytest

from music_pipeline.specialists import validate_specialist

DECISIONS: dict[str, dict[str, Any]] = {
    'harmony': {'chords': ['C', 'Am', 'F', 'G'], 'change_every_bars': 2,
                'voicing': 'close', 'reason': 'Leave room for the motif.', 'source_ids': []},
    'arrangement': {'section_texture': ['thin', 'balanced', 'full', 'thin'],
                    'lead_handoff': 'none', 'reason': 'Build and release support.', 'source_ids': []},
    'performance': {'section_velocity': [-4, 0, 8, -8], 'timing': 'phrase_breathe',
                    'gate': 'connected', 'reason': 'Shape written phrases.', 'source_ids': []},
    'review': {'focus': ['phrase_coherence', 'ending'], 'recommendation': 'audition',
               'reason': 'Actual listening remains necessary.', 'source_ids': []},
}


@pytest.mark.parametrize('stage', list(DECISIONS))
def test_exact_valid_contract_and_defensive_copy(stage):
    value = copy.deepcopy(DECISIONS[stage])
    frozen = copy.deepcopy(value)
    result = validate_specialist(stage, value, genre='orchestral', allowed_source_ids=[])
    assert result == frozen
    assert result is not value
    result['source_ids'].append('changed-only-in-return')
    assert value == frozen
    nested = {'harmony': 'chords', 'arrangement': 'section_texture',
              'performance': 'section_velocity', 'review': 'focus'}[stage]
    result[nested].append('changed-only-in-return')
    assert value == frozen


@pytest.mark.parametrize('stage', list(DECISIONS))
@pytest.mark.parametrize('field', ['reason', 'source_ids'])
def test_common_fields_required(stage, field):
    value = copy.deepcopy(DECISIONS[stage])
    del value[field]
    with pytest.raises(ValueError):
        validate_specialist(stage, value, genre='orchestral')


@pytest.mark.parametrize('stage', list(DECISIONS))
def test_extra_fields_never_silently_stripped(stage):
    value = {**copy.deepcopy(DECISIONS[stage]), 'output_path': '/outside/no-authorization'}
    with pytest.raises(ValueError):
        validate_specialist(stage, value, genre='orchestral')


@pytest.mark.parametrize('stage', list(DECISIONS))
@pytest.mark.parametrize('reason', ['', ' ', 'x' * 241, 'two\nlines', 'bad\x7f'])
def test_bounded_one_line_reason(stage, reason):
    with pytest.raises(ValueError):
        validate_specialist(stage, {**DECISIONS[stage], 'reason': reason}, genre='orchestral')


@pytest.mark.parametrize('stage', list(DECISIONS))
@pytest.mark.parametrize('sources', ['not-an-array', [4], [[]], ['same', 'same'],
                                    ['x'] * 9, ['x' * 101], ['bad\nidentifier'], [' ']])
def test_source_ids_have_exact_bounded_types(stage, sources):
    with pytest.raises(ValueError):
        validate_specialist(stage, {**DECISIONS[stage], 'source_ids': sources}, genre='orchestral')


@pytest.mark.parametrize('stage', list(DECISIONS))
def test_unknown_supplied_source_refused(stage):
    with pytest.raises(ValueError):
        validate_specialist(stage, {**DECISIONS[stage], 'source_ids': ['invented']},
                            genre='orchestral', allowed_source_ids=[])
    source = 'actual-supplied-card'
    result = validate_specialist(stage, {**DECISIONS[stage], 'source_ids': [source]},
                                 genre='orchestral', allowed_source_ids=[source])
    assert result['source_ids'] == [source]


@pytest.mark.parametrize('genre', ['', None, False, 'rock', 'unknown'])
def test_only_current_qualified_compiler_styles(genre):
    with pytest.raises(ValueError):
        validate_specialist('performance', DECISIONS['performance'], genre=genre)


@pytest.mark.parametrize('genre', ['folk', 'orchestral', 'jazz', 'electronic'])
def test_current_styles_accepted(genre):
    assert validate_specialist('performance', DECISIONS['performance'], genre=genre) == DECISIONS['performance']


@pytest.mark.parametrize('bad', [True, 1.0, 3, float('nan'), None])
def test_exact_harmonic_rhythm_integer(bad):
    with pytest.raises(ValueError):
        validate_specialist('harmony', {**DECISIONS['harmony'], 'change_every_bars': bad}, genre='orchestral')


@pytest.mark.parametrize('chords', [[], ['C'] * 3, ['C'] * 9, ['not-a-chord'] * 4,
                               [['C']] * 4, 'C Am F G'])
def test_exact_supported_chord_sequence(chords):
    with pytest.raises(ValueError):
        validate_specialist('harmony', {**DECISIONS['harmony'], 'chords': chords}, genre='orchestral')


@pytest.mark.parametrize('textures', ['balanced', ['thin'] * 3, ['thin'] * 5,
                                     ['thin', 'balanced', 'fake', 'full'], [[], 'thin', 'full', 'full']])
def test_exact_four_section_textures(textures):
    with pytest.raises(ValueError):
        validate_specialist('arrangement', {**DECISIONS['arrangement'], 'section_texture': textures}, genre='orchestral')


@pytest.mark.parametrize('handoff', ['flute_contrast', 'viola_return'])
def test_handoff_is_orchestral_only(handoff):
    value = {**DECISIONS['arrangement'], 'lead_handoff': handoff}
    assert validate_specialist('arrangement', value, genre='orchestral') == value
    for genre in ('folk', 'jazz', 'electronic'):
        with pytest.raises(ValueError):
            validate_specialist('arrangement', value, genre=genre)


@pytest.mark.parametrize('velocities', [[True, 0, 0, 0], [0.0, 0, 0, 0], [13, 0, 0, 0],
                                       [-13, 0, 0, 0], [0, 0, 0], [0] * 5,
                                       [float('nan'), 0, 0, 0]])
def test_exact_velocity_offsets(velocities):
    with pytest.raises(ValueError):
        validate_specialist('performance', {**DECISIONS['performance'], 'section_velocity': velocities}, genre='orchestral')


@pytest.mark.parametrize('focus', [2, [], ['ending', 'ending'], ['invented'],
                                 ['ending'] * 5, [True], [[]]])
def test_unique_bounded_focus_identifiers(focus):
    with pytest.raises(ValueError):
        validate_specialist('review', {**DECISIONS['review'], 'focus': focus}, genre='orchestral')


@pytest.mark.parametrize('stage,field,bad', [
    ('harmony', 'voicing', []), ('harmony', 'voicing', 'spread_unknown'),
    ('arrangement', 'lead_handoff', []), ('arrangement', 'lead_handoff', 'up'),
    ('performance', 'timing', 'rubato'), ('performance', 'timing', []),
    ('performance', 'gate', 'stuck'), ('performance', 'gate', []),
    ('review', 'recommendation', 'retire'), ('review', 'recommendation', []),
])
def test_wrong_enum_has_validation_error_not_type_error(stage, field, bad):
    with pytest.raises(ValueError):
        validate_specialist(stage, {**DECISIONS[stage], field: bad}, genre='orchestral')


@pytest.mark.parametrize('value', [None, [], True, float('nan')])
def test_non_object_refused(value):
    with pytest.raises(ValueError):
        validate_specialist('harmony', value, genre='orchestral')


def test_unknown_stage_refused():
    with pytest.raises(ValueError):
        validate_specialist('made_up_stage', DECISIONS['harmony'], genre='orchestral')
