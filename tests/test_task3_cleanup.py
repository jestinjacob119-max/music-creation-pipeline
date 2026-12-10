"""Owned synthetic lifecycle/deletion fixtures, never real take approval."""
import hashlib
import json
import os
from pathlib import Path

import pytest

from music_pipeline import cleanup, coordinator as c
from music_pipeline.state import load_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine

LABEL = 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'
APPROVAL = {'audition_approved':True,'approval_source':'human','approved_by':LABEL,
            'brief_adherence_pass':True,'rights_status':'RESEARCH_ALLOWED'}


def approval_for(path):
    """Bind the explicitly synthetic contract declaration to its current fixture."""
    run = load_run(Path(path))
    return {**APPROVAL, 'run': str(Path(path)),
            'take_index': run['evidence'].get('take_index', 1),
            'audio_sha256': run['evidence']['preview_files']['music.wav']}


@pytest.fixture(autouse=True)
def owned(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)


def pending(tmp_path,monkeypatch):
    synthetic_engine(monkeypatch)
    return c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE)


def test_real_approved_delivery_triggers_registered_synthetic_deletion(tmp_path,monkeypatch):
    run = pending(tmp_path,monkeypatch); path = Path(run['_path'])
    assert run['evidence']['cleanup_lifecycle_version'] == 1
    disposable = cleanup.create_disposable(path,'tmp/fixture.tmp',b'explicit synthetic disposable',producer=LABEL)
    assert Path(disposable['record_path']).is_file()
    protected = {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob('*') if p.is_file() and p.name != 'state.json'}
    protected.pop(path/'tmp/fixture.tmp')
    for name in ('cache/model.gguf','tmp/lyrics.txt','tmp/motif.json','cache/retained.wav','inputs/original.mid'):
        file = path/name;file.parent.mkdir(exist_ok=True);file.write_bytes(LABEL.encode())
        protected[file] = hashlib.sha256(file.read_bytes()).hexdigest()
    delivered = c.approve_run(path,approval_for(path))
    assert delivered['state'] == 'CLEANED'
    assert not (path/'tmp/fixture.tmp').exists()
    assert delivered['evidence']['cleanup_result']['removed'] == ['tmp/fixture.tmp']
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in protected.items())
    final = Path(delivered['evidence']['final_package'])
    assert {p.name for p in final.iterdir()} == {'music.wav','Description.md','Tags.md','production.json'}
    assert 170 <= len((final/'Description.md').read_text().split()) <= 190
    assert ',' in (final/'Tags.md').read_text()
    provenance = json.loads((final/'production.json').read_text())['provenance']
    assert provenance['approval']['approved_by'] == LABEL
    assert provenance['preference_evidence']['snapshot'] == delivered['evidence']['preference_snapshot']
    before = {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in path.rglob('*') if p.is_file()}
    assert c.resume(path)['state'] == 'CLEANED'
    assert all((p.read_bytes(),p.stat().st_mtime_ns)==v for p,v in before.items())
    repeated = cleanup.apply_cleanup(cleanup.cleanup_plan(path),dry_run=False)
    assert repeated['removed'] == [] and repeated['already_absent'] == ['tmp/fixture.tmp']


def test_pending_and_self_attested_manifest_cannot_delete(tmp_path,monkeypatch):
    run = pending(tmp_path,monkeypatch);path = Path(run['_path'])
    cleanup.create_disposable(path,'tmp/fixture.tmp',b'preserve pending',producer=LABEL)
    fake = {'owner':path.name,'active':False,'delivery_verified':True,
            'final_files':{'preview/music.wav':run['evidence']['preview_files']['music.wav']},
            'files':[{'path':'tmp/fixture.tmp','kind':'temporary','disposable':True,'references':[],
                      'sha256':hashlib.sha256(b'preserve pending').hexdigest()}]}
    (path/'cleanup-manifest.json').write_text(json.dumps(fake))
    with pytest.raises(ValueError):cleanup.apply_cleanup(cleanup.cleanup_plan(path),dry_run=False)
    assert (path/'tmp/fixture.tmp').read_bytes() == b'preserve pending'
    assert c.resume(path)['state'] == 'AUDITION_PENDING'


