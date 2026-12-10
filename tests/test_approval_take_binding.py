"""Exact approval identity on labelled synthetic takes; no actual listening."""
from pathlib import Path

import pytest

from music_pipeline import coordinator as c
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import isolated as _isolated, snapshot
from test_task3_cleanup import APPROVAL


isolated = _isolated

def declaration(run):
    return {**APPROVAL, 'run': run['_path'],
            'take_index': run['evidence'].get('take_index', 1),
            'audio_sha256': run['evidence']['preview_files']['music.wav']}


def test_old_unbound_approval_cannot_claim_an_exact_take(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    monkeypatch.setattr(c, 'approve_run', isolated[2])
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    before = snapshot(path)
    with pytest.raises(ValueError, match='scoped approval|exact take'):
        c.approve_run(path, APPROVAL)
    assert snapshot(path) == before


def test_stale_take_rejected_and_matching_take_passes(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    monkeypatch.setattr(c, 'approve_run', isolated[2])
    first = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(first['_path'])
    old = declaration(first)
    c.revise_run(path, choices={**CHOICE, 'development': 'octave_return'}, reason='synthetic binding check')
    second = c.resume(path)
    before = snapshot(path)
    with pytest.raises(ValueError, match='stale|exact take'):
        c.approve_run(path, old)
    assert snapshot(path) == before
    assert not list(path.glob('delivery-*'))
    result = c.approve_run(path, declaration(second))
    assert result['state'] == 'CLEANED'
    assert result['evidence']['take_index'] == 2
    assert len(list(path.glob('delivery-*'))) == 1


@pytest.mark.parametrize('field,value', [('run', '/different/run'), ('take_index', True), ('audio_sha256', '0' * 64)])
def test_wrong_binding_rejected_before_publication(tmp_path, monkeypatch, isolated, field, value):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    monkeypatch.setattr(c, 'approve_run', isolated[2])
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    event = {**declaration(run), field: value}
    before = snapshot(path)
    with pytest.raises(ValueError, match='stale|exact take'):
        c.approve_run(path, event)
    assert snapshot(path) == before
