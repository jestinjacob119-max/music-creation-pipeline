"""Resumable local orchestration; technical readiness never means human approval."""
from pathlib import Path
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import types
import uuid
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    OUTPUT_ROOT: Path


class _ProjectionOptions(TypedDict, total=False):
    orchestration: bool
    controls: dict
from .contracts import (
    RunState,
    create_run,
    duration_matches,
    normalize_lyric_language,
    require_current_brief,
    transition,
    validate_brief,
)
from .state import load_run,save_run
from .knowledge import build_context
from .delivery import _open_directory,export_piece
from .engines.instrumental import compile_score,validate_choice,render_choices
from .engines.local_llm import request_choice
from .owned_records import data_digest as _data_digest, read_record, strict_json
from .runtime import get_runtime


class _CoordinatorModule(types.ModuleType):
    @property
    def OUTPUT_ROOT(self) -> Path:
        override = self.__dict__.get('_output_root_override')
        return override if override is not None else get_runtime().output_root

    @OUTPUT_ROOT.setter
    def OUTPUT_ROOT(self, value: Path) -> None:
        try:
            default = get_runtime().output_root
        except ValueError:
            default = None
        self.__dict__['_output_root_override'] = None if value == default else value


sys.modules[__name__].__class__ = _CoordinatorModule


def __getattr__(name: str) -> Path:
    if name == 'OUTPUT_ROOT':
        return get_runtime().output_root
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def _output_root() -> Path:
    override = globals().get('_output_root_override')
    return override if override is not None else get_runtime().output_root


def _owned(path):
    root=_output_root()
    path=Path(path).absolute()
    if '..' in path.parts or not path.is_relative_to(root) or path==root:
        raise ValueError('Run paths must stay inside Music-Work without traversal')
    return path


def _mkdir(path):
    root=_output_root()
    fd=_open_directory(root)
    try:
        for part in path.relative_to(root).parts:
            try:os.mkdir(part,0o700,dir_fd=fd)
            except FileExistsError:pass
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=child
    finally:os.close(fd)