@pytest.mark.parametrize('case',['unlink','quarantine','journal'])
def test_cleanup_failure_preserves_delivery_and_recovery_is_truthful(tmp_path,monkeypatch,case):
    run = pending(tmp_path,monkeypatch);path = Path(run['_path'])
    for name in ('one.tmp','two.tmp'):
        cleanup.create_disposable(path,'tmp/'+name,name.encode(),producer=LABEL)
    original_unlink = cleanup.os.unlink
    original_publish = cleanup._publish_exclusive
    original_persist = cleanup._persist_journal
    def unlink(name,*args,**kwargs):
        if name == 'item-1':raise OSError('synthetic partial unlink failure')
        return original_unlink(name,*args,**kwargs)
    def publish(src,name,dest,target):
        if target == 'item-1':raise OSError('synthetic quarantine failure')
        return original_publish(src,name,dest,target)
    def persist(root,journal):
        if any(row['disposition']=='removed' for row in journal['targets']):
            raise OSError('synthetic receipt persistence failure after unlink')
        return original_persist(root,journal)
    with monkeypatch.context() as scoped:
        if case == 'unlink':scoped.setattr(cleanup.os,'unlink',unlink)
        elif case == 'quarantine':scoped.setattr(cleanup,'_publish_exclusive',publish)
        else:scoped.setattr(cleanup,'_persist_journal',persist)
        result = c.approve_run(path,approval_for(path))
    assert result['state'] == 'DELIVERED'
    assert result['evidence']['cleanup_status'] == 'INCOMPLETE'
    final = Path(result['evidence']['final_package'])
    hashes = c._preview_hashes(final)
    assert (path/'cleanup-journal.json').is_file()
    if case == 'journal':
        with pytest.raises(ValueError,match='uncertain|Uncertain'):
            c.resume(path)
        assert load_run(path)['state'] == 'DELIVERED'
    else:
        recovered = c.resume(path)
        assert recovered['state'] == 'CLEANED'
        assert recovered['evidence']['cleanup_result']['already_absent'] == (['tmp/one.tmp'] if case=='unlink' else [])
    assert c._preview_hashes(final) == hashes
    assert len(list(path.glob('delivery-*'))) == 1


@pytest.mark.parametrize('relative',['tmp/../outside','tmp//a','tmp/./a','tmp/A/../../a','/tmp/a','cache/model.GGUF','tmp/receipt.json','tmp/music.wav','tmp/lyrics.TXT'])
def test_creation_refuses_protected_or_noncanonical_names(tmp_path,monkeypatch,relative):
    run = c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render')
    with pytest.raises(ValueError):
        cleanup.create_disposable(run['_path'],relative,b'never publish',producer=LABEL)


def test_registered_inode_and_link_races_refused(tmp_path,monkeypatch):
    run = pending(tmp_path,monkeypatch);path = Path(run['_path'])
    cleanup.create_disposable(path,'tmp/owned.tmp',b'owned',producer=LABEL)
    os.link(path/'tmp/owned.tmp',path/'tmp/hardlink')
    delivered = c.approve_run(path,approval_for(path))
    assert delivered['state'] == 'DELIVERED'
    assert (path/'tmp/owned.tmp').exists()
    assert delivered['evidence']['cleanup_status'] == 'INCOMPLETE'


