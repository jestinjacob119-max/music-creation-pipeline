"""Measured sampler palette, deterministic orchestration, no listening approval."""
import copy
import inspect
import json
import os
from pathlib import Path

import pytest

from test_instrumental import BRIEF, CHOICE


@pytest.fixture(autouse=True)
def offline_catalogue_fallback(monkeypatch):
    if os.environ.get('MUSIC_REAL_AUDIO') == '1':
        return
    from music_pipeline import orchestration, sounds
    original_load = sounds.load_catalogue

    def load_or_fixture(*args, **kwargs):
        try:
            return original_load(*args, **kwargs)
        except OSError:
            data = json.loads(sounds.CATALOGUE.read_bytes())
            return sounds.validate_catalogue(
                data,
                config_sha256=data['config']['sha256'],
                soundfont_sha256=data['soundfont']['sha256'],
            )

    monkeypatch.setattr(sounds, 'load_catalogue', load_or_fixture)
    monkeypatch.setattr(orchestration, 'load_catalogue', load_or_fixture)


def test_orchestral_expansion_changes_actual_section_roles_without_clock_drift():
    from music_pipeline.engines.instrumental import compile_score
    assert 'orchestration' in inspect.signature(compile_score).parameters, 'Measured orchestration compiler is missing'
    brief = {**BRIEF, 'genre_or_tradition': 'orchestral'}
    before = copy.deepcopy(brief)
    plain = compile_score(brief, CHOICE)
    richer = compile_score(brief, CHOICE, orchestration=True)
    assert richer['clock'] == plain['clock']
    assert richer['sections'] == plain['sections']
    assert len(plain['tracks']) == 3
    assert len(richer['tracks']) == 8
    members = {s['id']: {t['id'] for t in richer['tracks'] if any(n['phrase'] == s['id'] for n in t['notes'])} for s in richer['sections']}
    assert members['opening'] != members['contrast'] != members['return']
    assert len(members['return']) > len(members['contrast'])
    assert 'horn' not in members['ending'] and 'timpani' not in members['ending']
    assert 'lead' not in members['contrast'] and 'flute' in members['contrast']
    assert brief == before


def test_every_emitted_orchestral_note_uses_a_measured_preset_and_exact_zone_pair():
    from music_pipeline.engines.instrumental import compile_score
    assert 'orchestration' in inspect.signature(compile_score).parameters
    from music_pipeline.sounds import load_catalogue, note_supported
    catalogue = load_catalogue()
    score = compile_score({**BRIEF, 'genre_or_tradition': 'orchestral'}, CHOICE, orchestration=True)
    probed = {(p['patch']['bank'], p['patch']['program']) for p in catalogue['presets'] if p['evidence_status'] == 'representative_raw_render_measured'}
    for track in score['tracks']:
        assert (track['bank'], track['program']) in probed
        assert track['notes'], track['id']
        for note in track['notes']:
            assert track['range'][0] <= note['pitch'] <= track['range'][1]
            assert note_supported(catalogue, track['bank'], track['program'], note['pitch'], track['performance']['notes'][note['id']]['velocity'])
            assert 0 <= note['on'] < note['on'] + note['duration'] <= score['clock']['bars'] * 4


def test_expansion_refuses_an_unqualified_tradition_without_substitution():
    from music_pipeline.engines.instrumental import compile_score
    assert 'orchestration' in inspect.signature(compile_score).parameters
    with pytest.raises(ValueError, match='orchestral'):
        compile_score({**BRIEF, 'genre_or_tradition': 'folk'}, CHOICE, orchestration=True)


@pytest.mark.skipif(os.environ.get('MUSIC_REAL_AUDIO') != '1', reason='Actual measured-ensemble render gate')
def test_expanded_score_renders_real_decodable_eight_stem_audio(tmp_path):
    from music_pipeline.engines.instrumental import render_choices
    assert 'orchestration' in inspect.signature(render_choices).parameters
    report = render_choices({**BRIEF, 'genre_or_tradition': 'orchestral'}, CHOICE, tmp_path / 'engine', orchestration=True)
    assert report['audio']['decoded'] and report['orchestration'] is True
    assert report['audition_approved'] is False
    assert Path(report['runtime']['sounds_catalogue_path']).is_file()

def test_new_orchestral_runs_enable_projection_without_migrating_legacy_runs(tmp_path, monkeypatch):
    from unittest.mock import patch
    from music_pipeline import coordinator as c
    from music_pipeline.contracts import create_run
    from music_pipeline.coordinator import new_run, resume
    from music_pipeline.engines.instrumental import compile_score
    from test_cli import BRIEF as CURRENT_BRIEF
    monkeypatch.setattr(c, 'OUTPUT_ROOT', tmp_path)
    brief = {**CURRENT_BRIEF, 'genre_or_tradition': 'orchestral'}
    with patch('music_pipeline.coordinator.compile_score', wraps=compile_score) as compiled:
        run = new_run(brief, tmp_path / 'new', choices=CHOICE, stop_after='render')
        assert run['evidence'].get('orchestration_version') == 1
        assert any(call.kwargs.get('orchestration') is True for call in compiled.call_args_list)
    legacy_root = tmp_path / 'old'
    legacy_root.mkdir()
    legacy = create_run(legacy_root, brief)
    with patch('music_pipeline.coordinator.compile_score', wraps=compile_score) as compiled:
        run = resume(legacy, choices=CHOICE, stop_after='render')
        assert 'orchestration_version' not in run['evidence']
        assert not any(call.kwargs.get('orchestration') is True for call in compiled.call_args_list)
