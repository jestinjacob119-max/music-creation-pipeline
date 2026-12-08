"""The installed catalogue distinguishes enumeration from actual acoustic evidence."""
import copy
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def api():
    assert importlib.util.find_spec('music_pipeline.sounds') is not None, 'Verified sound catalogue adapter is missing'
    from music_pipeline.sounds import CATALOGUE, load_catalogue, note_supported, validate_catalogue

    def load_or_fixture():
        try:
            return load_catalogue()
        except OSError:
            if os.environ.get('MUSIC_REAL_AUDIO') == '1':
                raise
            data = json.loads(CATALOGUE.read_bytes())
            return validate_catalogue(
                data,
                config_sha256=data['config']['sha256'],
                soundfont_sha256=data['soundfont']['sha256'],
            )

    return load_or_fixture, note_supported, validate_catalogue


def test_live_catalogue_contains_all_presets_but_only_measured_probe_members():
    load, supported, _ = api()
    cat = load()
    assert cat['counts']['enumerated_presets'] == len(cat['presets']) == 309
    measured = [p for p in cat['presets'] if p['evidence_status'] == 'representative_raw_render_measured']
    assert len(measured) == cat['counts']['raw_render_probed_presets'] == 27
    assert cat['counts']['enumerated_not_audio_probed'] == 282
    assert cat['counts']['qualified_articulations'] == 0
    assert all(p['qualified_for_musical_use'] is False for p in cat['presets'])
    violin = next(p for p in measured if p['patch'] == {'bank': 0, 'program': 40})
    assert violin['key_ranges'] == [[0, 108]]
    assert supported(cat, 0, 40, 72, 80)
    assert not supported(cat, 0, 40, 120, 80)


def test_zone_pairs_not_independent_key_and_velocity_unions_control_support():
    load, supported, _ = api()
    cat = load()
    piano = next(p for p in cat['presets'] if p['patch'] == {'bank': 0, 'program': 0})
    piano['sample_zones'] = [{'keys': [12, 59], 'velocities': [3, 63]}, {'keys': [60, 108], 'velocities': [64, 127]}]
    assert supported(cat, 0, 0, 40, 48)
    assert not supported(cat, 0, 0, 40, 100)
    assert not supported(cat, 0, 0, 60, 48)
    assert supported(cat, 0, 0, 60, 100)
    assert not supported(cat, 99, 99, 60, 100)
    assert not supported(cat, 0, 0, True, 100)
    assert not supported(cat, 0, 0, 60, 0)


def test_catalogue_refuses_wrong_asset_identity_instead_of_relabelling_it():
    load, _, validate = api()
    cat = load()
    with pytest.raises(ValueError, match='configuration identity'):
        validate(cat, config_sha256='0' * 64, soundfont_sha256=cat['soundfont']['sha256'])
    with pytest.raises(ValueError, match='SoundFont identity'):
        validate(cat, config_sha256=cat['config']['sha256'], soundfont_sha256='0' * 64)


def test_catalogue_rejects_duplicate_presets_and_false_probe_totals():
    load, _, validate = api()
    cat = load()
    bad = copy.deepcopy(cat)
    bad['presets'][1] = copy.deepcopy(bad['presets'][0])
    with pytest.raises(ValueError, match='duplicate'):
        validate(bad, config_sha256=cat['config']['sha256'], soundfont_sha256=cat['soundfont']['sha256'])
    bad = copy.deepcopy(cat)
    bad['counts']['raw_render_probed_presets'] += 1
    with pytest.raises(ValueError, match='counts'):
        validate(bad, config_sha256=cat['config']['sha256'], soundfont_sha256=cat['soundfont']['sha256'])


def test_catalogue_does_not_claim_untested_articulation_or_extend_coverage():
    load, _, validate = api()
    cat = load()
    bad = copy.deepcopy(cat)
    bad['presets'][0]['qualified_for_musical_use'] = True
    with pytest.raises(ValueError, match='musical qualification'):
        validate(bad, config_sha256=cat['config']['sha256'], soundfont_sha256=cat['soundfont']['sha256'])
    source = ROOT / 'knowledge/sounds/ms-basic.json'
    assert json.loads(source.read_bytes())['counts']['listening_approvals'] == 0
