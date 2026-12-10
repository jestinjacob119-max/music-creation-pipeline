"""Durable disposable creation; every file here is an owned synthetic fixture."""

import pytest

from music_pipeline import cleanup, coordinator as c, state
from test_cleanup_completion_findings import pending
from test_task2_evidence_boundaries import isolated as _isolated
from test_task3_cleanup import LABEL, approval_for


isolated = _isolated

@pytest.mark.parametrize('boundary', ['target', 'receipt', 'before_state', 'after_state'])
def test_registration_interruption_reconciles_exact_original_identity(tmp_path, monkeypatch, isolated, boundary):
    path = pending(tmp_path, monkeypatch, isolated)
    (path / 'tmp').mkdir()
    unrelated = path / 'tmp/unrelated.tmp'; unrelated.write_bytes(b'retain unrelated')
    write, publish, record, save = cleanup._write_at, cleanup._publish_exclusive, cleanup.publish_record, state.save_run

    def writing(fd, name, content):
        result = write(fd, name, content)
        if boundary == 'target' and name == 'owned.tmp':raise KeyboardInterrupt('synthetic target publication interruption')
        return result
    def publishing(source, name, destination, target):
        result = publish(source, name, destination, target)
        if boundary == 'target' and target == 'owned.tmp':raise KeyboardInterrupt('synthetic target rename interruption')
        return result
    def recording(target, value, **kwargs):
        result = record(target, value, **kwargs)
        if boundary == 'receipt' and target.name.startswith('disposable-'):raise KeyboardInterrupt('synthetic ownership receipt interruption')
        return result
    def saving(run):
        completing = bool(run['evidence'].get('cleanup_inventory')) and not run['evidence'].get('disposable_registration')
        if completing and boundary == 'before_state':raise KeyboardInterrupt('synthetic before inventory commit')
        result = save(run)
        if completing and boundary == 'after_state':raise KeyboardInterrupt('synthetic after inventory commit')
        return result

    with monkeypatch.context() as scoped:
        scoped.setattr(cleanup, '_write_at', writing)
        scoped.setattr(cleanup, '_publish_exclusive', publishing)
        scoped.setattr(cleanup, 'publish_record', recording)
        scoped.setattr(state, 'save_run', saving)
        with pytest.raises(KeyboardInterrupt):
            cleanup.create_disposable(path, 'tmp/owned.tmp', b'owned original', producer=LABEL)
    original_inode = (path / 'tmp/owned.tmp').stat().st_ino
    row = cleanup.create_disposable(path, 'tmp/owned.tmp', b'owned original', producer=LABEL)
    assert row['inode'] == original_inode
    assert (path / 'tmp/owned.tmp').read_bytes() == b'owned original'
    assert len(cleanup.ownership_inventory(state.load_run(path))) == 1
    assert c.approve_run(path, approval_for(path))['state'] == 'CLEANED'
    assert unrelated.read_bytes() == b'retain unrelated'
