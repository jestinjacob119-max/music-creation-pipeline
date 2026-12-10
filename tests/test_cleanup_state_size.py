"""Maximum-count Unicode cleanup and state writer/reader compatibility."""
import hashlib
from uuid import uuid4

import pytest

from music_pipeline import cleanup, coordinator as c
from music_pipeline.contracts import _atomic_persist_run
from music_pipeline.owned_records import publish_record
from music_pipeline.state import load_run, save_run
from test_cleanup_completion_findings import pending
from test_task2_evidence_boundaries import isolated as _isolated
from test_task3_cleanup import LABEL, approval_for


isolated = _isolated

def test_maximum_unicode_inventory_never_commits_unreadable_state(tmp_path, monkeypatch, isolated):
    path = pending(tmp_path, monkeypatch, isolated)
    parent = path / 'tmp'
    for _ in range(4):parent = parent / ('界' * 40)
    parent.mkdir(parents=True)
    refs = []; files = []
    for index in range(1000):
        file = parent / f'{index}.tmp'; file.write_bytes(b'x'); files.append(file)
        st = file.stat()
        row = {'path':file.relative_to(path).as_posix(), 'sha256':hashlib.sha256(b'x').hexdigest(),
               'kind':'temporary','disposable':True,'references':[], 'owner':str(path),
               'producer':LABEL,'bytes':1,'inode':st.st_ino,'device':st.st_dev}
        receipt = path / 'evidence' / ('disposable-' + uuid4().hex + '.json')
        refs.append({'path':str(receipt),'sha256':publish_record(receipt,row,limit=32768)})
    run = load_run(path); run['evidence']['cleanup_inventory'] = refs; save_run(run)
    assert len(cleanup.ownership_inventory(load_run(path))) == 1000
    result = c.approve_run(path, approval_for(path))
    restored = load_run(path)
    assert restored['state'] == result['state']
    if restored['state'] == 'CLEANED':
        assert len(restored['evidence']['cleanup_result']['removed']) == 1000
        assert not any(f.exists() for f in files)
        assert c.resume(path)['state'] == 'CLEANED'
    else:
        assert restored['state'] == 'DELIVERED'
        assert restored['evidence']['cleanup_status'] == 'INCOMPLETE'
        assert all(f.read_bytes() == b'x' for f in files)


def test_state_writer_refuses_reader_limit_overflow_before_replace(tmp_path, monkeypatch, isolated):
    path = pending(tmp_path, monkeypatch, isolated)
    before = (path / 'state.json').read_bytes()
    run = load_run(path); run['evidence']['synthetic_padding'] = 'x' * 1048576
    with pytest.raises(ValueError, match='size|limit|bound'):
        _atomic_persist_run(path, run)
    assert (path / 'state.json').read_bytes() == before
    assert load_run(path)['state'] == 'AUDITION_PENDING'
