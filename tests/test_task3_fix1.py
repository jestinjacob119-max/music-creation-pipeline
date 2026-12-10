"""Fix1 regressions: only owned synthetic fixtures; no listener/native evidence."""
import hashlib
import json
from pathlib import Path

import pytest

from music_pipeline import cleanup, coordinator as c, specialist_workflow
from music_pipeline.engines import singing
from music_pipeline import owned_records
from music_pipeline.state import load_run,save_run
from test_cli import BRIEF,CHOICE

LABEL='SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'


@pytest.fixture(autouse=True)
def forbidden_calls(tmp_path,monkeypatch):
    import socket
    def forbidden(*args,**kwargs):raise AssertionError('FIX1: native/inference/network boundary forbidden')
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)
    monkeypatch.setattr(c,'render_choices',forbidden)
    monkeypatch.setattr(c,'request_choice',forbidden)
    monkeypatch.setattr(specialist_workflow,'invoke',forbidden)
    monkeypatch.setattr(singing,'render_singing',forbidden)
    monkeypatch.setattr(socket.socket,'connect',forbidden)
    original=cleanup.apply_cleanup
    def owned_cleanup(plan,**kwargs):
        assert Path(plan['root']).is_relative_to(tmp_path)
        return original(plan,**kwargs)
    monkeypatch.setattr(cleanup,'apply_cleanup',owned_cleanup)


def manual(root,*,retained='cache/TASK.tmp',target='cache/task.tmp'):
    root.mkdir();(root/'cache').mkdir()
    final=root/retained;final.write_bytes(LABEL.encode())
    candidate=root/target
    if not candidate.exists():candidate.write_bytes(LABEL.encode())
    checksum=hashlib.sha256(final.read_bytes()).hexdigest()
    manifest={'owner':root.name,'active':False,'delivery_verified':True,
              'final_files':{retained:checksum},
              'files':[{'path':target,'sha256':checksum,'kind':'temporary','disposable':True,'references':[]}]}
    (root/'cleanup-manifest.json').write_text(json.dumps(manifest))
    return manifest,final,candidate


def test_i1_cross_inventory_case_alias_is_refused_on_any_filesystem(tmp_path):
    root=tmp_path/'manual';_,final,candidate=manual(root)
    print('I1 owned volume samefile=',final.samefile(candidate))
    before=final.read_bytes()
    with pytest.raises(ValueError,match='alias|retained'):
        cleanup.cleanup_plan(root)
    assert final.read_bytes()==before and candidate.read_bytes()==before
    assert not list(root.glob('.cleanup-*'))


def test_i1_exact_same_name_retained_row_stays_protected(tmp_path):
    root=tmp_path/'manual';_,final,_=manual(root,retained='cache/task.tmp')
    plan=cleanup.cleanup_plan(root)
    assert plan['eligible']==[] and plan['protected'][0]['path']=='cache/task.tmp'
    assert cleanup.apply_cleanup(plan,dry_run=False)['removed']==[]
    assert final.read_bytes()==LABEL.encode()


def test_i1_journal_reconstruction_cannot_restore_unsafe_alias_plan(tmp_path):
    root=tmp_path/'manual';manifest,final,candidate=manual(root)
    st=candidate.stat()
    plan={'root':str(root),'manifest_sha256':hashlib.sha256((root/'cleanup-manifest.json').read_bytes()).hexdigest(),
          'eligible':[{'path':'cache/task.tmp','sha256':manifest['files'][0]['sha256'],'inode':st.st_ino,'device':st.st_dev,'bytes':st.st_size}],
          'protected':[],'default':'DRY_RUN'}
    journal={'schema_version':1,'root':str(root),'plan':plan,'plan_sha256':c._data_digest(plan),
             'quarantine':'.cleanup-'+'a'*32,'status':'PREPARING',
             'targets':[{'path':'cache/task.tmp','name':'item-0','disposition':'pending'}]}
    (root/'cleanup-journal.json').write_text(json.dumps(journal))
    with pytest.raises(ValueError,match='alias|retained'):
        cleanup.apply_cleanup(plan,dry_run=False)
    assert final.read_bytes()==LABEL.encode() and candidate.exists()


def test_i2_large_references_fail_before_disposable_or_receipt_publication(tmp_path):
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render');root=Path(run['_path'])
    before=(root/'state.json').read_bytes()
    refs=[str(i)+':'+'é'*1000 for i in range(40)]
    with pytest.raises(ValueError,match='byte|size|bound'):
        cleanup.create_disposable(root,'tmp/oversize.tmp',b'explicit fixture',producer=LABEL,references=refs)
    assert not (root/'tmp/oversize.tmp').exists()
    assert not list((root/'evidence').glob('disposable-*'))
    assert (root/'state.json').read_bytes()==before


