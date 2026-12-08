"""Historical option and spent-attempt falsifiers, strictly fixture transport."""
import json
from pathlib import Path

import pytest

from music_pipeline import coordinator as c, specialist_workflow as wf
from music_pipeline.contracts import create_run
from music_pipeline.engines.local_llm import ModelDecisionError
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import response
from test_plan_stage import PLAN
from test_plan_review_claims import legacy_plan_run
from test_task2_evidence_boundaries import isolated as _isolated, fixture_http, forbidden, snapshot


isolated = _isolated

def test_historical_explicit_seed_and_ceiling_rejected_before_reservation(tmp_path, monkeypatch, isolated):
    root = tmp_path / 'legacy'; root.mkdir()
    path = create_run(root, BRIEF)
    with c._lease(path):pass
    before = snapshot(path)
    monkeypatch.setattr(c, 'request_choice', forbidden)
    with pytest.raises(ValueError, match='Historical|historical|unsupported'):
        c.resume(path, stop_after='render', seed=77, max_repairs=0)
    assert snapshot(path) == before


@pytest.mark.parametrize('mutation', ['clock', 'system'])
def test_historical_plan_adoption_uses_same_expected_wire(tmp_path, monkeypatch, isolated, mutation):
    with fixture_http(isolated, [response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
        run = legacy_plan_run(BRIEF, tmp_path / 'legacy', stop_after='render', endpoint=endpoint)
        path = Path(run['_path'])
        target = path / run['evidence']['plan_job'] / 'model-receipt.json'
        report = json.loads(target.read_bytes())
        messages = report['attempts'][0]['request']['messages']
        if mutation == 'system':messages[0]['content'] = 'Different historical PLAN instructions'
        else:
            wire = json.loads(messages[1]['content']);wire['tool_computed_clock']['bars'] += 4
            messages[1]['content'] = json.dumps(wire)
        (target.parent / 'attempt-1.json').write_text(json.dumps(report['attempts'][0]))
        target.write_text(json.dumps(report))
        for key in ('bounded_plan','plan_receipt_sha256','plan_origin_choice_sha256'):run['evidence'].pop(key)
        save_run(run)
        before = snapshot(path)
        with pytest.raises(ValueError, match='wire|clock|system'):
            c._ensure_bounded_plan(path, load_run(path), assisted=True, endpoint=endpoint, model='music-pipeline-completion-9b')
        assert len(sent) == 2 and snapshot(path) == before


@pytest.mark.parametrize('mutation', ['changed', 'missing', 'intact'])
def test_exhausted_attempt_identity_remains_enforced(tmp_path, monkeypatch, isolated, mutation):
    with fixture_http(isolated, [response(json.dumps(CHOICE)), response('{}')]) as (endpoint, sent):
        with pytest.raises(ModelDecisionError):
            c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint, max_repairs=0)
        path = next((tmp_path / 'runs').glob('request-*/run-*'))
        run = load_run(path); job = run['evidence']['specialist_jobs']['plan']
        assert 'failure_attempt_sha256' in job and len(sent) == 2
        attempt = path / job['owner'] / 'attempt-1.json'
        if mutation == 'changed':attempt.write_bytes(attempt.read_bytes() + b' ')
        elif mutation == 'missing':attempt.rename(attempt.with_name('retained-attempt.bin'))
        before = snapshot(path)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        with pytest.raises(ValueError, match='exhausted' if mutation == 'intact' else 'attempt inventory'):
            wf.ensure(load_run(path), 'plan')
        assert len(sent) == 2 and snapshot(path) == before