def test_state_commit_failure_after_deletion_is_explicit_and_resumable(tmp_path,monkeypatch):
    from music_pipeline import contracts
    run=pending(tmp_path,monkeypatch);path=Path(run['_path'])
    cleanup.create_disposable(path,'tmp/owned.tmp',b'explicit synthetic disposable',producer=LABEL)
    original=contracts.transition
    def transition(run,expected,next_state,evidence):
        if next_state==contracts.RunState.CLEANED:raise OSError('synthetic state persistence failure')
        return original(run,expected,next_state,evidence)
    with monkeypatch.context() as scoped:
        scoped.setattr(contracts,'transition',transition)
        result=c.approve_run(path,approval_for(path))
    assert result['state']=='DELIVERED' and result['evidence']['cleanup_status']=='INCOMPLETE'
    assert not (path/'tmp/owned.tmp').exists()
    again=c.resume(path)
    assert again['state']=='CLEANED' and again['evidence']['cleanup_result']['removed']==[]
    assert again['evidence']['cleanup_result']['already_absent']==['tmp/owned.tmp']


def test_manifest_publication_interruption_adopts_only_exact_owned_manifest(tmp_path,monkeypatch):
    run=pending(tmp_path,monkeypatch);path=Path(run['_path'])
    cleanup.create_disposable(path,'tmp/owned.tmp',b'explicit synthetic disposable',producer=LABEL)
    original=cleanup.publish_record
    def interrupted(target,value,**kwargs):
        result=original(target,value,**kwargs)
        if target.name=='cleanup-manifest.json':raise KeyboardInterrupt('synthetic postpublication interruption')
        return result
    with monkeypatch.context() as scoped:
        scoped.setattr(cleanup,'publish_record',interrupted)
        with pytest.raises(KeyboardInterrupt):c.approve_run(path,approval_for(path))
    assert load_run(path)['state']=='DELIVERED' and (path/'tmp/owned.tmp').exists()
    recovered=c.resume(path)
    assert recovered['state']=='CLEANED'
    assert recovered['evidence']['cleanup_result']['removed']==['tmp/owned.tmp']


def test_f1_approval_returns_confirmed_newer_completed_state_without_retries(tmp_path,monkeypatch):
    from music_pipeline import contracts,specialist_workflow
    run=pending(tmp_path,monkeypatch);path=Path(run['_path'])
    cleanup.create_disposable(path,'tmp/owned.tmp',b'explicit synthetic disposable',producer=LABEL)
    original_transition=contracts.transition;original_export=c.export_piece;original_cleanup=cleanup.apply_cleanup
    commits=[];exports=[];applications=[]
    def committed_then_error(current,expected,next_state,evidence):
        result=original_transition(current,expected,next_state,evidence)
        if next_state==contracts.RunState.CLEANED:
            commits.append(((path/'state.json').read_bytes(),(path/'state.json').stat().st_mtime_ns))
            raise OSError('synthetic post-CAS notification failure')
        return result
    def export(*args,**kwargs):
        exports.append(args[1]);return original_export(*args,**kwargs)
    def apply(plan,**kwargs):
        applications.append(plan);return original_cleanup(plan,**kwargs)
    def forbidden(*args,**kwargs):raise AssertionError('No native/inference retry after synthetic delivery')
    monkeypatch.setattr(contracts,'transition',committed_then_error)
    monkeypatch.setattr(c,'export_piece',export)
    monkeypatch.setattr(cleanup,'apply_cleanup',apply)
    monkeypatch.setattr(c,'render_choices',forbidden)
    monkeypatch.setattr(c,'request_choice',forbidden)
    monkeypatch.setattr(specialist_workflow,'invoke',forbidden)
    result=c.approve_run(path,approval_for(path))
    assert result['state']=='CLEANED' and result['evidence']['cleanup_status']=='COMPLETE'
    assert ((path/'state.json').read_bytes(),(path/'state.json').stat().st_mtime_ns)==commits[0]
    assert len(exports)==1 and len(applications)==1 and len(commits)==1
    assert not (path/'tmp/owned.tmp').exists()
    assert c._preview_hashes(Path(result['evidence']['final_package']))==result['evidence']['final_files']
    assert result['evidence']['final_files']['music.wav']==run['evidence']['preview_files']['music.wav']