@contextmanager
def _lease(path):
    directory=_open_directory(path)
    try:
        try:fd=os.open('.pipeline.lock',os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
        except FileExistsError:fd=os.open('.pipeline.lock',os.O_RDWR|os.O_NOFOLLOW,dir_fd=directory)
        try:
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError as exc:raise ValueError('Another coordinator owns this active run') from exc
            yield
        finally:os.close(fd)
    finally:os.close(directory)


def metadata_for(brief,receipt):
    mode=brief['instrumental_vs_sung']
    if mode=='instrumental':
        route='Validated bounded musical choices were compiled into an editable score and rendered through the configured sampled or synthesized instruments.'
    else:
        lang_info=normalize_lyric_language(brief.get('lyrics_language'))
        language_label=lang_info[1] if lang_info is not None else 'supplied'
        route=f'Original {language_label} lyrics conditioned a native local full-audio singing model; exact note alignment is unsupported and automatic word discrepancies remain explicit.'
    genre_text=' '.join(brief['genre_or_tradition'].split())
    description=DESCRIPTION.format(genre=genre_text,mode=mode,duration=receipt['audio']['duration'],rate=receipt['audio']['sample_rate'],route=route)
    if len(description.split())>182:
        description=DESCRIPTION.format(genre='specified tradition',mode=mode,duration=receipt['audio']['duration'],rate=receipt['audio']['sample_rate'],route=route)
    if not 170<=len(description.split())<=190:raise ValueError('Generated description exceeds its explicit word contract')
    genre=brief['genre_or_tradition'].strip()
    base_tags=[mode,'local generation','research','audition pending']
    reserved={t.casefold() for t in base_tags}|{
        'approval recorded','royalty-free','copyright-free','public domain',
        'commercially cleared','human-made','guaranteed original',
    }
    genre_tag='genre blend' if ',' in genre else genre
    tags=base_tags if genre_tag.casefold() in reserved else [genre_tag,*base_tags]
    return description,tags


def verify_render(receipt,brief,run_path,*,require_metadata_match=False):
    """Return only independently probed/decoded facts, never receipt format claims.

    Adoption of an interrupted engine job additionally requires every declared
    audio metadata field to agree; a complete receipt is not itself verification.
    """
    wav=Path(receipt['wav']).absolute()
    if '..' in wav.parts or not wav.is_relative_to(run_path) or wav.is_symlink():
        raise ValueError('Render receipt points outside its run')
    fd=_open_directory(wav.parent);os.close(fd)
    from .engines import instrumental as _inst
    config_raw,_=read_record(_inst._runtime_setting('CANONICAL_CONFIG','renderer_config'),262144)
    config=strict_json(config_raw)
    ffmpeg=config['ffmpeg']['path'];ffprobe=str(Path(ffmpeg).with_name('ffprobe'))
    details=json.loads(subprocess.run([ffprobe,'-v','error','-show_format','-show_streams','-of','json',str(wav)],check=True,capture_output=True,text=True,timeout=60).stdout)
    audio=[row for row in details['streams'] if row['codec_type']=='audio']
    if len(audio)!=1 or audio[0]['channels']!=2 or audio[0]['sample_rate']!='48000' or not duration_matches(brief,float(details['format']['duration'])):
        raise ValueError('Actual render differs from frozen format/duration')
    if brief['instrumental_vs_sung']=='instrumental':
        from .versions import _read
        score=strict_json(_read(Path(receipt['score'])))
        clock=score['clock']
        planned=clock['bars']*240/clock['tempo'][0][1]+clock['tail_seconds']
        if audio[0]['codec_name']!='pcm_s24le' or abs(float(details['format']['duration'])-planned)>.01:
            raise ValueError('Actual instrumental render differs from score clock/codec contract')
    if 'planned_duration_seconds' in receipt:
        planned = receipt['planned_duration_seconds']
        if not duration_matches(brief,planned) or abs(float(details['format']['duration'])-planned) > .01:
            raise ValueError('Actual render differs from the planned engine clock')
    subprocess.run([ffmpeg,'-v','error','-nostdin','-i',str(wav),'-f','null','-'],check=True,capture_output=True,timeout=180)
    wav_dir=_open_directory(wav.parent)
    try:
        wav_fd=os.open(wav.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=wav_dir)
        with os.fdopen(wav_fd,'rb') as wav_stream:
            wav_stat=os.fstat(wav_stream.fileno())
            if not stat.S_ISREG(wav_stat.st_mode):
                raise ValueError('Render WAV must be a regular file')
            checksum=hashlib.file_digest(wav_stream,'sha256').hexdigest()
            wav_bytes=wav_stat.st_size
    finally:
        os.close(wav_dir)
    if checksum!=receipt['audio']['sha256']:
        raise ValueError('Render changed after engine verification')
    if receipt.get('status')!='TECHNICAL_PASS_AUDITION_PENDING' or receipt['audio'].get('decoded') is not True:
        raise ValueError('Engine technical evidence is incomplete')
    facts={'duration':float(details['format']['duration']),'sample_rate':int(audio[0]['sample_rate']),
           'channels':audio[0]['channels'],'codec':audio[0]['codec_name'],
           'decoded':True,'sha256':checksum,'bytes':wav_bytes}
    if require_metadata_match:
        for key in ('duration','sample_rate','channels','codec','bytes'):
            if key in receipt['audio'] and _data_digest(receipt['audio'][key])!=_data_digest(facts[key]):
                # JSON int/float duration representations are semantically equal,
                # but format fields must remain exact integer/string identities.
                if key!='duration' or type(receipt['audio'][key]) not in (int,float) or receipt['audio'][key]!=facts[key]:
                    raise ValueError('Engine audio metadata differs from independent verification: '+key)
    return facts


def _validate_runtime(run):
    """Compare current trusted settings, never adopt paths from a run record."""
    runtime=get_runtime()
    recorded=run['evidence'].get('trusted_runtime')
    if 'trusted_runtime' not in run['evidence']:
        if runtime.configured:
            raise ValueError('Historical run cannot adopt an operator runtime override')
    elif json.dumps(recorded,sort_keys=True,allow_nan=False)!=json.dumps(runtime.identity(),sort_keys=True,allow_nan=False):
        raise ValueError('Trusted runtime identity changed; no dependent reservation or call')
    if runtime.configured and run['brief']['instrumental_vs_sung']!='instrumental':
        raise ValueError('Portable singing is not qualified')


def _capability_probe(brief, choices, projection_options):
    base = {'title': 'capability probe only', 'tempo_hint': 96, 'motif': [60] * 8, 'chords': ['C'] * 4,
            'rhythm_id': 'spacious_quarters', 'development': 'fragment', 'source_ids': []}
    if choices is not None:
        compile_score(brief, {**base, 'tempo_hint': choices['tempo_hint']}, **projection_options)
        return
    if brief.get('schema_version') != 2 or '_user_locked_tempo' in brief:
        compile_score(brief, base, **projection_options)
        return
    candidates = [96, 120, 80, *range(30, 241)]
    low, high = brief['duration_range']
    mid = (low + high) / 2 - 2.0
    if mid > 0:
        for bars in range(4, 513):
            if bars < 16 or bars % 4 == 0:
                bpm = bars * 240 / mid
                if 30 <= bpm <= 240:
                    candidates.append(bpm)
    last_error = None
    for bpm in candidates:
        try:
            compile_score(brief, {**base, 'tempo_hint': bpm}, **projection_options)
            return
        except ValueError as exc:
            if 'No complete musical phrase' not in str(exc):
                raise
            last_error = exc
    assert last_error is not None
    raise last_error


def new_run(brief,root=None,*,stop_after='audition',**options):
    if stop_after=='plan' and options.get('choices') is not None:
        raise ValueError('Choices cannot be supplied when stopping at PLAN before CANDIDATES')
    brief=require_current_brief(brief)
    runtime=get_runtime()
    if runtime.configured and brief['instrumental_vs_sung']!='instrumental':
        raise ValueError('Portable singing is not qualified')
    if root is None:
        root=_output_root()/'Runs'
    root=_owned(root);_mkdir(root)
    request_root=root/("request-"+uuid.uuid4().hex)
    _mkdir(request_root)
    path=create_run(request_root,validate_brief(brief))
    run=load_run(path)
    run['evidence']['trusted_runtime']=runtime.identity()
    run['evidence']['plan_stage_version']=1
    if (brief['instrumental_vs_sung']=='instrumental' and brief['genre_or_tradition'] in {'folk','orchestral','jazz','electronic'}
            and brief.get('_user_locked_tuning','12TET')=='12TET' and brief.get('_user_locked_meter',[4,4])==[4,4]):
        run['evidence']['specialist_workflow_version']=1
        run['evidence']['specialist_mode']='native'
    if brief['instrumental_vs_sung']=='instrumental' and brief['genre_or_tradition']=='orchestral':
        run['evidence']['orchestration_version']=1
    from .run_policy import initialize
    initialize(run,preferences=run['evidence'].get('specialist_workflow_version')==1)
    if brief['instrumental_vs_sung']=='instrumental':
        from .finite_comparison import initialize as initialize_comparison
        initialize_comparison(run)
    save_run(run)
    return resume(path,stop_after=stop_after,**options)


def resume(path,*,stop_after='audition',choices=None,lyrics=None,assisted=None,endpoint=None,model=None,seed=None,max_repairs=None):
    run=_resume_locked(path,stop_after=stop_after,choices=choices,lyrics=lyrics,assisted=assisted,
                       endpoint=endpoint,model=model,seed=seed,max_repairs=max_repairs)
    if run['state'] in {'DELIVERED','CLEANED'} and run['evidence'].get('cleanup_lifecycle_version')==1:
        from .cleanup import finish_delivery
        return finish_delivery(path)  # The orchestration lease is released first.
    return run


def _resume_locked(path,*,stop_after='audition',choices=None,lyrics=None,assisted=None,endpoint=None,model=None,seed=None,max_repairs=None):
    if stop_after not in {'plan','render','audition'}:raise ValueError('Unsupported stop_after checkpoint')
    path=_owned(path)
    with _lease(path):
        run=load_run(path);brief=run['brief']
        _validate_runtime(run)
        from . import finite_comparison
        finite_comparison.validate_snapshot(run)
        from .learning import validate_snapshot,freeze_preferences
        saved_snapshot=validate_snapshot(run)  # Before any workflow adoption or mutation.
        if (choices is not None and saved_snapshot is not None and saved_snapshot['mode']=='selected' and
                'choice' not in run['evidence'] and not run['evidence'].get('specialist_jobs') and
                not run['evidence'].get('motif_job')):
            raise ValueError('Frozen native preference checkpoint cannot become an explicit choice; start a new run')
        from . import specialist_workflow as workflow
        workflow_marker=run['evidence'].get('specialist_workflow_version')
        if workflow_marker is not None and (type(workflow_marker) is not int or workflow_marker!=1 or
                brief['instrumental_vs_sung']!='instrumental' or brief['genre_or_tradition'] not in {'folk','orchestral','jazz','electronic'}):
            raise ValueError('Unsupported specialist workflow version or route')
        if workflow_marker is None and any(k in run['evidence'] for k in ('specialist_jobs','specialist_mode','workflow_settings')):
            raise ValueError('Specialist workflow marker missing from recorded workflow')
        if workflow_marker==1:
            mode=run['evidence'].get('specialist_mode')
            if mode not in {'native','native_revision_explicit_choice','supplied_offline_bypass_native_qualification'}:
                raise ValueError('Invalid recorded specialist mode')
            if mode=='supplied_offline_bypass_native_qualification' and run['evidence'].get('specialist_jobs'):
                raise ValueError('Supplied mode cannot erase reserved model jobs')
            settings=workflow.settings_for(run,assisted=assisted,endpoint=endpoint,model=model,seed=seed,max_repairs=max_repairs)
            assisted,endpoint,model=(settings[k] for k in ('assisted','endpoint','model'))
            workflow.validate_existing(run)
        else:
            if seed is not None or max_repairs is not None:
                raise ValueError('Historical unmarked runs do not support seed/repair overrides; no reservation made')
            recorded=run['evidence'].get('motif_settings',{})
            assisted=recorded.get('assisted',True) if assisted is None else assisted
            endpoint=recorded.get('endpoint',workflow.DEFAULTS['endpoint']) if endpoint is None else endpoint
            model=recorded.get('model',workflow.DEFAULTS['model']) if model is None else model
            if recorded and _motif_settings(assisted=assisted,endpoint=endpoint,model=model)!=recorded:
                raise ValueError('Frozen motif settings changed; no implicit inference')
        marker=run['evidence'].get('orchestration_version')
        if marker is not None and (type(marker) is not int or marker!=1 or brief['genre_or_tradition']!='orchestral' or brief['instrumental_vs_sung']!='instrumental'):
            raise ValueError('Unsupported recorded orchestration version or route')
        projection_options: _ProjectionOptions={'orchestration':True} if marker==1 else {}
        if workflow_marker!=1:
            if 'bounded_plan' in run['evidence']:_load_bounded_plan(path,run)
            if 'motif_receipt_sha256' in run['evidence']:_load_motif(path,run)
        if run['evidence'].get('specialist_controls'):
            projection_options['controls']=run['evidence']['specialist_controls']
        if choices is not None:
            if stop_after=='plan' and RunState[run['state']] in {RunState.NEEDS_BRIEF,RunState.CAPABILITY_CHECK,RunState.RESEARCH,RunState.PLAN}:
                raise ValueError('Choices cannot be supplied when stopping at PLAN before CANDIDATES')
            choices=validate_choice(choices)
            if 'choice' in run['evidence'] and choices!=run['evidence']['choice']:
                raise ValueError('Frozen choices changed; request an explicit revision')
        if lyrics is not None and 'lyrics' in run['evidence'] and lyrics!=run['evidence']['lyrics']:
            raise ValueError('Frozen lyrics changed; request an explicit revision')
        try:
            while True:
                _validate_runtime(run)
                state=RunState[run['state']]
                if stop_after=='plan' and state==RunState.PLAN:return run
                if stop_after=='render' and state==RunState.RENDER:return run
                if state in {RunState.AUDITION_PENDING,RunState.DELIVERED,RunState.CLEANED}:
                    if run['evidence'].get('preview_files'):
                        _verify_preview(path,run['evidence']['preview_files'],take_index=run['evidence'].get('take_index',1))
                    if state in {RunState.DELIVERED,RunState.CLEANED}:
                        final=Path(run['evidence'].get('final_package',''))
                        expected=run['evidence'].get('final_files')
                        if final.parent!=path or not re.fullmatch(r'delivery-[0-9a-f]{32}',final.name) or not expected:
                            raise ValueError('Missing canonical final package evidence')
                        if _preview_hashes(final)!=expected:raise ValueError('Verified final package changed')
                    return run
                if state==RunState.BLOCKED:return run
                if state==RunState.NEEDS_BRIEF:
                    run=transition(run,state,RunState.CAPABILITY_CHECK,{})
                elif state==RunState.CAPABILITY_CHECK:
                    if brief['instrumental_vs_sung']=='instrumental':
                        _capability_probe(brief,choices,projection_options)
                    else:
                        from .engines.singing import build_singing_request
                        build_singing_request(brief,lyrics or run['evidence'].get('lyrics',''))
                    run=transition(run,state,RunState.RESEARCH,{'local_only':True})
                elif state==RunState.RESEARCH:
                    style=brief['genre_or_tradition']
                    if brief['instrumental_vs_sung']!='instrumental':
                        from .knowledge import load_inventory
                        if style not in load_inventory()['styles']:
                            style='general'
                    packet=build_context('plan',style,max_chars=3600,max_bytes=3600,max_cards=3)
                    run=transition(run,state,RunState.PLAN,{'research_context':packet})
                elif state==RunState.PLAN:
                    run=transition(run,state,RunState.CANDIDATES,{'form_intent':'opening, contrast, developed return, ending'})
                elif state==RunState.CANDIDATES:
                    if brief['instrumental_vs_sung']=='instrumental':
                        if choices is None:
                            if workflow_marker==1 and run['evidence']['specialist_mode']=='supplied_offline_bypass_native_qualification':
                                raise ValueError('Supplied offline mode requires its explicit choice; no inference')
                        elif workflow_marker==1 and not run['evidence'].get('specialist_jobs') and not run['evidence'].get('motif_job') and run['evidence'].get('specialist_mode')=='native':
                            run['evidence']['specialist_mode']='supplied_offline_bypass_native_qualification'
                            save_run(run)
                        snapshot=freeze_preferences(run,explicit=choices is not None)
                        finite_comparison.freeze(run)
                        if workflow_marker==1 and 'motif' in run['evidence'].get('specialist_jobs',{}) and choices is not None:
                            original=workflow.ensure(run,'motif')['choice']
                            if choices!=original:
                                raise ValueError('Supplied choices cannot replace a reserved model decision')
                            choices=None  # retain native origin even after receipt-only interruption
                        if choices is None:
                            report=_ensure_motif(path,run,assisted=assisted,endpoint=endpoint,model=model)
                            choices=report['choice'];origin={'model_receipt':str(_motif_receipt_path(path,run))}
                            if snapshot is not None:
                                from .learning import apply_preferences
                                choices=apply_preferences(choices,snapshot['selection'])
                                origin.update(preference_snapshot_sha256=run['evidence']['preference_snapshot']['sha256'],
                                              preference_application='applied')
                            if workflow_marker==1:
                                origin['base_choice_sha256']=_data_digest(report['choice'])
                                origin['effective_choice_sha256']=_data_digest(choices)
                        else:
                            origin={'source':'explicit supplied validated choices; not a model claim'}
                            if snapshot is not None:
                                origin.update(preference_snapshot_sha256=run['evidence']['preference_snapshot']['sha256'],
                                              preference_application='disabled_explicit_choice')
                        from .novelty import motif_similarity
                        from .engines.instrumental import RHYTHMS
                        if run['evidence'].get('comparison_version')==1:
                            novelty=finite_comparison.evaluate(run,choices)
                        else:
                            # Historical unmarked runs retain their recorded algorithm.
                            corpus_file=Path(__file__).resolve().parents[1]/'knowledge/novelty-corpus.json'
                            collection=json.loads(corpus_file.read_text()) if corpus_file.exists() else []
                            phrase={'pitches':choices['motif'],'durations':[length for _,length in RHYTHMS[choices['rhythm_id']][1]]}
                            novelty=motif_similarity(phrase,collection)
                        run=transition(run,state,RunState.ARRANGE,{'choice':choices,'choice_origin':origin,'novelty':novelty})
                    else:
                        words=lyrics or run['evidence'].get('lyrics')
                        if not words:raise ValueError('Supply the original frozen lyrics')
                        run=transition(run,state,RunState.ARRANGE,{'lyrics':words,'exact_note_alignment':False})
                elif state==RunState.REVISION:
                    checkpoint=run['evidence'].get('revision_checkpoint_version')
                    if type(checkpoint) is not int or checkpoint!=1:
                        raise ValueError('Historical incomplete revision needs explicit operator recovery')
                    run=transition(run,state,RunState.ARRANGE,{})
                elif state==RunState.ARRANGE:
                    if brief['instrumental_vs_sung']=='instrumental':
                        eligible=(run['evidence'].get('plan_stage_version')==1 and 'model_receipt' in run['evidence'].get('choice_origin',{}))
                        if eligible:_ensure_bounded_plan(path,run,assisted=assisted,endpoint=endpoint,model=model)
                        if workflow_marker==1 and run['evidence']['specialist_mode']!='supplied_offline_bypass_native_qualification':
                            for specialist in ('harmony','arrangement','performance'):
                                workflow.ensure(run,specialist)
                            projection_options['controls']=run['evidence']['specialist_controls']
                        compile_score(brief,run['evidence']['choice'],plan=run['evidence'].get('bounded_plan'),**projection_options)
                    run=transition(run,state,RunState.RENDER,{})
                elif state==RunState.RENDER:
                    name=run['evidence'].get('active_job')
                    if name is not None and not re.fullmatch(r'engine-[0-9a-f]{32}',name):
                        raise ValueError('Invalid run-owned engine job identifier')
                    existing=path/name/'receipt.json' if name else None
                    if existing is not None and existing.is_file():
                        receipt=_load_receipt(path,run);verify_render(receipt,brief,path,require_metadata_match=True)
                    else:
                        if name is not None:
                            raise ValueError('Reserved engine job interrupted or receipt missing; no implicit reroll')
                        take_index=run['evidence'].get('take_index',1)
                        vocal_seed=None
                        retake_snapshot=None
                        if brief['instrumental_vs_sung']!='instrumental' and take_index>1:
                            retake_auth=run['evidence'].get('vocal_retake_authorization')
                            if (not isinstance(retake_auth,dict) or retake_auth.get('authorized') is not True or
                                    type(retake_auth.get('granted_attempts')) is not int or retake_auth['granted_attempts']!=1 or
                                    retake_auth.get('take_index')!=take_index or retake_auth.get('run')!=str(path) or
                                    retake_auth.get('consumed') is not False):
                                raise ValueError('Vocal retake budget exhausted or missing operator authorization')
                            retake_auth['consumed']=True
                            vocal_seed=run['evidence'].get('vocal_seed')
                            if type(vocal_seed) is not int or not 0<=vocal_seed<2**32:
                                vocal_seed=20261202+take_index-1
                            retake_snapshot=dict(retake_auth)
                        name='engine-'+uuid.uuid4().hex
                        run['evidence']['active_job']=name;save_run(run)
                        if brief['instrumental_vs_sung']=='instrumental':receipt=render_choices(brief,run['evidence']['choice'],path/name,plan=run['evidence'].get('bounded_plan'),**projection_options)
                        else:
                            from .engines.singing import render_singing
                            if retake_snapshot is not None:
                                receipt=render_singing(brief,run['evidence']['lyrics'],path/name,seed=vocal_seed,retake_authorization=retake_snapshot)
                            else:
                                receipt=render_singing(brief,run['evidence']['lyrics'],path/name)
                    assert isinstance(name,str)
                    from .versions import _read
                    receipt_hash=hashlib.sha256(_read(path/name/'receipt.json')).hexdigest()
                    run=transition(run,state,RunState.TECHNICAL_REVIEW,{'engine_receipt':str(path/name/'receipt.json'),'engine_receipt_sha256':receipt_hash})
                elif state==RunState.TECHNICAL_REVIEW:
                    receipt=_load_receipt(path,run)
                    verified_audio=verify_render(receipt,brief,path)
                    if workflow_marker==1 and run['evidence']['specialist_mode']!='supplied_offline_bypass_native_qualification':
                        workflow.ensure(run,'review')
                        run['evidence']['machine_checklist']=workflow.review_checklist(run)
                        save_run(run)
                    description,tags=metadata_for(brief,{**receipt,'audio':verified_audio})
                    preview=path/_preview_name(run['evidence'].get('take_index',1))
                    provenance={'tag_vocabulary':tags,'engine_receipt':run['evidence']['engine_receipt'],
                                'audition_status':'PENDING','rights_status':'RESEARCH_ONLY_PENDING_FINAL_REVIEW',
                                **_specialist_provenance(run)}
                    if preview.exists():
                        fd=_open_directory(preview)
                        try:
                            wav_fd=os.open('music.wav',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
                            with os.fdopen(wav_fd,'rb') as wav_stream:
                                if not stat.S_ISREG(os.fstat(wav_stream.fileno()).st_mode):
                                    raise ValueError('Review WAV must be a regular file')
                                actual_sha=hashlib.file_digest(wav_stream,'sha256').hexdigest()
                        finally:os.close(fd)
                        if actual_sha!=receipt['audio']['sha256']:
                            raise ValueError('Existing review package differs; never overwrite it')
                    else:
                        export_piece(Path(receipt['wav']),preview,description,tags,provenance,output_root=_output_root())
                    _verify_package_metadata(preview,description,tags,provenance,'PENDING',verified_audio['sha256'])
                    files=_preview_hashes(preview)
                    run=transition(run,state,RunState.AUDITION_PENDING,{'technical_pass':True,'preview':str(preview),'preview_files':files,'audition_approved':False})
                else:raise ValueError('This run requires an explicit revision or approval action')
        except Exception as exc:
            if run.get('state') not in {'DELIVERED','CLEANED'}:
                run['evidence']['last_error']={'type':type(exc).__name__,'message':str(exc)}
                try:
                    save_run(run)
                except Exception as save_exc:
                    raise exc from save_exc
            raise

DESCRIPTION='This {genre} {mode} is a local research output created from a frozen musical brief. The supplied intent is recorded beside the editable inputs rather than presented as a listener response. The packaged WAV lasts {duration:.3f} seconds at {rate} samples per second, with two audio channels. {route} The exact output was independently decoded and checked against the requested duration and format. The receipt retains source identity, engine settings, input provenance and limitations needed for inspection. This package is a review copy, not a claim of finished artistic quality. No human approval has been recorded for coherence, memorability, emotional impact, genre authenticity or the ending. Automatic analysis describes measurable properties and can miss musical problems. Reference knowledge supplies contextual guidance, not permission to imitate a recognizable work. No private reference voice was used. Next comes a listening review against the brief, then targeted revision if needed. Worldwide originality and public release clearance have not been established.'

def _preview_hashes(path):
    files={}
    directory=_open_directory(path)
    try:
        if set(os.listdir(directory))!={'music.wav','Description.md','Tags.md','production.json'}:
            raise ValueError('Review package file set changed')
        for name in ('music.wav','Description.md','Tags.md','production.json'):
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
            with os.fdopen(fd,'rb') as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError('Review file is not regular')
                files[name]=hashlib.file_digest(stream,'sha256').hexdigest()
    finally:os.close(directory)
    return files


def _verify_package_metadata(path,description,tags,provenance,status,audio_sha256):
    from .delivery import _wav_info,_validate_tags
    from .owned_records import read_record,strict_json
    _preview_hashes(path)  # Complete, regular, no-follow file inventory before reads.
    for name,expected in (('Description.md',description.strip()+'\n'),('Tags.md',', '.join(tags)+'\n')):
        raw,_=read_record(path/name,32768)
        if raw!=expected.encode('utf-8'):raise ValueError('Existing package metadata differs: '+name)
    directory=_open_directory(path)
    try:
        fd=os.open('music.wav',os.O_RDONLY|os.O_NOFOLLOW,dir_fd=directory)
        with os.fdopen(fd,'rb') as audio:info=_wav_info(audio)
    finally:os.close(directory)
    expected={'export_status':'PACKAGED','audition_status':status,'description_word_count':len(description.split()),
              'audio':info,'audio_sha256':audio_sha256,'provenance':provenance,
              'tag_validation_status':_validate_tags(tags,provenance)}
    raw,_=read_record(path/'production.json',8*1024*1024)
    if _data_digest(strict_json(raw))!=_data_digest(expected):
        raise ValueError('Existing package metadata/provenance differs from the exact take')


def _preview_name(index):
    if type(index) is not int or not 1<=index<=100:raise ValueError('Invalid take index')
    return 'preview' if index==1 else 'preview-r'+str(index)


def _verify_preview(run_path,expected,*,take_index=1):
    if _preview_hashes(run_path/_preview_name(take_index))!=expected:
        raise ValueError('Research review package changed after verification')


def _specialist_provenance(run):
    """Link already verified jobs (including review and source hashes), not approval."""
    from copy import deepcopy
    evidence=run['evidence']
    from .learning import preference_provenance
    result=preference_provenance(run)
    from .finite_comparison import provenance
    result.update(provenance(run))
    if 'machine_review' in evidence:
        result['specialist_evidence']=deepcopy({'workflow_version':1,'jobs':evidence['specialist_jobs'],
                                               'machine_checklist':evidence['machine_checklist']})
    if 'vocal_retake_authorization' in evidence:
        result['vocal_retake_authorization']=deepcopy(evidence['vocal_retake_authorization'])
    return result


def _validate_vocal_authorization(auth,*,run_path,take_index,audio_sha256):
    required={'authorized','approved_by','run','take_index','audio_sha256','granted_attempts'}
    if not isinstance(auth,dict) or set(auth)!=required:
        raise ValueError('Explicit bounded operator vocal authorization fields are required')
    if auth['authorized'] is not True:
        raise ValueError('Vocal retake authorization must be explicitly authorized')
    if type(auth['granted_attempts']) is not int or auth['granted_attempts']!=1:
        raise ValueError('Vocal retake authorization grants exactly one bounded attempt per revision')
    approver=auth['approved_by']
    if (not isinstance(approver,str) or not 1<=len(approver.strip())<=200
            or any(ord(c)<32 or ord(c)==127 for c in approver)):
        raise ValueError('Attributable operator identity is required for vocal retake')
    if (auth['run']!=str(run_path) or type(auth['take_index']) is not int
            or auth['take_index']!=take_index or auth['audio_sha256']!=audio_sha256):
        raise ValueError('Vocal retake authorization is stale or belongs to another exact take')


def revise_run(path,*,reason,choices=None,lyrics=None,vocal_authorization=None,seed=None):
    path=_owned(path)
    if not isinstance(reason,str) or not 1<=len(reason)<=2000:raise ValueError('A bounded explicit revision reason is required')
    if choices is None and lyrics is None and vocal_authorization is None:raise ValueError('An actual targeted change is required')
    with _lease(path):
        run=load_run(path)
        _validate_runtime(run)
        if run['state']!='AUDITION_PENDING':raise ValueError('Only an audition-pending take may be revised here')
        from .learning import validate_snapshot
        validate_snapshot(run)
        from . import finite_comparison
        finite_comparison.validate_snapshot(run)
        is_sung=run['brief']['instrumental_vs_sung']!='instrumental'
        if not is_sung and vocal_authorization is not None:
            raise ValueError('Vocal authorization only applies to sung or mixed runs')
        if is_sung and choices is not None:
            raise ValueError('Instrumental choices are not supported on sung revisions')
        if seed is not None and (not is_sung or vocal_authorization is None):
            raise ValueError('Vocal seed override requires an operator-authorized sung retake')
        if seed is not None and (type(seed) is not int or not 0<=seed<2**32):
            raise ValueError('A bounded integer seed is required')
        current_take_index=run['evidence'].get('take_index',1)
        current_audio_sha=None
        if is_sung and run['evidence'].get('active_job'):
            if vocal_authorization is None:
                raise ValueError('Vocal budget cannot be renewed by revision; explicit operator ruling required')
            preview_files=run['evidence'].get('preview_files') or {}
            current_audio_sha=preview_files.get('music.wav')
            if not isinstance(current_audio_sha,str) or not current_audio_sha:
                raise ValueError('Current take audio digest missing; cannot bind vocal authorization')
            _validate_vocal_authorization(vocal_authorization,run_path=path,take_index=current_take_index,audio_sha256=current_audio_sha)
        elif vocal_authorization is not None:
            raise ValueError('Vocal retake authorization requires an existing rendered vocal attempt')
        if run['evidence'].get('specialist_workflow_version')==1:
            from .specialist_workflow import validate_existing
            validate_existing(run)
        if choices is not None:choices=validate_choice(choices);compile_score(run['brief'],choices,orchestration=run['evidence'].get('orchestration_version')==1)
        if is_sung:
            from .engines.singing import build_singing_request
            effective_lyrics=lyrics if lyrics is not None else run['evidence'].get('lyrics')
            build_singing_request(run['brief'],effective_lyrics)
        from copy import deepcopy
        history=run['evidence'].setdefault('prior_takes',[])
        if len(history)>=99:raise ValueError('Explicit revision budget exhausted')
        prior=deepcopy(run['evidence'])
        prior.pop('prior_takes',None)
        history.append(prior)
        for key in ('active_job','engine_receipt','engine_receipt_sha256','preview','preview_files','last_error','novelty','listening_review','vocal_retake_authorization','vocal_seed'):
            run['evidence'].pop(key,None)
        new_take_index=len(history)+1
        run['evidence']['take_index']=new_take_index
        if vocal_authorization is not None:
            effective_seed=seed if seed is not None else (20261202+new_take_index-1)
            run['evidence']['vocal_seed']=effective_seed
            run['evidence']['vocal_retake_authorization']={
                'authorized':True,
                'granted_attempts':1,
                'approved_by':vocal_authorization['approved_by'].strip(),
                'run':str(path),
                'prior_take_index':current_take_index,
                'prior_audio_sha256':current_audio_sha,
                'take_index':new_take_index,
                'seed':effective_seed,
                'reason':reason,
                'consumed':False,
            }
        if choices is not None:
            for key in ('plan_job','bounded_plan','plan_receipt_sha256','plan_origin_choice_sha256'):
                run['evidence'].pop(key,None)
        if run['evidence'].get('specialist_workflow_version')==1 and run['evidence'].get('specialist_jobs'):
            # Explicit revision invalidates the entire downstream chain, not motif origin.
            jobs=run['evidence']['specialist_jobs']
            run['evidence']['specialist_jobs']={'motif':jobs['motif']} if 'motif' in jobs else {}
            run['evidence']['specialist_order']=['motif'] if 'motif' in jobs else []
            run['evidence']['specialist_mode']='native_revision_explicit_choice'
            for key in ('plan_job','bounded_plan','plan_receipt_sha256','plan_origin_choice_sha256','specialist_controls','machine_review','machine_checklist'):
                run['evidence'].pop(key,None)
        if choices is not None:run['evidence']['choice']=choices
        if choices is not None and run['evidence'].get('preference_snapshot_version')==1:
            run['evidence']['choice_origin']={**run['evidence']['choice_origin'],
                'preference_application':'disabled_explicit_revision',
                'revision_source':'explicit supplied targeted revision; not model-authored',
                'effective_choice_sha256':_data_digest(choices)}
        if choices is not None and run['evidence'].get('specialist_mode')=='native_revision_explicit_choice':
            run['evidence']['choice_origin']={**run['evidence']['choice_origin'],
                'revision_source':'explicit supplied targeted revision; not model-authored',
                'effective_choice_sha256':_data_digest(choices)}
        if lyrics is not None:run['evidence']['lyrics']=lyrics
        if choices is not None and run['evidence'].get('comparison_version')==1:
            # Explicit revision reuses the same frozen finite corpus, never inference.
            from .source_data import decode,stable_read
            reference=run['evidence']['comparison_snapshot']
            frozen=decode(stable_read(reference['path'],1048576))
            run['evidence']['novelty']=finite_comparison._result(run,choices,frozen)
        # Persist the complete requested change before exposing a resumable checkpoint.
        run['evidence']['revision_checkpoint_version']=1
        run=transition(run,RunState.AUDITION_PENDING,RunState.REVISION,{'revision_reason':reason})
        return transition(run,RunState.REVISION,RunState.ARRANGE,{})

def approve_run(path,approval):
    run=_approve_run_locked(path,approval)
    if run['evidence'].get('cleanup_lifecycle_version')==1:
        from .cleanup import finish_delivery
        # Only the shared helper can confirm this particular failure was recorded.
        # Recorder/lease/load/save failures must remain visible to the caller.
        return finish_delivery(path,return_on_recorded_failure=True)
    return run


def _approve_run_locked(path,approval):
    path=_owned(path)
    required={'audition_approved','approval_source','approved_by','brief_adherence_pass','rights_status',
              'run','take_index','audio_sha256'}
    if not isinstance(approval,dict) or set(approval)!=required:
        raise ValueError('Explicit scoped approval fields for the exact take are required')
    with _lease(path):
        run=load_run(path)
        _validate_runtime(run)
        if run['state']!='AUDITION_PENDING':raise ValueError('Only the exact pending take can be approved')
        if run['evidence'].get('disposable_registration') is not None:
            raise ValueError('Incomplete disposable registration must be resumed before approval')
        if (approval['run']!=str(path) or type(approval['take_index']) is not int or
                approval['take_index']!=run['evidence'].get('take_index',1) or
                approval['audio_sha256']!=run['evidence']['preview_files']['music.wav']):
            raise ValueError('Approval is stale or belongs to another exact take')
        from .learning import validate_snapshot
        validate_snapshot(run)
        from .specialist_workflow import validate_existing
        validate_existing(run,require_completed=True)  # Under the lease; never infer/adopt/reserve.
        if run['brief'].get('schema_version') == 2 and run['brief']['instrumental_vs_sung'] != 'instrumental':
            from .listening import require_lyric_review
            require_lyric_review(run)
        # Validate the real evidence gates before any final publication.
        detached={key:value for key,value in run.items() if key!='_path'}
        transition(detached,RunState.AUDITION_PENDING,RunState.DELIVERED,approval)
        _verify_preview(path,run['evidence']['preview_files'],take_index=run['evidence'].get('take_index',1))
        receipt=_load_receipt(path,run)
        verified_audio=verify_render(receipt,run['brief'],path)
        if verified_audio['sha256']!=approval['audio_sha256']:
            raise ValueError('Approval audio differs from the independently verified exact take')
        description,tags=metadata_for(run['brief'],{**receipt,'audio':verified_audio})
        description='This package preserves the reviewed take and its attributable approval without claiming universal artistic quality.'.join(
            description.rsplit('This package is a review copy, not a claim of finished artistic quality.', 1))
        description='Listening approval for this exact take and brief is recorded in the receipt. This scoped judgment is not a universal quality guarantee.'.join(
            description.rsplit('No human approval has been recorded for coherence, memorability, emotional impact, genre authenticity or the ending.', 1))
        if not 170<=len(description.split())<=190:raise ValueError('Approved metadata exceeds the exact word contract')
        tags=['approval recorded' if tag=='audition pending' else tag for tag in tags]
        provenance={'tag_vocabulary':tags,'approval':approval,'engine_receipt':run['evidence']['engine_receipt'],
                    'rights_status':approval['rights_status'],'audition_status':'EXPLICIT_HUMAN_APPROVAL_RECORDED',
                    **_specialist_provenance(run)}
        reservation=run['evidence'].get('delivery_reservation')
        identity={'approval_sha256':_data_digest(approval),'take_index':approval['take_index'],
                  'audio_sha256':verified_audio['sha256']}
        if reservation is None:
            if any(path.glob('delivery-*')):raise ValueError('Unreserved historical delivery requires operator review')
            reservation={**identity,'destination':str(path/('delivery-'+uuid.uuid4().hex))}
            run['evidence']['delivery_reservation']=reservation;save_run(run)
        destination=Path(reservation['destination'])
        if (set(reservation)!=set(identity)|{'destination'} or
                any(reservation[k]!=v for k,v in identity.items()) or destination.parent!=path or
                not re.fullmatch(r'delivery-[0-9a-f]{32}',destination.name)):
            raise ValueError('Reserved delivery differs from the exact approved take')
        if not destination.exists():
            export_piece(Path(receipt['wav']),destination,description,tags,provenance,output_root=_output_root(),
                         audition_status='EXPLICIT_HUMAN_APPROVAL_RECORDED')
        verify_render({**receipt,'wav':str(destination/'music.wav')},run['brief'],path)
        _verify_package_metadata(destination,description,tags,provenance,'EXPLICIT_HUMAN_APPROVAL_RECORDED',verified_audio['sha256'])
        return transition(run,RunState.AUDITION_PENDING,RunState.DELIVERED,
                          {**approval,'approval_binding_version':1,
                           'final_package':str(destination),'final_files':_preview_hashes(destination)})

def _load_receipt(path,run,*,legacy_root=None):
    from .versions import _read
    name=run['evidence'].get('active_job')
    if not isinstance(name,str) or not re.fullmatch(r'engine-[0-9a-f]{32}',name):
        raise ValueError('Invalid canonical engine receipt owner')
    expected=path/name/'receipt.json'
    declared=run['evidence'].get('engine_receipt',str(expected))
    if declared!=str(expected):raise ValueError('Engine receipt path is not canonical for this run')
    raw=_read(expected)
    checksum=run['evidence'].get('engine_receipt_sha256')
    if checksum and hashlib.sha256(raw).hexdigest()!=checksum:raise ValueError('Engine receipt changed after validation')
    receipt=json.loads(raw)
    if legacy_root is not None and isinstance(receipt.get('wav'),str):
        prefix=legacy_root.rstrip('/')+'/'
        if receipt['wav'].startswith(prefix):
            receipt['wav']=str(_output_root()/receipt['wav'][len(prefix):])
    wav=Path(receipt['wav'])
    if not wav.is_relative_to(path/name):raise ValueError('Render WAV owner differs from active engine job')
    if receipt.get('route')=='note_authored' and wav!=path/name/'render/master.wav':
        raise ValueError('Render WAV is not the canonical instrumental job output')
    if run['brief']['instrumental_vs_sung']=='instrumental':
        score=path/name/'score.json'
        if receipt.get('score')!=str(score):raise ValueError('Render score owner differs from active engine job')
        expected_score=compile_score(run['brief'],run['evidence']['choice'],plan=run['evidence'].get('bounded_plan'),
                                    controls=run['evidence'].get('specialist_controls'),
                                    orchestration=run['evidence'].get('orchestration_version')==1)
        if _data_digest(json.loads(_read(score)))!=_data_digest(expected_score):
            raise ValueError('Render score differs from frozen active job inputs')
    return receipt


def verify_delivered(run):
    """Read-only release proof, not a DELIVERED label or cleanup manifest assertion."""
    from .learning import validate_snapshot
    from .specialist_workflow import validate_existing
    from .owned_records import read_record,strict_json
    validate_snapshot(run)
    if run['state'] not in {'DELIVERED','CLEANED'}:
        raise ValueError('Cleanup requires an actually approved delivered take')
    validate_existing(run,require_completed=True)
    evidence=run['evidence'];path=Path(run['_path'])
    required={'audition_approved','approval_source','approved_by','brief_adherence_pass','rights_status'}
    if evidence.get('approval_binding_version')==1:
        required.update(('run','take_index','audio_sha256'))
    if not required.issubset(evidence):raise ValueError('Recorded delivery approval missing')
    approval={k:evidence[k] for k in required}
    detached={k:v for k,v in run.items() if k not in {'_path','_loaded_revision','_loaded_state'}}
    detached['state']='AUDITION_PENDING'
    transition(detached,RunState.AUDITION_PENDING,RunState.DELIVERED,approval)
    if run['brief'].get('schema_version')==2 and run['brief']['instrumental_vs_sung']!='instrumental':
        from .listening import require_lyric_review
        require_lyric_review(run,allow_delivered=True)
    _verify_preview(path,evidence['preview_files'],take_index=evidence.get('take_index',1))
    final=Path(evidence.get('final_package',''))
    if final.parent!=path or not re.fullmatch(r'delivery-[0-9a-f]{32}',final.name):
        raise ValueError('Canonical verified delivery package missing')
    if _preview_hashes(final)!=evidence.get('final_files'):
        raise ValueError('Verified final package changed')
    receipt=_load_receipt(path,run)
    verify_render(receipt,run['brief'],path)
    facts=verify_render({**receipt,'wav':str(final/'music.wav')},run['brief'],path)
    if evidence.get('approval_binding_version')==1 and (
            approval['run']!=str(path) or type(approval['take_index']) is not int or
            approval['take_index']!=evidence.get('take_index',1) or approval['audio_sha256']!=facts['sha256']):
        raise ValueError('Recorded approval differs from the verified exact take')
    raw,_=read_record(final/'production.json',8*1024*1024)
    production=strict_json(raw);provenance=production.get('provenance',{})
    if (production.get('audio_sha256')!=facts['sha256'] or provenance.get('approval')!=approval or
            provenance.get('rights_status')!=approval['rights_status'] or
            provenance.get('engine_receipt')!=evidence['engine_receipt'] or
            provenance.get('audition_status')!='EXPLICIT_HUMAN_APPROVAL_RECORDED' or
            any(provenance.get(k)!=v for k,v in _specialist_provenance(run).items())):
        raise ValueError('Final approval/specialist/preference/source linkage changed')
    raw,_=read_record(final/'Description.md',32768)
    if not 170<=len(raw.decode('utf-8').split())<=190:
        raise ValueError('Final metadata word contract changed')
    raw,_=read_record(final/'Tags.md',32768)
    tags=raw.decode('utf-8').strip().split(', ')
    from .delivery import _validate_tags
    _validate_tags(tags,provenance)
    return facts


def _plan_receipt_path(path,run):
    job=run['evidence'].get('plan_job')
    if not isinstance(job,str) or not re.fullmatch(r'plan-[0-9a-f]{32}',job):
        raise ValueError('Invalid canonical PLAN receipt owner')
    return path/job/'model-receipt.json'


def _load_bounded_plan(path,run):
    if run['evidence'].get('specialist_workflow_version')==1:
        from .specialist_workflow import ensure
        return ensure(run,'plan')['plan']
    from .versions import _read
    from .planning import validate_plan
    raw=_read(_plan_receipt_path(path,run))
    expected=run['evidence'].get('plan_receipt_sha256')
    if not expected or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('PLAN receipt changed after validation')
    report=json.loads(raw)
    if (report.get('status')!='VALIDATED_BOUNDED_PLAN' or report.get('stage')!='plan' or
            report.get('brief_sha256')!=_data_digest(run['brief']) or
            report.get('choice_sha256')!=run['evidence'].get('plan_origin_choice_sha256')):
        raise ValueError('PLAN receipt is not bound to the frozen inputs')
    plan=validate_plan(report.get('plan'),allowed_source_ids=report.get('source_ids_supplied',[]))
    if plan!=run['evidence'].get('bounded_plan'):raise ValueError('PLAN receipt differs from recorded controls')
    return plan


def _ensure_bounded_plan(path,run,*,assisted,endpoint,model):
    if run['evidence'].get('specialist_workflow_version')==1:
        from .specialist_workflow import ensure,settings_for
        settings_for(run,assisted=assisted,endpoint=endpoint,model=model)
        return ensure(run,'plan')['plan']
    from .engines.local_llm import request_plan
    from .versions import _read
    if 'bounded_plan' in run['evidence']:return _load_bounded_plan(path,run)
    existing='plan_job' in run['evidence']
    if not existing:
        run['evidence']['plan_job']='plan-'+uuid.uuid4().hex
        save_run(run)  # reserve the stage job before inference; restart cannot reset it
    target=_plan_receipt_path(path,run)
    if existing:
        if not target.is_file():raise ValueError('PLAN budget interrupted; explicit operator review required, no automatic reroll')
        report=json.loads(_read(target))
        if report.get('status')!='VALIDATED_BOUNDED_PLAN':
            raise ValueError('PLAN budget exhausted; retained failure, no automatic reroll')
    else:
        report=request_plan(run['brief'],run['evidence']['choice'],target.parent,
                            assisted=assisted,endpoint=endpoint,model=model)
    if (report.get('stage')!='plan' or report.get('brief_sha256')!=_data_digest(run['brief']) or
            report.get('choice_sha256')!=_data_digest(run['evidence']['choice'])):
        raise ValueError('PLAN receipt input identity mismatch')
    from .specialist_workflow import _validate_report,source_identity
    settings={'assisted':assisted,'endpoint':endpoint,'model':model,'seed':20261203,'max_repairs':2}
    plan,_=_validate_report('plan',report,target,settings,
                            {'brief':run['brief'],'choice':run['evidence']['choice']},source_identity('plan',assisted))
    run['evidence'].update(bounded_plan=plan,plan_receipt_sha256=hashlib.sha256(_read(target)).hexdigest(),
                           plan_origin_choice_sha256=report['choice_sha256'])
    save_run(run)
    return plan


def _motif_receipt_path(path,run):
    job=run['evidence'].get('motif_job')
    if not isinstance(job,str) or not re.fullmatch(r'model-[0-9a-f]{32}',job):
        raise ValueError('Invalid canonical motif receipt owner')
    return path/job/'model-receipt.json'


def _motif_settings(*,assisted,endpoint,model):
    from .engines.local_llm import validate_endpoint
    endpoint=validate_endpoint(endpoint)
    if type(assisted) is not bool or not isinstance(model,str) or not model.strip() or len(model)>128:
        raise ValueError('Explicit bounded motif settings required')
    return {'assisted':assisted,'endpoint':endpoint,'model':model,'seed':20261202,'max_repairs':2}


def _validate_motif_report(report,run):
    settings=run['evidence'].get('motif_settings')
    if (not isinstance(report,dict) or report.get('stage')!='motif' or
            report.get('status')!='VALIDATED_BOUNDED_CHOICES' or
            report.get('brief_sha256')!=_data_digest(run['brief'])):
        raise ValueError('Motif receipt input identity mismatch')
    if not isinstance(settings,dict) or any(report.get(key)!=value for key,value in settings.items()):
        raise ValueError('Motif receipt settings mismatch')
    choice=validate_choice(report.get('choice'),allowed_source_ids=report.get('source_ids_supplied',[]))
    original=run['evidence'].get('motif_original_choice')
    if original is not None and choice!=original:
        raise ValueError('Motif receipt differs from original validated choices')
    return report


def _load_motif(path,run):
    if run['evidence'].get('specialist_workflow_version')==1:
        from .specialist_workflow import ensure
        return ensure(run,'motif')
    from .versions import _read
    raw=_read(_motif_receipt_path(path,run))
    expected=run['evidence'].get('motif_receipt_sha256')
    if not expected or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('Motif receipt changed after validation')
    return _validate_motif_report(json.loads(raw),run)


def _ensure_motif(path,run,*,assisted,endpoint,model):
    if run['evidence'].get('specialist_workflow_version')==1:
        from .specialist_workflow import ensure,settings_for
        settings_for(run,assisted=assisted,endpoint=endpoint,model=model)
        return ensure(run,'motif')
    from .versions import _read
    settings=_motif_settings(assisted=assisted,endpoint=endpoint,model=model)
    existing='motif_job' in run['evidence']
    if existing and run['evidence'].get('motif_settings')!=settings:
        raise ValueError('Motif settings changed; no implicit new job or budget')
    if 'motif_receipt_sha256' in run['evidence']:return _load_motif(path,run)
    if not existing:
        directory=_open_directory(path)
        try:legacy=any(re.fullmatch(r'model-[0-9a-f]{32}',name) for name in os.listdir(directory))
        finally:os.close(directory)
        if legacy:raise ValueError('Legacy unreserved motif jobs require operator review; no automatic reroll')
        run['evidence'].update(motif_job='model-'+uuid.uuid4().hex,motif_settings=settings)
        save_run(run)  # durable reservation precedes every possible inference request
    target=_motif_receipt_path(path,run)
    if existing:
        if not target.is_file():
            raise ValueError('Motif budget interrupted; operator review required, no automatic reroll')
        report=json.loads(_read(target))
        if not isinstance(report,dict) or report.get('status')!='VALIDATED_BOUNDED_CHOICES':
            raise ValueError('Motif budget exhausted; retained failure, no automatic reroll')
    else:
        report=request_choice(run['brief'],target.parent,**settings)
    report=_validate_motif_report(report,run)
    run['evidence'].update(motif_receipt_sha256=hashlib.sha256(_read(target)).hexdigest(),
                           motif_original_choice=report['choice'])
    save_run(run)
    return report


def _renderer_ffmpeg():
    from .engines import instrumental as _inst
    config_raw,_=read_record(_inst._runtime_setting('CANONICAL_CONFIG','renderer_config'),262144)
    return strict_json(config_raw)['ffmpeg']['path']


def _take_audio(path,run):
    """The canonical rendered take to measure: the preview package, else the engine job."""
    preview=run['evidence'].get('preview')
    if isinstance(preview,str):
        directory=Path(preview)
        if (directory.parent==path and re.fullmatch(r'preview(-r\d+)?',directory.name)
                and (directory/'music.wav').is_file()):
            return directory/'music.wav'
    job=run['evidence'].get('active_job')
    if isinstance(job,str) and re.fullmatch(r'engine-[0-9a-f]{32}',job):
        receipt=path/job/'receipt.json'
        if receipt.is_file():
            wav=Path(json.loads(receipt.read_text()).get('wav',''))
            if wav.is_file() and wav.is_relative_to(path):
                return wav
    return None


def _mix_baseline(baseline):
    from . import analysis
    from .self_improvement import PARAMETER_REGISTRY
    defaults={spec['name']:spec['default'] for spec in PARAMETER_REGISTRY['mix']
              if spec['name'] in analysis.MIX_PARAM_BOUNDS}
    if baseline is None:
        return defaults
    if not isinstance(baseline,dict):
        raise ValueError('baseline must be a mapping of mix parameter -> value')
    unknown=set(baseline)-set(defaults)
    if unknown:
        raise ValueError('Unknown mix parameters: '+str(sorted(unknown)))
    return {**defaults,**baseline}


def improve_run(path,*,baseline=None,budget=4,seed=0,exploration_fraction=0.15,
                target_lufs=-14.0,target_tilt=0.0,objective=None,constraints=None):
    """Run a real mix-improvement session over a rendered take and record the decision.

    Measures REAL decoded audio (``analysis.measure_mix``) of candidate mixes
    (``analysis.apply_mix``) and lets the pure engine accept only a strict improvement.
    The take itself is never modified; the decision is recorded under
    ``evidence['mix_improvement']``.
    """
    import tempfile
    from . import analysis, improvement_session
    path=_owned(path)
    with _lease(path):
        run=load_run(path)
        _validate_runtime(run)
        source=_take_audio(path,run)
        if source is None:
            raise ValueError('Run has no rendered take to measure')
        ffmpeg=_renderer_ffmpeg()
        values=_mix_baseline(baseline)
        with tempfile.TemporaryDirectory() as work:
            workspace=Path(work)
            def measure(full):
                candidate=workspace/('mix-'+uuid.uuid4().hex+'.wav')
                analysis.apply_mix(source,candidate,ffmpeg=ffmpeg,params=dict(full))
                try:
                    return analysis.measure_mix(candidate,ffmpeg=ffmpeg,target_lufs=target_lufs,
                                                target_tilt=target_tilt)
                finally:
                    candidate.unlink()
            result=improvement_session.run_mix_session(
                values,measure=measure,budget=budget,seed=seed,
                exploration_fraction=exploration_fraction,objective=objective,constraints=constraints)
        summary={'kind':'mix_improvement','improved':result['improved'],
                 'accepted_parameters':result['accepted_parameters'],
                 'biased_parameters':result['biased_parameters'],
                 'baseline_parameters':values,'baseline_measures':result['baseline_measures'],
                 'receipt':result['receipt']}
        run['evidence']['mix_improvement']=summary
        save_run(run)
    return summary
