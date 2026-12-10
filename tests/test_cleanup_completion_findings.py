"""Cleanup handoff and rollback evidence using only owned disposable fixtures."""
from pathlib import Path

import pytest

from music_pipeline import cleanup, coordinator as c
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import isolated as _isolated
from test_task3_cleanup import LABEL, approval_for


isolated = _isolated

def pending(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    monkeypatch.setattr(c, 'approve_run', isolated[2])
    return Path(c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)['_path'])


@pytest.mark.parametrize('mutation', ['reappeared', 'missing_empty_journal'])
def test_cleanup_final_handoff_rechecks_durable_completion(tmp_path, monkeypatch, isolated, mutation):
    path = pending(tmp_path, monkeypatch, isolated)
    if mutation == 'reappeared':
        cleanup.create_disposable(path, 'tmp/owned.tmp', b'original disposable', producer=LABEL)
    original = cleanup.apply_cleanup

    def at_handoff(*args, **kwargs):
        result = original(*args, **kwargs)
        if mutation == 'reappeared':
            (path / 'tmp/owned.tmp').write_bytes(b'unrelated reappeared bytes - preserve')
        else:
            (path / 'cleanup-journal.json').rename(path / 'retained-journal.json')
        return result

    monkeypatch.setattr(cleanup, 'apply_cleanup', at_handoff)
    result = c.approve_run(path, approval_for(path))
    assert result['state'] == 'DELIVERED'
    assert result['evidence']['cleanup_status'] == 'INCOMPLETE'
    assert load_run(path)['state'] == 'DELIVERED'
    if mutation == 'reappeared':
        assert (path / 'tmp/owned.tmp').read_bytes() == b'unrelated reappeared bytes - preserve'


@pytest.mark.parametrize('result', [None, {'removed':['tmp/not-owned.tmp'], 'already_absent':[]}])
def test_completed_cleanup_result_must_match_journal_partition(tmp_path, monkeypatch, isolated, result):
    path = pending(tmp_path, monkeypatch, isolated)
    cleanup.create_disposable(path, 'tmp/owned.tmp', b'owned disposable', producer=LABEL)
    run = c.approve_run(path, approval_for(path))
    assert run['state'] == 'CLEANED'
    run['evidence']['cleanup_result'] = result
    save_run(run)
    with pytest.raises(ValueError, match='cleanup|Cleanup'):
        c.resume(path)


def test_second_interruption_after_rollback_restore_is_recoverable(tmp_path, monkeypatch, isolated):
    path = pending(tmp_path, monkeypatch, isolated)
    for name in ('one.tmp', 'two.tmp'):
        cleanup.create_disposable(path, 'tmp/' + name, name.encode(), producer=LABEL)
    persist, publish = cleanup._persist_journal, cleanup._publish_exclusive

    def fail_after_quarantined(root, journal):
        persist(root, journal)
        if journal['targets'] and all(t['disposition'] == 'quarantined' for t in journal['targets']):
            raise OSError('synthetic first interruption after durable quarantine')

    def stop_after_restore(source, name, destination, target):
        result = publish(source, name, destination, target)
        if name == 'item-1' and target == 'two.tmp':
            raise KeyboardInterrupt('synthetic second interruption after reverse move')
        return result

    with monkeypatch.context() as scoped:
        scoped.setattr(cleanup, '_persist_journal', fail_after_quarantined)
        scoped.setattr(cleanup, '_publish_exclusive', stop_after_restore)
        with pytest.raises(KeyboardInterrupt):
            c.approve_run(path, approval_for(path))
    assert (path / 'tmp/two.tmp').read_bytes() == b'two.tmp'
    assert c.resume(path)['state'] == 'CLEANED'