@pytest.mark.parametrize('extra',[0,1])
@pytest.mark.parametrize('limit',[32768,8*1024*1024])
def test_i2_exact_canonical_utf8_publication_boundary(tmp_path,extra,limit):
    value={'text':'é'*1000}
    raw=(json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    value['text']+='x'*(limit-len(raw)+extra)
    expected=(json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    target=tmp_path/'bounded.json'
    if extra:
        with pytest.raises(ValueError,match='byte|size|bound'):
            owned_records.publish_record(target,value,limit=limit)
        assert not target.exists()
    else:
        owned_records.publish_record(target,value,limit=limit)
        actual,_=owned_records.read_record(target,limit)
        assert actual==expected and len(actual)==limit


def large_inventory(root):
    """Explicit synthetic ownership metadata fixture, NOT native producer output."""
    from uuid import uuid4
    rows=[];refs=[]
    for index in range(350):
        row={'path':'tmp/old-'+str(index)+'.tmp','sha256':hashlib.sha256(b'').hexdigest(),
             'kind':'temporary','disposable':True,'owner':str(root),'producer':LABEL,
             'references':[str(i)+':'+'x'*1000 for i in range(24)],'bytes':0,'inode':1,'device':1}
        target=root/'evidence'/('disposable-'+uuid4().hex+'.json')
        raw=(json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
        assert len(raw)<32768
        target.write_bytes(raw);rows.append(row)
        refs.append({'path':str(target),'sha256':hashlib.sha256(raw).hexdigest()})
    saved=load_run(root);saved['evidence']['cleanup_inventory']=refs;save_run(saved)
    assert cleanup.ownership_inventory(load_run(root))==rows
    return rows


def test_i2_aggregate_manifest_budget_preflight_before_new_creation(tmp_path):
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render');root=Path(run['_path'])
    large_inventory(root);before=(root/'state.json').read_bytes()
    with pytest.raises(ValueError,match='byte|size|bound'):
        cleanup.create_disposable(root,'tmp/new.tmp',b'explicit synthetic',producer=LABEL)
    assert not (root/'tmp/new.tmp').exists()
    assert (root/'state.json').read_bytes()==before


def test_i2_oversize_manifest_never_published_at_delivery(tmp_path,monkeypatch):
    from test_specialist_integration import synthetic_engine
    from test_task3_cleanup import approval_for
    synthetic_engine(monkeypatch)
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE);root=Path(run['_path'])
    large_inventory(root)
    result=c.approve_run(root,approval_for(root))
    assert result['state']=='DELIVERED' and result['evidence']['cleanup_status']=='INCOMPLETE'
    assert not (root/'cleanup-manifest.json').exists()
    assert 'cleanup_manifest_sha256' not in result['evidence']
    assert not (root/'cleanup-journal.json').exists()


def test_i2_valid_unicode_reference_receipt_is_readable_and_protected(tmp_path,monkeypatch):
    from test_specialist_integration import synthetic_engine
    from test_task3_cleanup import approval_for
    synthetic_engine(monkeypatch)
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE);root=Path(run['_path'])
    row=cleanup.create_disposable(root,'tmp/referenced.tmp',b'retain referenced synthetic',producer=LABEL,
                                  references=['active synthetic reference தமிழ்'])
    assert cleanup.ownership_inventory(load_run(root))[0]['references']==row['references']
    assert len(Path(row['record_path']).read_bytes())<=32768
    result=c.approve_run(root,approval_for(root))
    assert result['state']=='CLEANED'
    assert result['evidence']['cleanup_result']['removed']==[]
    assert (root/'tmp/referenced.tmp').read_bytes()==b'retain referenced synthetic'


@pytest.mark.parametrize('extra',[0,1])
def test_i2_creation_identity_reserve_exact_byte_boundary(tmp_path,extra):
    row: dict={'path':'tmp/boundary.tmp','sha256':'0'*64,'kind':'temporary','disposable':True,
         'owner':str(tmp_path/'run'),'producer':LABEL,'references':['தமிழ்'],
         'bytes':0,'inode':cleanup.MAX_FILE_ID,'device':cleanup.MAX_FILE_ID}
    for index in range(1000):
        row['references'].append(str(index)+':')
        raw=(json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
        remaining=32768+extra-len(raw)
        assert remaining>=0
        row['references'][-1]+='x'*min(1000,remaining)
        if remaining<=1000:break
    assert len((json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode())==32768+extra
    cleanup._rows([row],owned=True)
    if extra:
        with pytest.raises(ValueError,match='byte'):
            cleanup._preflight_ownership(tmp_path/'run',[row])
    else:cleanup._preflight_ownership(tmp_path/'run',[row])


def test_i3_default_synthetic_lane_denies_fabricated_native_argv_even_with_optin_flag():
    import music_test_policy as policy
    environment={'MUSIC_REAL_AUDIO':'1','PYTHONPATH':'synthetic-parent','TMPDIR':'owned-scratch'}
    assert policy.select_lane('synthetic',environment)=='synthetic'
    arguments=('python',['python','studio.py','render','fixture.json'],None,dict(environment))
    with pytest.raises(PermissionError,match='native'):
        policy.audit_policy('subprocess.Popen',arguments,lane='synthetic',environment=environment)


def test_i3_native_policy_is_separate_without_executing_or_changing_running_lane():
    import music_test_policy as policy
    environment={'MUSIC_REAL_AUDIO':'1','PYTHONPATH':'authorized-future-parent','TMPDIR':'owned-scratch'}
    assert policy.select_lane('native',environment)=='native'
    for operation in ('doctor','render'):
        child={k:v for k,v in environment.items() if k!='PYTHONPATH'}
        arguments=('python',['python','studio.py',operation,'fixture.json'],None,child)
        policy.audit_policy('subprocess.Popen',arguments,lane='native',environment=environment)
    # These are fabricated dictionaries only; the actual command remains zero-flag synthetic.
    with pytest.raises(ValueError):policy.select_lane('native',{'MUSIC_REAL_AUDIO':'0'})
    with pytest.raises(ValueError):policy.select_lane('typo',environment)


def test_i3_synthetic_policy_keeps_environment_and_network_denial():
    import music_test_policy as policy
    environment={'PYTHONPATH':'required','MUSIC_REAL_AUDIO':'0'}
    arguments: tuple=('python',['python','studio.py','doctor'],None,{})
    with pytest.raises(PermissionError,match='environment'):
        policy.audit_policy('subprocess.Popen',arguments,lane='synthetic',environment=environment)
    for host,port in (('127.0.0.1',1234),('example.invalid',9999)):
        with pytest.raises(PermissionError,match='network'):
            policy.audit_policy('socket.connect',(None,(host,port)),lane='synthetic',environment=environment)


def delivered_checkpoint(tmp_path,monkeypatch):
    from test_specialist_integration import synthetic_engine
    from test_task3_cleanup import approval_for
    synthetic_engine(monkeypatch)
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE);root=Path(run['_path'])
    cleanup.create_disposable(root,'tmp/owned.tmp',b'explicit synthetic disposable',producer=LABEL)
    def interrupted(*args,**kwargs):raise KeyboardInterrupt('synthetic interruption after persisted approved delivery')
    with monkeypatch.context() as scoped:
        scoped.setattr(cleanup,'finish_delivery',interrupted)
        with pytest.raises(KeyboardInterrupt):c.approve_run(root,approval_for(root))
    delivered=load_run(root)
    assert delivered['state']=='DELIVERED'
    hashes=c._preview_hashes(Path(delivered['evidence']['final_package']))
    def forbidden(*args,**kwargs):raise AssertionError('No new export/inference/native call after delivery')
    monkeypatch.setattr(c,'export_piece',forbidden)
    monkeypatch.setattr(c,'render_choices',forbidden)
    return root,delivered,hashes


def test_i4_resume_commit_failure_persists_incomplete_and_recovers_truthfully(tmp_path,monkeypatch):
    from music_pipeline import contracts
    root,delivered,hashes=delivered_checkpoint(tmp_path,monkeypatch)
    transition=contracts.transition
    def fail(run,expected,next_state,evidence):
        if next_state==contracts.RunState.CLEANED:raise OSError('synthetic resume final CAS failure')
        return transition(run,expected,next_state,evidence)
    with monkeypatch.context() as scoped:
        scoped.setattr(contracts,'transition',fail)
        with pytest.raises(OSError,match='resume final CAS'):c.resume(root)
    saved=load_run(root)
    assert saved['state']=='DELIVERED' and saved['evidence']['cleanup_status']=='INCOMPLETE'
    assert saved['evidence']['cleanup_error']=={'type':'OSError','message':'synthetic resume final CAS failure'}
    assert json.loads((root/'cleanup-journal.json').read_text())['status']=='COMPLETE'
    assert not (root/'tmp/owned.tmp').exists()
    assert c._preview_hashes(Path(saved['evidence']['final_package']))==hashes
    assert saved['evidence']['active_job']==delivered['evidence']['active_job']
    recovered=c.resume(root)
    assert recovered['state']=='CLEANED'
    assert recovered['evidence']['cleanup_result']['removed']==[]
    assert recovered['evidence']['cleanup_result']['already_absent']==['tmp/owned.tmp']
    assert c._preview_hashes(Path(recovered['evidence']['final_package']))==hashes
    assert len(list(root.glob('delivery-*')))==1


def test_i4_failure_recorder_does_not_downgrade_newer_completed_state(tmp_path,monkeypatch):
    from music_pipeline import contracts
    root,_,hashes=delivered_checkpoint(tmp_path,monkeypatch)
    transition=contracts.transition;saved=[]
    def committed_then_error(run,expected,next_state,evidence):
        result=transition(run,expected,next_state,evidence)
        if next_state==contracts.RunState.CLEANED:
            saved.append(((root/'state.json').read_bytes(),(root/'state.json').stat().st_mtime_ns))
            raise OSError('synthetic post-commit notification failure')
        return result
    with monkeypatch.context() as scoped:
        scoped.setattr(contracts,'transition',committed_then_error)
        with pytest.raises(OSError):c.resume(root)
    current=load_run(root)
    assert current['state']=='CLEANED' and current['evidence']['cleanup_status']=='COMPLETE'
    assert ((root/'state.json').read_bytes(),(root/'state.json').stat().st_mtime_ns)==saved[0]
    assert c._preview_hashes(Path(current['evidence']['final_package']))==hashes
