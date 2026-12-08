"""Revision crash/budget regressions on owned synthetic runs, not artistic edits."""
from pathlib import Path

import pytest

from music_pipeline import coordinator as c
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import isolated as _isolated, snapshot


isolated = _isolated

def pending(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    return c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)


def test_revision_budget_rejection_keeps_pending_take_byte_identical(tmp_path, monkeypatch, isolated):
    run = pending(tmp_path, monkeypatch, isolated)
    path = Path(run['_path'])
    run['evidence']['prior_takes'] = [{} for _ in range(99)]
    save_run(run)
    before = snapshot(path)
    with pytest.raises(ValueError, match='revision budget exhausted'):
        c.revise_run(path, choices=CHOICE, reason='synthetic exhausted-limit probe')
    assert snapshot(path) == before
    assert load_run(path)['state'] == 'AUDITION_PENDING'


def test_revision_first_durable_checkpoint_resumes_exactly_one_change(tmp_path, monkeypatch, isolated):
    run = pending(tmp_path, monkeypatch, isolated)
    path = Path(run['_path'])
    preview_before = snapshot(path / 'preview')
    original = c.transition
    requested = {**CHOICE, 'development': 'octave_return'}

    def interrupt_after_revision(*args, **kwargs):
        result = original(*args, **kwargs)
        if result['state'] == 'REVISION':
            raise KeyboardInterrupt('synthetic after first durable revision write')
        return result

    monkeypatch.setattr(c, 'transition', interrupt_after_revision)
    with pytest.raises(KeyboardInterrupt):
        c.revise_run(path, choices=requested, reason='synthetic interrupted requested change')
    monkeypatch.setattr(c, 'transition', original)
    result = c.resume(path)
    assert result['state'] == 'AUDITION_PENDING'
    assert result['evidence']['choice'] == requested
    assert result['evidence']['take_index'] == 2
    assert len(result['evidence']['prior_takes']) == 1
    assert snapshot(path / 'preview') == preview_before
    assert not result['evidence'].get('specialist_jobs')
    before = snapshot(path)
    c.resume(path)
    assert snapshot(path) == before
