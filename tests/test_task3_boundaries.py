"""Additional bounded/race/recovery probes on owned synthetic files only."""
import copy

import json
import os
from pathlib import Path
import uuid

import pytest

from music_pipeline import cleanup, coordinator as c, learning
from music_pipeline.state import load_run, save_run
import test_cleanup
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture
from test_specialist_integration import replies, synthetic_engine
from test_task3_cleanup import approval_for, LABEL
from test_task3_learning import feedback


@pytest.fixture(autouse=True)
def owned(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)


def manual(tmp_path):
    root=tmp_path/'manual';root.mkdir()
    return root,test_cleanup.CleanupTests().fixture(root)


def test_feedback_cap_and_exact_unicode_text_limits(tmp_path):
    store=tmp_path/'Feedback'
    event=learning.record_feedback(store,{**feedback(),'by':'🎼'*2000,'reason':'é'*2000,'genre_or_tradition':'தமிழ்'*400})
    assert learning.load_history(store)[0]==event
    for index in range(1000):
        (store/('feedback-invalid-'+str(index))).write_bytes(b'')
    with pytest.raises(ValueError,match='1000'):
        learning.load_history(store)


def test_feedback_bytes_changed_during_read_refused(tmp_path,monkeypatch):
    store=tmp_path/'Feedback';event=learning.record_feedback(store,feedback())
    original=learning.read_record;calls=[]
    def read(path,limit):
        raw,st=original(path,limit);calls.append(path)
        if len(calls)==1:
            Path(event['record_path']).write_bytes(raw+b'\n')
        return raw,st
    monkeypatch.setattr(learning,'read_record',read)
    with pytest.raises(ValueError,match='changed'):
        learning.load_history(store)


def test_recording_refuses_to_exceed_history_cap(tmp_path):
    store=tmp_path/'Feedback';template=learning.record_feedback(store,feedback())
    for _ in range(999):
        identifier=uuid.uuid4().hex;target=store/('feedback-'+identifier+'.json')
        target.write_text(json.dumps({**template,'id':identifier,'record_path':str(target)}))
    assert len(learning.load_history(store))==1000
    with pytest.raises(ValueError,match='1000|cap'):
        learning.record_feedback(store,feedback())
    assert len(list(store.glob('feedback-*.json')))==1000


def test_missing_brief_cannot_turn_actual_run_into_manual_cleanup(tmp_path):
    root,(final,temp,manifest)=manual(tmp_path)
    (root/'state.json').write_text(json.dumps({'state':'DELIVERED','revision':1,'brief':BRIEF,'evidence':{}}))
    with pytest.raises((ValueError,OSError)):
        cleanup.apply_cleanup(cleanup.cleanup_plan(root),dry_run=False)
    assert temp.is_file() and final.is_file()


@pytest.mark.parametrize('mutation', ['unknown','bool-size','reference-type','case-alias','noncanonical','oversize-count','nonfinite','duplicate-json'])
def test_manifest_whole_validation_before_any_move(tmp_path,mutation,monkeypatch):
    root,(final,temp,manifest)=manual(tmp_path)
    if mutation=='unknown':manifest['extra']=1
    elif mutation=='bool-size':manifest['files'][0]['disposable']=1
    elif mutation=='reference-type':manifest['files'][0]['references']=[{}]
    elif mutation=='case-alias':manifest['files'].append({**manifest['files'][0],'path':'cache/TASK.tmp'})
    elif mutation=='noncanonical':manifest['files'][0]['path']='cache//task.tmp'
    elif mutation=='oversize-count':manifest['files']*=1001
    elif mutation=='nonfinite':manifest['files'][0]['sha256']=float('inf')
    target=root/'cleanup-manifest.json';target.write_text(json.dumps(manifest))
    if mutation=='duplicate-json':target.write_text(target.read_text().replace('"owner":','"owner":"duplicate", "owner":'))
    def forbidden(*args,**kwargs):raise AssertionError('No move before all validation')
    monkeypatch.setattr(cleanup,'_publish_exclusive',forbidden)
    with pytest.raises(ValueError):cleanup.cleanup_plan(root)
    assert final.is_file() and temp.is_file()


@pytest.mark.parametrize('mutation',['inode','hardlink','symlink','parent-symlink','bytes'])
def test_stale_target_identity_races(tmp_path,mutation):
    root,(final,temp,manifest)=manual(tmp_path);plan=cleanup.cleanup_plan(root)
    if mutation=='inode':
        old=temp.read_bytes();temp.rename(temp.with_name('retained-old'));temp.write_bytes(old)
    elif mutation=='hardlink':os.link(temp,root/'alias')
    elif mutation=='symlink':temp.unlink();temp.symlink_to(final)
    elif mutation=='parent-symlink':
        temp.parent.rename(root/'retained-cache');(root/'cache').symlink_to(root/'retained-cache',target_is_directory=True)
    else:temp.write_bytes(b'changed')
    with pytest.raises((ValueError,OSError)):cleanup.apply_cleanup(plan,dry_run=False)
    assert final.is_file() and temp.exists()


