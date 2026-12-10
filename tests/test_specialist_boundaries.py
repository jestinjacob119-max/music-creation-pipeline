"""Parent additional probes, retained logically; exact-type and text regressions."""
import copy
from typing import Any

import pytest

from music_pipeline.engines.instrumental import CHORDS
from music_pipeline.specialists import validate_specialist

BASE: dict[str, Any] = {'chords': ['C', 'Am', 'F', 'G'], 'change_every_bars': 2,
                      'voicing': 'close', 'reason': 'Retain supported choices.', 'source_ids': []}


@pytest.mark.parametrize('chord', list(CHORDS))
def test_every_actual_compiler_chord_is_supported(chord):
    value = {**copy.deepcopy(BASE), 'chords': [chord] * 4}
    assert validate_specialist('harmony', value, genre='jazz') == value


def test_ordinary_backslash_is_text_not_an_escape_or_command():
    value = {**copy.deepcopy(BASE), 'reason': r'Compare attack\release intent.'}
    assert validate_specialist('harmony', value, genre='orchestral') == value
    value['source_ids'] = [r'card\id']
    assert validate_specialist('harmony', value, genre='folk',
                               allowed_source_ids=[r'card\id']) == value


@pytest.mark.parametrize('stage', [[], {}, None, False])
def test_untrusted_stage_types_are_validation_errors(stage):
    with pytest.raises(ValueError):
        validate_specialist(stage, BASE, genre='orchestral')


@pytest.mark.parametrize('key', [None, 42])
def test_untrusted_extra_key_types_are_validation_errors(key):
    value = {**copy.deepcopy(BASE), key: 'not-allowed'}
    with pytest.raises(ValueError):
        validate_specialist('harmony', value, genre='orchestral')


@pytest.mark.parametrize('allowed', ['not-an-array', [[]], [4], (), {},
                                    ['same', 'same'], [''], ['bad\x7f']])
def test_malformed_allowed_citation_collections_are_refused(allowed):
    with pytest.raises(ValueError):
        validate_specialist('harmony', BASE, genre='orchestral', allowed_source_ids=allowed)


class DerivedInt(int):
    pass


class DerivedList(list):
    pass


@pytest.mark.parametrize('field,value', [('change_every_bars', DerivedInt(2)),
                                        ('chords', DerivedList(['C'] * 4)),
                                        ('source_ids', DerivedList())])
def test_exact_types_not_subclasses(field, value):
    with pytest.raises(ValueError):
        validate_specialist('harmony', {**BASE, field: value}, genre='folk')
