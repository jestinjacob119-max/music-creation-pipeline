"""Legacy unmarked motif budgets; new versioned coverage is in test_specialist_integration."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import pytest

from music_pipeline import coordinator
from music_pipeline.engines.local_llm import ModelDecisionError
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE, PROJECT
from test_local_model_reliability import local_http_fixture, response
from test_plan_stage import PLAN


def legacy_new_run(brief,root,**options):
    """Exercise Task1's historical helpers without adding Task2 specialists."""
    from music_pipeline.contracts import create_run
    request=root/'request-legacy'
    request.mkdir(parents=True)
    path=create_run(request,brief)
    run=load_run(path)
    run['evidence']['plan_stage_version']=1
    save_run(run)
    return coordinator.resume(path,**options)


def run_path(root):
    return next(root.glob('request-*/run-*'))


def test_exhausted_motif_does_not_silently_get_another_budget_on_resume():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        bad = response(json.dumps({**CHOICE, 'title': ''}))
        with local_http_fixture([bad]) as (endpoint, sent):
            with pytest.raises(ModelDecisionError):
                legacy_new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            assert len(sent) == 3
            path = run_path(root)
            with pytest.raises(ValueError):
                coordinator.resume(path, stop_after='render', endpoint=endpoint)
            assert len(sent) == 3, 'Resume must not renew an exhausted motif budget'
            assert len(list(path.glob('model-*/model-receipt.json'))) == 1


def test_interruption_before_request_does_not_create_an_implicit_retry():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            # Crash injection only: the coordinator still owns real durable state.
            with patch.object(coordinator, 'request_choice', side_effect=RuntimeError('interrupted before transport')):
                with pytest.raises(RuntimeError, match='interrupted'):
                    legacy_new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            path = run_path(root)
            with pytest.raises(ValueError, match='[Mm]otif budget.*interrupted'):
                coordinator.resume(path, stop_after='render', endpoint=endpoint)
            assert sent == []


def test_completed_motif_receipt_recovers_after_interruption_without_regeneration():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        original = coordinator.request_choice
        def interrupt_after_receipt(*args, **kwargs):
            original(*args, **kwargs)
            raise RuntimeError('interrupted after successful receipt')
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            with patch.object(coordinator, 'request_choice', side_effect=interrupt_after_receipt):
                with pytest.raises(RuntimeError, match='after successful receipt'):
                    legacy_new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            assert len(sent) == 1
            path = run_path(root)
            first = next(path.glob('model-*/model-receipt.json'))
            before = first.read_bytes()
            run = coordinator.resume(path, stop_after='render', endpoint=endpoint)
            assert run['state'] == 'RENDER'
            assert run['evidence']['choice'] == CHOICE
            assert len(sent) == 2, 'Only the subsequent PLAN request is allowed'
            assert first.read_bytes() == before
            assert len(list(path.glob('model-*/model-receipt.json'))) == 1


def test_accepted_motif_receipt_change_is_detected_before_early_resume_return():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            run = legacy_new_run(BRIEF, Path(tmp) / 'runs', stop_after='render', endpoint=endpoint)
            receipt = Path(run['evidence']['choice_origin']['model_receipt'])
            data = json.loads(receipt.read_text())
            data['choice']['title'] = 'tampered but valid title'
            receipt.write_text(json.dumps(data))
            with pytest.raises(ValueError, match='[Mm]otif receipt'):
                coordinator.resume(Path(run['_path']), stop_after='render', endpoint=endpoint)
            assert len(sent) == 2


def test_recovered_motif_rejects_wrong_brief_identity_without_a_new_call():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        original = coordinator.request_choice
        def interrupt_after_receipt(*args, **kwargs):
            original(*args, **kwargs)
            raise RuntimeError('after receipt')
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            with patch.object(coordinator, 'request_choice', side_effect=interrupt_after_receipt):
                with pytest.raises(RuntimeError):
                    legacy_new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            path = run_path(root)
            receipt = next(path.glob('model-*/model-receipt.json'))
            data = json.loads(receipt.read_text())
            data['brief_sha256'] = '0' * 64
            receipt.write_text(json.dumps(data))
            with pytest.raises(ValueError, match='[Mm]otif receipt.*identity'):
                coordinator.resume(path, stop_after='render', endpoint=endpoint)
            assert len(sent) == 1


def test_interrupted_motif_cannot_resume_with_different_model_settings():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            with patch.object(coordinator, 'request_choice', side_effect=RuntimeError('before request')):
                with pytest.raises(RuntimeError):
                    legacy_new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            with pytest.raises(ValueError, match='[Mm]otif.*settings'):
                coordinator.resume(run_path(root), stop_after='render', endpoint=endpoint, model='different-model')
            assert sent == []


def test_legacy_failed_unreserved_jobs_do_not_receive_a_new_budget():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        bad = response(json.dumps({**CHOICE, 'title': ''}))
        with local_http_fixture([bad]) as (endpoint, sent):
            with pytest.raises(ModelDecisionError):
                legacy_new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            path = run_path(root)
            legacy = load_run(path)
            for key in list(legacy['evidence']):
                if key.startswith('motif_'):
                    legacy['evidence'].pop(key)
            save_run(legacy)
            with pytest.raises(ValueError, match='[Ll]egacy.*motif'):
                coordinator.resume(path, stop_after='render', endpoint=endpoint)
            assert len(sent) == 3


def test_symlinked_motif_receipt_fails_closed_without_touching_outside_bytes():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'tests') as tmp:
        root = Path(tmp)
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            run = legacy_new_run(BRIEF, root / 'runs', stop_after='render', endpoint=endpoint)
            receipt = Path(run['evidence']['choice_origin']['model_receipt'])
            outside = root / 'outside.json'
            outside.write_bytes(receipt.read_bytes())
            before = outside.read_bytes()
            receipt.unlink()
            receipt.symlink_to(outside)
            with pytest.raises((OSError, ValueError)):
                coordinator.resume(Path(run['_path']), stop_after='render', endpoint=endpoint)
            assert outside.read_bytes() == before
            assert len(sent) == 2