def test_repeated_manual_application_has_no_false_counts_or_receipt_rewrite(tmp_path):
    root,(_,temp,_)=manual(tmp_path);plan=cleanup.cleanup_plan(root)
    first=cleanup.apply_cleanup(plan,dry_run=False)
    before={p:(p.read_bytes(),p.stat().st_mtime_ns) for p in root.rglob('*') if p.is_file()}
    second=cleanup.apply_cleanup(plan,dry_run=False)
    assert first['removed']==['cache/task.tmp'] and second['removed']==[]
    assert second['already_absent']==['cache/task.tmp'] and not temp.exists()
    assert all((p.read_bytes(),p.stat().st_mtime_ns)==v for p,v in before.items())


@pytest.mark.parametrize('value',[[],{},None,True])
def test_journal_malformed_disposition_and_status_refused_as_validation(tmp_path,value):
    root,(_,temp,_)=manual(tmp_path);plan=cleanup.cleanup_plan(root)
    cleanup.apply_cleanup(plan,dry_run=False)
    journal=root/'cleanup-journal.json';data=json.loads(journal.read_text());data['status']=value
    journal.write_text(json.dumps(data))
    with pytest.raises(ValueError):cleanup.apply_cleanup(plan,dry_run=False)
    assert not temp.exists()


def test_actual_specialist_delivery_cleanup_and_revision_preserve_snapshot(tmp_path,monkeypatch):
    synthetic_engine(monkeypatch)
    learning.record_feedback(tmp_path/'Feedback',feedback())
    with local_http_fixture([*replies(),*replies()[1:]]) as (endpoint,sent):
        first=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,assisted=False)
        path=Path(first['_path']);snapshot=copy.deepcopy(first['evidence']['preference_snapshot'])
        cleanup.create_disposable(path,'tmp/synthetic.tmp',b'disposable synthetic',producer=LABEL)
        revised=c.revise_run(path,reason=LABEL,choices={**CHOICE,'development':'octave_return'})
        assert revised['evidence']['preference_snapshot']==snapshot
        assert revised['evidence']['prior_takes'][0]['choice']['rhythm_id']=='spacious_quarters'
        learning.record_feedback(tmp_path/'Feedback',{**feedback(),'value':'syncopated'})
        second=c.resume(path)
        assert second['evidence']['choice']['rhythm_id']==CHOICE['rhythm_id']
        assert second['evidence']['choice_origin']['preference_application']=='disabled_explicit_revision'
        final=c.approve_run(path,approval_for(path))
        assert final['state']=='CLEANED' and len(sent)==11
        provenance=json.loads((Path(final['evidence']['final_package'])/'production.json').read_text())['provenance']
        assert provenance['specialist_evidence']==c._specialist_provenance(final)['specialist_evidence']
        assert provenance['preference_evidence']['snapshot']==snapshot
        assert not (path/'tmp/synthetic.tmp').exists()


def test_legacy_delivery_never_automatically_creates_cleanup(tmp_path,monkeypatch):
    from music_pipeline.contracts import create_run
    synthetic_engine(monkeypatch);root=tmp_path/'legacy';root.mkdir()
    pending=c.resume(create_run(root,BRIEF),choices=CHOICE)
    delivered=c.approve_run(pending['_path'],approval_for(pending['_path']))
    assert delivered['state']=='DELIVERED'
    assert not (Path(delivered['_path'])/'cleanup-manifest.json').exists()
    assert c.resume(delivered['_path'])['state']=='DELIVERED'


@pytest.mark.parametrize('mutation',['journal-missing','journal-status','marker','snapshot','approval','manifest','creation-ref'])
def test_cleaned_resume_rechecks_proofs_without_inference(tmp_path,monkeypatch,mutation):
    synthetic_engine(monkeypatch)
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE)
    cleanup.create_disposable(run['_path'],'tmp/synthetic.tmp',b'explicit disposable',producer=LABEL)
    run=c.approve_run(run['_path'],approval_for(run['_path']));assert run['state']=='CLEANED'
    path=Path(run['_path'])
    if mutation=='journal-missing':(path/'cleanup-journal.json').unlink()
    elif mutation=='journal-status':
        target=path/'cleanup-journal.json';data=json.loads(target.read_text());data['status']='INCOMPLETE';target.write_text(json.dumps(data))
    elif mutation=='marker':del run['evidence']['cleanup_lifecycle_version'];save_run(run)
    elif mutation=='snapshot':Path(run['evidence']['preference_snapshot']['path']).write_bytes(b'{}')
    elif mutation=='approval':run['evidence']['approved_by']='fabricated other reviewer';save_run(run)
    elif mutation=='creation-ref':run['evidence']['cleanup_inventory']=[];save_run(run)
    else:(path/'cleanup-manifest.json').write_bytes(b'{}')
    with pytest.raises((ValueError,OSError)):c.resume(path)
    assert load_run(path)['state']=='CLEANED'
