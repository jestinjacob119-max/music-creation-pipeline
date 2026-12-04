"""Task2 synthetic engine/HTTP behavior, never native music or listening evidence."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from music_pipeline import coordinator as c
from music_pipeline.engines.instrumental import compile_score
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture, response
from test_plan_stage import PLAN
from test_specialist_contracts import DECISIONS


@pytest.fixture(autouse=True)
def owned(tmp_path, monkeypatch):
    monkeypatch.setattr(c, 'OUTPUT_ROOT', tmp_path)
    import http.client
    original = http.client.HTTPConnection.connect

    def connect(connection):
        assert connection.host == '127.0.0.1' and connection.port != 1234
        return original(connection)

    monkeypatch.setattr(http.client.HTTPConnection, 'connect', connect)


def replies():
    return [response(json.dumps(v)) for v in (CHOICE, PLAN, *DECISIONS.values())]


def controls(**updates):
    result = copy.deepcopy({k: v for k, v in DECISIONS.items() if k != 'review'})
    for stage, changes in updates.items():
        result[stage].update(changes)
    return result


def notes(score, ident):
    return next(t['notes'] for t in score['tracks'] if t['id'] == ident)


def test_combined_harmony_density_and_performance_changes_preserve_intent_clock():
    before = copy.deepcopy((BRIEF, CHOICE, PLAN))
    a = compile_score(BRIEF, CHOICE, plan=PLAN, controls=controls())
    b = compile_score(BRIEF, CHOICE, plan=PLAN, controls=controls(
        harmony={'chords':['Dm', 'G7', 'Cmaj7', 'Am'], 'change_every_bars':1, 'voicing':'open'},
        arrangement={'section_texture':['full']*4},
        performance={'section_velocity':[12]*4, 'timing':'quantized', 'gate':'detached'}))
    assert a['clock'] == b['clock']
    assert notes(a, 'lead') == notes(b, 'lead')
    assert a['harmony'] != b['harmony']
    assert notes(a, 'bass') != notes(b, 'bass')
    assert notes(a, 'harmony') != notes(b, 'harmony')
    assert a['tracks'][0]['performance'] != b['tracks'][0]['performance']
    for track in a['tracks']:
        for n in track['notes']:
            p = track['performance']['notes'][n['id']]
            assert 0 <= n['on'] + p['timing_ms']/1000 * a['clock']['tempo'][0][1]/60
            assert n['on'] + n['duration']*p['gate'] + p['timing_ms']/1000*a['clock']['tempo'][0][1]/60 <= a['clock']['bars']*4
    assert (BRIEF, CHOICE, PLAN) == before


@pytest.mark.parametrize('section', range(4))
def test_each_texture_changes_support_not_tune(section):
    scores = []
    for texture in ('thin', 'balanced', 'full'):
        textures = ['balanced']*4
        textures[section] = texture
        scores.append(compile_score(BRIEF, CHOICE, plan=PLAN, controls=controls(
            arrangement={'section_texture':textures})))
    name = ('opening','contrast','return','ending')[section]
    counts = [sum(n['phrase'] == name for t in s['tracks'][1:] for n in t['notes']) for s in scores]
    assert counts[0] < counts[1] < counts[2]
    assert all(notes(s, 'lead') == notes(scores[0], 'lead') for s in scores)


@pytest.mark.parametrize('handoff,section,owner', [('none','contrast','lead'),
    ('flute_contrast','contrast','flute'), ('viola_return','return','viola')])
def test_actual_orchestral_melodic_owner_and_paired_zones(handoff, section, owner):
    from music_pipeline.sounds import load_catalogue, note_supported
    brief = {**BRIEF, 'genre_or_tradition':'orchestral'}
    score = compile_score(brief, CHOICE, plan=PLAN, orchestration=True,
                          controls=controls(arrangement={'lead_handoff':handoff, 'section_texture':['thin']*4}))
    source = compile_score(brief, CHOICE, plan=PLAN)
    melody = [n for n in notes(score, owner) if n['phrase'] == section and n.get('melodic_owner')]
    assert [(n['on'],n['pitch']%12) for n in melody] == [(n['on'],n['pitch']%12) for n in notes(source,'lead') if n['phrase']==section]
    assert next(s for s in score['plan']['sections'] if s['section']==section)['leads'] == owner
    catalogue = load_catalogue()
    for t in score['tracks']:
        for n in t['notes']:
            assert t['range'][0] <= n['pitch'] <= t['range'][1]
            assert note_supported(catalogue,t['bank'],t['program'],n['pitch'],t['performance']['notes'][n['id']]['velocity'])


def test_ordinary_marked_order_and_unchanged_completed_resume(tmp_path):
    with local_http_fixture(replies()) as (endpoint, sent):
        run = c.new_run(BRIEF,tmp_path/'runs',stop_after='render',endpoint=endpoint,assisted=False)
        assert run['evidence']['specialist_workflow_version'] == 1
        assert len(sent) == 5
        assert run['evidence']['specialist_order'] == ['motif','plan','harmony','arrangement','performance']
        assert run['evidence']['specialist_controls'] == controls()
        path = Path(run['_path'])
        files = {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in path.rglob('*') if p.is_file()}
        again = c.resume(path,stop_after='render')
        assert again['revision'] == run['revision']
        assert len(sent) == 5
        assert all((p.read_bytes(),p.stat().st_mtime_ns)==v for p,v in files.items())
        with pytest.raises(ValueError,match='settings'):
            c.resume(path,stop_after='render',assisted=True)
        assert len(sent) == 5


def test_reserved_engine_missing_receipt_stays_stopped_instrumental_and_singing(tmp_path,monkeypatch):
    from music_pipeline.contracts import create_run
    def forbidden(*args,**kwargs):
        raise AssertionError('Reserved job must not invoke any renderer')
    monkeypatch.setattr(c,'render_choices',forbidden)
    from music_pipeline.engines import singing
    monkeypatch.setattr(singing,'render_singing',forbidden)
    for mode in ('instrumental','sung'):
        brief = BRIEF if mode=='instrumental' else {**BRIEF,'instrumental_vs_sung':'sung','vocal_type':'female','lyrics_language':'English'}
        root=tmp_path/mode;root.mkdir()
        path=create_run(root,brief)
        # Synthetic persisted reservation; no singing engine invoked.
        state=json.loads((path/'state.json').read_text())
        state['state']='RENDER';state['evidence'].update(active_job='engine-'+'a'*32,choice=CHOICE)
        (path/'state.json').write_text(json.dumps(state))
        with pytest.raises(ValueError,match='reserved|interrupted'):
            c.resume(path)
        assert load_run(path)['evidence']['active_job']=='engine-'+'a'*32
        assert not (path/('engine-'+'a'*32)).exists()


@pytest.mark.parametrize('stage_index', range(5))
@pytest.mark.parametrize('after_receipt',[False,True])
def test_reserve_before_network_and_interrupted_adoption(tmp_path,monkeypatch,stage_index,after_receipt):
    from music_pipeline import specialist_workflow as wf
    original=wf.invoke
    calls=[]

    def interrupt(stage,run,target,settings,inputs):
        persisted=load_run(Path(run['_path']))['evidence']['specialist_jobs'][stage]
        assert persisted['owner']==target.parent.name
        assert persisted['reservation']['settings']==settings
        calls.append(stage)
        if len(calls)==stage_index+1:
            if after_receipt:original(stage,run,target,settings,inputs)
            raise KeyboardInterrupt('synthetic interruption')
        return original(stage,run,target,settings,inputs)

    monkeypatch.setattr(wf,'invoke',interrupt)
    with local_http_fixture(replies()) as (endpoint,sent):
        with pytest.raises(KeyboardInterrupt):
            c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        path=next((tmp_path/'runs').glob('request-*/run-*'))
        run=load_run(path);jobs=copy.deepcopy(run['evidence']['specialist_jobs'])
        monkeypatch.setattr(wf,'invoke',original)
        if after_receipt:
            result=c.resume(path,stop_after='render')
            assert result['state']=='RENDER' and len(sent)==5
        else:
            with pytest.raises(ValueError,match='interrupted'):
                c.resume(path,stop_after='render')
            assert len(sent)==stage_index
            assert load_run(path)['evidence']['specialist_jobs']==jobs


@pytest.mark.parametrize('field,value',[('model','changed'),('endpoint','http://127.0.0.1:9/v1'),('assisted',False),('seed',7),('max_repairs',0)])
def test_frozen_settings_checked_even_terminal(tmp_path,field,value):
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        with pytest.raises(ValueError,match='settings'):
            c.resume(Path(run['_path']),stop_after='render',**{field:value})
        assert len(sent)==5


@pytest.mark.parametrize('kind',['owner','stage','settings','dependency','decision','receipt','attempt','choice','plan','source'])
def test_completed_tampering_stops_without_calls(tmp_path,kind,monkeypatch):
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        path=Path(run['_path']);job=run['evidence']['specialist_jobs']['harmony']
        if kind=='owner':job['owner']='specialist-harmony-'+'b'*32
        elif kind=='stage':job['reservation']['stage']='review'
        elif kind=='settings':job['reservation']['settings']['seed']=1
        elif kind=='dependency':job['reservation']['dependencies']['brief_sha256']='0'*64
        elif kind=='decision':run['evidence']['specialist_controls']['harmony']['voicing']='open'
        elif kind in ('receipt','attempt'):
            target=path/job['owner']/('model-receipt.json' if kind=='receipt' else 'attempt-1.json')
            target.write_bytes(target.read_bytes()+b'\n')
        elif kind=='choice':run['evidence']['choice']['development']='augment'
        elif kind=='plan':run['evidence']['bounded_plan']['ending']='held_release'
        else:
            from music_pipeline import specialist_workflow as wf
            original=wf.source_identity
            monkeypatch.setattr(wf,'source_identity',lambda *a,**k:{**original(*a,**k),'changed':'0'*64})
        save_run(run)
        with pytest.raises((ValueError,OSError)):
            c.resume(path,stop_after='render')
        assert len(sent)==5


def synthetic_engine(monkeypatch):
    """Writes a declared synthetic silent PCM WAV, then real ffprobe/ffmpeg verify it."""
    import wave
    from music_pipeline.engines.instrumental import CANONICAL_CONFIG
    assert CANONICAL_CONFIG.is_file()

    def render(brief,choice,workdir,**kwargs):
        workdir.mkdir()
        score=compile_score(brief,choice,**kwargs)
        (workdir/'score.json').write_text(json.dumps(score))
        duration=score['clock']['bars']*240/score['clock']['tempo'][0][1]+2
        wav=workdir/'synthetic-silence.wav'
        with wave.open(str(wav),'wb') as f:
            f.setnchannels(2);f.setsampwidth(3);f.setframerate(48000)
            f.writeframes(b'\0'*int(duration*48000)*6)
        receipt={'status':'TECHNICAL_PASS_AUDITION_PENDING','fixture_not_native_audio':True,
                 'wav':str(wav),'score':str(workdir/'score.json'),'planned_duration_seconds':duration,
                 'audio':{'duration':duration,'sample_rate':48000,'channels':2,'codec':'pcm_s24le','decoded':True,
                          'sha256':hashlib.sha256(wav.read_bytes()).hexdigest()},'audition_approved':False}
        (workdir/'receipt.json').write_text(json.dumps(receipt))
        return receipt

    monkeypatch.setattr(c,'render_choices',render)


def test_review_real_verified_facts_checklist_package_resume_revision(tmp_path,monkeypatch):
    from music_pipeline.listening import prepare_review
    synthetic_engine(monkeypatch)
    review={**DECISIONS['review'],'recommendation':'revision_suggested'}
    with local_http_fixture([*replies()[:5],response(json.dumps(review)),*replies()[1:]]) as (endpoint,sent):
        first=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint)
        path=Path(first['_path'])
        assert first['state']=='AUDITION_PENDING' and len(sent)==6
        wire=json.loads(sent[-1]['messages'][1]['content'])
        facts=wire['observations']
        assert facts['independently_verified'] is True
        assert facts['audio_sha256']==first['evidence']['preview_files']['music.wav']
        assert facts['score_sha256']==hashlib.sha256(Path(c._load_receipt(path,first)['score']).read_bytes()).hexdigest()
        assert facts['note_count']>0
        package=Path(first['evidence']['preview'])
        assert set(p.name for p in package.iterdir())=={'music.wav','Description.md','Tags.md','production.json'}
        assert 170<=len((package/'Description.md').read_text().split())<=190
        assert ',' in (package/'Tags.md').read_text()
        before={p:(p.read_bytes(),p.stat().st_mtime_ns) for p in path.rglob('*') if p.is_file()}
        assert c.resume(path)['revision']==first['revision'] and len(sent)==6
        assert all((p.read_bytes(),p.stat().st_mtime_ns)==v for p,v in before.items())
        packet=prepare_review(path,tmp_path/'listening')
        saved=json.loads(Path(packet['packet_path']).read_text())
        assert saved['machine_review']['recommendation']=='revision_suggested'
        assert [r['focus'] for r in saved['machine_checklist']]==review['focus']
        assert saved['audition_approved'] is False
        revised=c.revise_run(path,reason='Synthetic motif revision, no approval',choices={**CHOICE,'motif':[62,65,69,71,69,67,64,62]})
        assert revised['evidence']['prior_takes'][0]['specialist_jobs']==first['evidence']['specialist_jobs']
        second=c.resume(path)
        assert second['state']=='AUDITION_PENDING' and len(sent)==11
        assert all((p.read_bytes(),p.stat().st_mtime_ns)==v for p,v in before.items() if p.name not in ('state.json',))
        assert second['evidence']['specialist_jobs']['plan']['owner']!=first['evidence']['specialist_jobs']['plan']['owner']
        assert second['evidence']['audition_approved'] is False


def test_supplied_bypass_cannot_erase_reservation_or_model_origin(tmp_path):
    with local_http_fixture(replies()) as (endpoint,sent):
        supplied=c.new_run(BRIEF,tmp_path/'supplied',choices=CHOICE,stop_after='render')
        assert supplied['evidence']['specialist_mode']=='supplied_offline_bypass_native_qualification'
        assert not supplied['evidence'].get('specialist_jobs')
        native=c.new_run(BRIEF,tmp_path/'native',stop_after='render',endpoint=endpoint)
        origin=copy.deepcopy(native['evidence']['choice_origin'])
        again=c.resume(Path(native['_path']),choices=CHOICE,stop_after='render')
        assert again['evidence']['choice_origin']==origin and again['evidence']['specialist_mode']=='native'
        assert len(sent)==5


def test_cli_unassisted_and_unspecified_resume(tmp_path,capsys):
    from music_pipeline.cli import main
    brief=tmp_path/'brief.json';brief.write_text(json.dumps(BRIEF))
    with local_http_fixture(replies()) as (endpoint,sent):
        assert main(['new','--brief',str(brief),'--root',str(tmp_path/'runs'),'--stop-after','render','--endpoint',endpoint,'--unassisted'])==0
        result=json.loads(capsys.readouterr().out)
        assert main(['resume','--run',result['_path'],'--stop-after','render'])==0
        assert json.loads(capsys.readouterr().out)['evidence']['workflow_settings']['assisted'] is False
        assert len(sent)==5 and all('stage_instruction' not in json.loads(p['messages'][1]['content']) or json.loads(p['messages'][1]['content'])['stage_instruction'] is None for p in sent)


@pytest.mark.parametrize('kind',['deleted_job','deleted_decision','reordered','mode','missing_workflow_marker'])
def test_inventory_and_missing_completed_output_fail_closed(tmp_path,kind):
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        if kind=='deleted_job':del run['evidence']['specialist_jobs']['performance']
        elif kind=='deleted_decision':del run['evidence']['specialist_controls']['harmony']
        elif kind=='reordered':run['evidence']['specialist_order'].reverse()
        elif kind=='mode':run['evidence']['specialist_mode']='native_revision_explicit_choice'
        else:del run['evidence']['specialist_workflow_version']
        save_run(run)
        with pytest.raises(ValueError):c.resume(Path(run['_path']),stop_after='render')
        assert len(sent)==5


def test_motif_interrupted_receipt_supplied_match_retains_model_origin(tmp_path,monkeypatch):
    from music_pipeline import specialist_workflow as wf
    original=wf.invoke
    def interrupt(stage,run,target,settings,inputs):
        result=original(stage,run,target,settings,inputs)
        if stage=='motif':raise KeyboardInterrupt('synthetic complete receipt interruption')
        return result
    monkeypatch.setattr(wf,'invoke',interrupt)
    with local_http_fixture(replies()) as (endpoint,sent):
        with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        path=next((tmp_path/'runs').glob('request-*/run-*'))
        monkeypatch.setattr(wf,'invoke',original)
        run=c.resume(path,choices=CHOICE,stop_after='render')
        assert run['evidence']['specialist_mode']=='native'
        assert 'model_receipt' in run['evidence']['choice_origin']
        assert len(sent)==5


def test_paired_zone_resolution_uses_key_conditioned_velocity(tmp_path,monkeypatch):
    from music_pipeline import sounds
    real=sounds.load_catalogue()
    catalogue=copy.deepcopy(real)
    for row in catalogue['presets']:
        row['sample_zones']=[{'keys':[0,65],'velocities':[20,40]},{'keys':[66,127],'velocities':[90,100]}]
    monkeypatch.setattr(sounds,'load_catalogue',lambda:catalogue)
    score=compile_score(BRIEF,CHOICE,plan=PLAN,controls=controls())
    resolutions=score['specialist_resolutions']['paired_zone_velocity']
    assert resolutions
    for t in score['tracks']:
        for n in t['notes']:
            assert sounds.note_supported(catalogue,t['bank'],t['program'],n['pitch'],t['performance']['notes'][n['id']]['velocity'])


def test_preferences_keep_original_motif_and_bind_effective_choice(tmp_path,monkeypatch):
    from music_pipeline import learning
    for decision,value in (('rhythm_id','syncopated'),('development','augment')):
        learning.record_feedback(tmp_path/'Feedback',{'source':'technical',
            'by':'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER', 'genre_or_tradition':'folk',
            'decision':decision,'value':value,'approved':True,
            'reason':'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'})
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        e=run['evidence']
        assert e['motif_original_choice']==CHOICE
        assert e['choice']['rhythm_id']=='syncopated'
        assert e['choice_origin']['base_choice_sha256']==c._data_digest(CHOICE)
        assert e['choice_origin']['effective_choice_sha256']==c._data_digest(e['choice'])
        assert json.loads(sent[1]['messages'][1]['content'])['prior_choice']==e['choice']


@pytest.mark.parametrize('stage',('motif','plan','harmony','arrangement','performance','review'))
def test_failed_stage_budget_and_settings_never_reroll(tmp_path,monkeypatch,stage):
    from music_pipeline.engines.local_llm import ModelDecisionError
    synthetic_engine(monkeypatch)
    index=('motif','plan','harmony','arrangement','performance','review').index(stage)
    with local_http_fixture([*replies()[:index],response('{}')]) as (endpoint,sent):
        with pytest.raises(ModelDecisionError):c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint)
        count=len(sent)
        assert count==index+3
        path=next((tmp_path/'runs').glob('request-*/run-*'))
        for options in ({},{'assisted':False},{'choices':CHOICE}):
            with pytest.raises(ValueError):c.resume(path,**options)
            assert len(sent)==count


def test_machine_checklist_tampering_rejected_by_real_packet_consumer(tmp_path,monkeypatch):
    from music_pipeline.listening import prepare_review
    synthetic_engine(monkeypatch)
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint)
        run['evidence']['machine_checklist'][0]['recommendation']='audition'
        run['evidence']['machine_checklist'][0]['status']='APPROVED'
        save_run(run)
        with pytest.raises(ValueError):prepare_review(Path(run['_path']),tmp_path/'review')
        assert len(sent)==6


@pytest.mark.parametrize('after_receipt',[False,True])
def test_review_interruption_and_technical_failure_precede_model(tmp_path,monkeypatch,after_receipt):
    from music_pipeline import specialist_workflow as wf
    synthetic_engine(monkeypatch)
    original=wf.invoke
    def interrupt(stage,run,target,settings,inputs):
        if stage=='review':
            assert inputs['observations']['independently_verified'] is True
            if after_receipt:original(stage,run,target,settings,inputs)
            raise KeyboardInterrupt('synthetic review interruption')
        return original(stage,run,target,settings,inputs)
    monkeypatch.setattr(wf,'invoke',interrupt)
    with local_http_fixture(replies()) as (endpoint,sent):
        with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint)
        path=next((tmp_path/'runs').glob('request-*/run-*'))
        assert load_run(path)['state']=='TECHNICAL_REVIEW'
        monkeypatch.setattr(wf,'invoke',original)
        if after_receipt:
            run=c.resume(path)
            assert run['state']=='AUDITION_PENDING' and len(sent)==6
        else:
            with pytest.raises(ValueError,match='interrupted'):c.resume(path)
            assert len(sent)==5


def test_actual_manual_bytes_change_stops_completed_resume(tmp_path,monkeypatch):
    import shutil
    from music_pipeline import specialist_workflow as wf
    snapshot=tmp_path/'source-snapshot'
    for folder in ('instructions','knowledge'):
        shutil.copytree(wf.ROOT/folder,snapshot/folder)
    for name in ('docs/skill-integration.json','docs/discovery/skill-inventory.json'):
        dest=snapshot/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(wf.ROOT/name,dest)
    monkeypatch.setattr(wf,'ROOT',snapshot)
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        manual=snapshot/'instructions/stages/harmony.md'
        manual.write_bytes(manual.read_bytes()+b'\n')
        with pytest.raises(ValueError,match='source'):c.resume(Path(run['_path']),stop_after='render')
        assert len(sent)==5


def test_receipt_only_adoption_checks_actual_locked_wire(tmp_path,monkeypatch):
    from music_pipeline import specialist_workflow as wf
    original=wf.invoke
    def interrupt(stage,run,target,settings,inputs):
        report=original(stage,run,target,settings,inputs)
        if stage=='harmony':
            attempt=report['attempts'][0]
            user=json.loads(attempt['request']['messages'][1]['content'])
            user['locked_brief']['emotion']='tampered actual wire'
            attempt['request']['messages'][1]['content']=json.dumps(user)
            (target.parent/'attempt-1.json').write_text(json.dumps(attempt))
            target.write_text(json.dumps(report))
            raise KeyboardInterrupt('synthetic receipt-only corruption')
        return report
    monkeypatch.setattr(wf,'invoke',interrupt)
    with local_http_fixture(replies()) as (endpoint,sent):
        with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint,stop_after='render')
        path=next((tmp_path/'runs').glob('request-*/run-*'))
        with pytest.raises(ValueError,match='wire'):c.resume(path,stop_after='render')
        assert len(sent)==3


@pytest.mark.parametrize('genre,handoff',[('folk','none'),('jazz','none'),('electronic','none'),
    ('orchestral','none'),('orchestral','flute_contrast'),('orchestral','viola_return')])
def test_installed_midi_math_consumes_final_notes_without_audio(genre,handoff,monkeypatch):
    import importlib
    from music_pipeline.engines.instrumental import STUDIO
    monkeypatch.syspath_prepend(str(STUDIO.parent))
    model=importlib.import_module('musiclib.model')
    brief={**BRIEF,'genre_or_tradition':genre}
    variants=[]
    for timing,gate,velocity in [('quantized','detached',-12),('phrase_breathe','connected',12)]:
        score=compile_score(brief,CHOICE,plan=PLAN,orchestration=genre=='orchestral',controls=controls(
            arrangement={'lead_handoff':handoff,'section_texture':['full']*4},
            performance={'timing':timing,'gate':gate,'section_velocity':[velocity]*4}))
        model.validate(score)  # Pure installed schema/clock/MIDI math; no rendering/model/audio.
        clock=model.Clock(score)
        performed={t['id']:model.performed(t,clock) for t in score['tracks']}
        variants.append(performed)
        for events in performed.values():
            assert all(0<=n['tick']<n['end_tick']<=clock.total_beats*model.TPQ for n in events)
        for track in score['tracks']:
            written={n['id']:n for n in track['notes']}
            for event in performed[track['id']]:
                note=written[event['id']]
                end=next((s['start_bar']+s['bars'])*4*model.TPQ for s in score['sections'] if s['id']==note['phrase'])
                assert event['end_tick']<=end
                if timing=='quantized':assert event['tick']==round(note['on']*model.TPQ)
    assert variants[0]!=variants[1]
    owner='viola' if handoff=='viola_return' else 'lead'
    assert any(a['velocity']!=b['velocity'] and a['end_tick']!=b['end_tick'] for a,b in zip(variants[0][owner],variants[1][owner]))
    assert any(a['tick']!=b['tick'] for a,b in zip(variants[0][owner],variants[1][owner]))


def test_independent_technical_rejection_never_calls_review_or_rerenders(tmp_path,monkeypatch):
    import subprocess
    synthetic_engine(monkeypatch)
    original=c.render_choices
    calls=[]
    def corrupt(*args,**kwargs):
        receipt=original(*args,**kwargs)
        calls.append(receipt)
        Path(receipt['wav']).write_bytes(b'Explicitly synthetic corrupt WAV fixture')
        return receipt
    monkeypatch.setattr(c,'render_choices',corrupt)
    with local_http_fixture(replies()) as (endpoint,sent):
        with pytest.raises(subprocess.CalledProcessError):c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint)
        path=next((tmp_path/'runs').glob('request-*/run-*'))
        reserved=load_run(path)['evidence']['active_job']
        with pytest.raises(subprocess.CalledProcessError):c.resume(path)
        assert len(sent)==5 and len(calls)==1
        assert load_run(path)['evidence']['active_job']==reserved
        assert 'review' not in load_run(path)['evidence']['specialist_jobs']


def test_terminal_missing_checklist_fails_closed(tmp_path,monkeypatch):
    synthetic_engine(monkeypatch)
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(BRIEF,tmp_path/'runs',endpoint=endpoint)
        del run['evidence']['machine_checklist']
        save_run(run)
        with pytest.raises(ValueError):c.resume(Path(run['_path']))
        assert len(sent)==6
