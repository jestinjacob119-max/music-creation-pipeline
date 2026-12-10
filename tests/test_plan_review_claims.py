"""Adjudicate reviewer claims against actual code, without model or audio generation."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile

import pytest

from music_pipeline import coordinator
from music_pipeline.contracts import create_run
from music_pipeline.engines.instrumental import compile_score
from music_pipeline.planning import section_lengths
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture, response
from test_plan_stage import PLAN, ROOT


def legacy_plan_run(brief, root, **options):
    """Keep historical PLAN reuse assertions on their unmarked legacy semantics."""
    root.mkdir()
    path=create_run(root,brief)
    run=load_run(path)
    run['evidence']['plan_stage_version']=1
    save_run(run)
    return coordinator.resume(path,**options)


def test_canonical_identity_survives_key_order_and_persistence():
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        path = create_run(Path(tmp), BRIEF)
        run = load_run(path)
        reordered = dict(reversed(list(CHOICE.items())))
        run['evidence']['choice'] = reordered
        save_run(run)
        restored = load_run(path)['evidence']['choice']
        def receipt_digest(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
        assert coordinator._data_digest(CHOICE) == receipt_digest(reordered) == receipt_digest(restored)


def test_section_allocator_revalidates_loaded_weights():
    for invalid in ([0, 2, 3, 1], [-1, 2, 3, 1], [1, 2, 3, 5], [True, 2, 3, 1]):
        with pytest.raises(ValueError, match='weights'):
            section_lengths(100, {**PLAN, 'section_weights': invalid})
        with pytest.raises(ValueError, match='weights'):
            compile_score(BRIEF, CHOICE, plan={**PLAN, 'section_weights': invalid})


def test_recovered_receipt_rejects_changed_choice_before_acceptance():
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            run = legacy_plan_run(BRIEF, Path(tmp) / 'runs', stop_after='render', endpoint=endpoint)
            path = Path(run['_path'])
            # Simulate interruption after the receipt was written, before controls were persisted.
            for key in ('bounded_plan', 'plan_receipt_sha256', 'plan_origin_choice_sha256'):
                run['evidence'].pop(key)
            run['evidence']['choice'] = {**CHOICE, 'motif': [62, 65, 69, 71, 69, 67, 64, 62]}
            with pytest.raises(ValueError, match='input identity mismatch'):
                coordinator._ensure_bounded_plan(path, run, assisted=True, endpoint=endpoint, model='music-pipeline-completion-9b')
            assert len(sent) == 2


def test_plan_symlinked_job_and_symlinked_receipt_fail_closed():
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        root = Path(tmp)
        path = create_run(root, BRIEF)
        outside = root / 'outside'
        outside.mkdir()
        sentinel = outside / 'model-receipt.json'
        sentinel.write_text('outside bytes must not be read as a valid receipt')
        old = sentinel.read_bytes()
        run = load_run(path)
        name = 'plan-' + 'a' * 32
        run['evidence'].update(plan_job=name, bounded_plan=PLAN, plan_receipt_sha256='0' * 64)
        (path / name).symlink_to(outside, target_is_directory=True)
        with pytest.raises((ValueError, OSError)):
            coordinator._load_bounded_plan(path, run)
        (path / name).unlink()
        (path / name).mkdir()
        (path / name / 'model-receipt.json').symlink_to(sentinel)
        with pytest.raises((ValueError, OSError)):
            coordinator._load_bounded_plan(path, run)
        assert sentinel.read_bytes() == old


def test_stop_after_plan_has_no_inference_or_plan_job():
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        with local_http_fixture([response(json.dumps(PLAN))]) as (endpoint, sent):
            run = coordinator.new_run(BRIEF, Path(tmp) / 'runs', stop_after='plan', endpoint=endpoint)
            assert run['state'] == 'PLAN'
            assert 'plan_job' not in run['evidence']
            assert sent == []


def test_targeted_revision_reuses_relative_plan_without_reclaiming_inference():
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        with local_http_fixture([response(json.dumps(CHOICE)), response(json.dumps(PLAN))]) as (endpoint, sent):
            run = legacy_plan_run(BRIEF, Path(tmp) / 'runs', stop_after='render', endpoint=endpoint)
            path = Path(run['_path'])
            original_identity = run['evidence']['plan_origin_choice_sha256']
            # Focus on the documented reuse contract, not a fabricated audio approval.
            run['evidence']['choice'] = copy.deepcopy(CHOICE)
            run['evidence']['choice']['motif'] = [62, 65, 69, 71, 69, 67, 64, 62]
            plan = coordinator._load_bounded_plan(path, run)
            score = compile_score(run['brief'], run['evidence']['choice'], plan=plan)
            assert score['plan']['high_point']['section'] == PLAN['high_point']
            assert run['evidence']['plan_origin_choice_sha256'] == original_identity
            assert coordinator._data_digest(run['evidence']['choice']) != original_identity
            assert len(sent) == 2
