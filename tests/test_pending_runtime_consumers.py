"""Pending-take runtime regressions; synthetic fixtures, never listener approval."""
import copy
from pathlib import Path

import pytest

from music_pipeline import coordinator as c, runtime
from music_pipeline.listening import prepare_review, record_review
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import (
    isolated as _isolated, allow_fixture_export, fixture_approval, forbidden, snapshot,
)


isolated = _isolated

@pytest.mark.parametrize('consumer', ['resume', 'listening-pack', 'adjudicate', 'revise', 'approve'])
def test_pending_consumer_rejects_changed_runtime_before_dependent_work(
        tmp_path, monkeypatch, isolated, consumer):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    approval = fixture_approval(path, monkeypatch, isolated)
    selected = c.get_runtime()
    changed = runtime.RuntimeConfig(selected.output_root, selected.runtime_python,
        selected.studio_script, selected.renderer_config, tmp_path / 'changed-operator.json', '0' * 64)
    monkeypatch.setattr(c, 'get_runtime', lambda: changed)
    monkeypatch.setattr(c, 'verify_render', forbidden)
    monkeypatch.setattr(c, '_load_receipt', forbidden)
    monkeypatch.setattr(c, 'render_choices', forbidden)
    monkeypatch.setattr(c, 'export_piece', forbidden)
    before = snapshot(path)
    operations = {
        'resume': lambda: c.resume(path),
        'listening-pack': lambda: prepare_review(path, tmp_path / 'listening'),
        'adjudicate': lambda: record_review(path, {}),
        'revise': lambda: c.revise_run(path, choices=copy.deepcopy(CHOICE), reason='synthetic boundary check'),
        'approve': lambda: c.approve_run(path, approval),
    }
    with pytest.raises(ValueError, match='Trusted runtime identity changed'):
        operations[consumer]()
    assert snapshot(path) == before
    assert not (tmp_path / 'listening').exists()
    assert not list(path.glob('delivery-*'))


@pytest.mark.parametrize('consumer', ['resume', 'listening-pack', 'revise', 'approve'])
def test_pending_consumers_keep_same_runtime_behavior(tmp_path, monkeypatch, isolated, consumer):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    approval = fixture_approval(path, monkeypatch, isolated)
    monkeypatch.setattr(c, 'render_choices', forbidden)
    before = snapshot(path)
    if consumer == 'resume':
        result = c.resume(path)
        assert result['state'] == 'AUDITION_PENDING'
        assert snapshot(path) == before
    elif consumer == 'listening-pack':
        result = prepare_review(path, tmp_path / 'listening')
        assert result['audition_approved'] is False
        assert snapshot(path) == before
    elif consumer == 'revise':
        result = c.revise_run(path, choices=copy.deepcopy(CHOICE), reason='synthetic explicit revision')
        assert result['state'] == 'ARRANGE'
        assert result['evidence']['take_index'] == 2
    else:
        result = c.approve_run(path, approval)
        assert result['state'] == 'CLEANED'
        assert result['evidence']['approved_by'] == 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'
