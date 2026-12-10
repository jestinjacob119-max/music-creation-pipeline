"""F1 pure caller contracts, NOT real approval/delivery/deletion/listening evidence."""
import copy
from contextlib import contextmanager
from pathlib import Path

import pytest

from music_pipeline import cleanup,coordinator as c,state

LABEL='SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'


@pytest.fixture(autouse=True)
def forbid_side_effects(monkeypatch):
    import socket
    import subprocess
    from music_pipeline import delivery,specialist_workflow
    from music_pipeline.engines import instrumental,local_llm,singing
    def forbidden(*args,**kwargs):raise AssertionError('FIX2: native/network/actual approval/export/deletion forbidden')
    for module,name in ((c,'render_choices'),(c,'request_choice'),(c,'export_piece'),
                        (delivery,'export_piece'),(instrumental,'render_choices'),
                        (local_llm,'request_choice'),(local_llm,'request_plan'),
                        (singing,'render_singing'),(specialist_workflow,'invoke'),
                        (cleanup,'apply_cleanup'),(cleanup,'create_disposable'),
                        (socket.socket,'connect'),(socket.socket,'bind'),
                        (subprocess,'run'),(subprocess,'Popen')):
        monkeypatch.setattr(module,name,forbidden)


def caller_fixture(tmp_path,monkeypatch,*,phase=None,stale=False):
    root=tmp_path/'pure-labelled-checkpoint';root.mkdir()
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)
    primary=OSError('SYNTHETIC final-CAS failure')
    secondary=OSError('SYNTHETIC failure-recorder '+str(phase)+' refusal')
    saved: dict={'_path':str(root),'state':'DELIVERED','revision':10,
           'evidence':{'fixture_label':LABEL,'cleanup_lifecycle_version':1,
                       'cleanup_status':'PENDING','final_files':{'synthetic-canary':'0'*64}}}
    if stale:
        saved['evidence'].update(cleanup_status='INCOMPLETE',
            cleanup_error={'type':'OSError','message':str(primary)})
    before=copy.deepcopy(saved)
    calls={'checkpoint':0,'lifecycle':0,'lease':0,'load':0,'save':0}

    def checkpoint(path,event):
        assert Path(path)==root and event=={'synthetic_fixture':LABEL}
        calls['checkpoint']+=1
        return copy.deepcopy(saved)

    def lifecycle(path):
        assert Path(path)==root
        calls['lifecycle']+=1
        raise primary

    @contextmanager
    def lease(path):
        assert Path(path)==root
        calls['lease']+=1
        if phase=='lease':raise secondary
        yield

    def load(path):
        assert Path(path)==root
        calls['load']+=1
        if (phase=='load' and calls['load']==1) or (phase=='readback' and calls['load']==2):raise secondary
        return copy.deepcopy(saved)

    def save(current):
        assert current['_path']==str(root)
        assert current['evidence']['cleanup_error']=={'type':'OSError','message':str(primary)}
        calls['save']+=1
        if phase=='save':raise secondary
        if phase=='unconfirmed':return  # Inject a write that cannot be confirmed, not successful persistence.
        current['revision']+=1
        saved.clear();saved.update(copy.deepcopy(current))

    monkeypatch.setattr(c,'_approve_run_locked',checkpoint)
    monkeypatch.setattr(cleanup,'_finish_delivery',lifecycle)
    monkeypatch.setattr(c,'_lease',lease)
    monkeypatch.setattr(state,'load_run',load)
    monkeypatch.setattr(c,'load_run',load)
    monkeypatch.setattr(state,'save_run',save)
    return root,saved,before,calls,primary,secondary


@pytest.mark.parametrize('phase',['lease','load','save'])
@pytest.mark.parametrize('stale',[False,True])
def test_f1_unrecordable_failure_is_not_masked_by_approval(tmp_path,monkeypatch,phase,stale):
    root,saved,before,calls,primary,secondary=caller_fixture(tmp_path,monkeypatch,phase=phase,stale=stale)
    with pytest.raises(OSError) as raised:
        c.approve_run(root,{'synthetic_fixture':LABEL})
    assert raised.value is secondary
    assert raised.value.__cause__ is primary
    assert saved==before  # No delivery evidence changed and no stale label certifies this failure.
    assert calls['checkpoint']==1 and calls['lifecycle']==1 and calls['lease']==1
    assert calls['save']==(1 if phase=='save' else 0)


def test_f1_recorded_failure_returns_delivery_only_after_specific_write_and_readback(tmp_path,monkeypatch):
    root,saved,before,calls,primary,_=caller_fixture(tmp_path,monkeypatch)
    result=c.approve_run(root,{'synthetic_fixture':LABEL})
    assert result==saved and result['state']=='DELIVERED'
    assert result['evidence']['cleanup_status']=='INCOMPLETE'
    assert result['evidence']['cleanup_error']=={'type':'OSError','message':str(primary)}
    assert result['evidence']['final_files']==before['evidence']['final_files']
    assert result['revision']>before['revision'] and calls['load']==2 and calls['save']==1
    assert calls['lifecycle']==1


def test_f1_unconfirmed_write_does_not_reuse_preexisting_incomplete_label(tmp_path,monkeypatch):
    root,saved,before,calls,primary,_=caller_fixture(tmp_path,monkeypatch,phase='unconfirmed',stale=True)
    with pytest.raises(RuntimeError,match='confirm') as raised:
        c.approve_run(root,{'synthetic_fixture':LABEL})
    assert raised.value.__cause__ is primary
    assert saved==before and calls['save']==1 and calls['lifecycle']==1


def test_f1_readback_refusal_propagates_with_original_cause(tmp_path,monkeypatch):
    root,saved,before,calls,primary,secondary=caller_fixture(tmp_path,monkeypatch,phase='readback')
    with pytest.raises(OSError) as raised:
        c.approve_run(root,{'synthetic_fixture':LABEL})
    assert raised.value is secondary and raised.value.__cause__ is primary
    assert saved['evidence']['final_files']==before['evidence']['final_files']
    assert calls['save']==1 and calls['lifecycle']==1


def test_f1_default_resume_contract_keeps_original_exception_after_recording(tmp_path,monkeypatch):
    root,saved,before,calls,primary,_=caller_fixture(tmp_path,monkeypatch)
    with pytest.raises(OSError) as raised:cleanup.finish_delivery(root)
    assert raised.value is primary
    assert saved['evidence']['cleanup_status']=='INCOMPLETE'
    assert saved['evidence']['final_files']==before['evidence']['final_files']
    assert calls['checkpoint']==0 and calls['lifecycle']==1 and calls['save']==1
