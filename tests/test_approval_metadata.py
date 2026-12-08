"""Approval status contracts on synthetic silence; no actual listener declaration."""
import json
from pathlib import Path

from music_pipeline import coordinator as c
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import (
    isolated as _isolated, allow_fixture_export, fixture_approval, forbidden, snapshot,
)


isolated = _isolated

def test_synthetic_final_metadata_agrees_without_rewriting_preview(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    preview = path / 'preview'
    preview_before = snapshot(preview)
    pending = json.loads((preview / 'production.json').read_bytes())
    assert pending['audition_status'] == 'PENDING'
    assert pending['provenance']['audition_status'] == 'PENDING'
    assert 'audition pending' in (preview / 'Tags.md').read_text().strip().split(', ')
    assert 'No human approval has been recorded' in (preview / 'Description.md').read_text()
    approval = fixture_approval(path, monkeypatch, isolated)
    monkeypatch.setattr(c, 'render_choices', forbidden)
    result = c.approve_run(path, approval)
    final = Path(result['evidence']['final_package'])
    production = json.loads((final / 'production.json').read_bytes())
    assert production['audition_status'] == 'EXPLICIT_HUMAN_APPROVAL_RECORDED'
    assert production['provenance']['audition_status'] == production['audition_status']
    assert production['provenance']['approval'] == approval
    tags = [tag.strip() for tag in (final / 'Tags.md').read_text().strip().split(',')]
    assert 'audition pending' not in tags
    assert 'approval recorded' in tags
    description = (final / 'Description.md').read_text()
    assert 'Listening approval for this exact take and brief is recorded' in description
    assert 'No human approval has been recorded' not in description
    assert 170 <= len(description.split()) <= 190
    assert snapshot(preview) == preview_before
    c.verify_delivered(result)
