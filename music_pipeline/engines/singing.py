"""Offline ACE-Step adapter. Exact lyric, note and syllable control are not assumed."""
from pathlib import Path
import hashlib
import json
import math
import re
from ..contracts import validate_brief, duration_matches, normalize_lyric_language

_REPO_ROOT=Path(__file__).resolve().parents[2]
_HELPERS_DIR=_REPO_ROOT/'tools'/'ace-step'
RUNTIME=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/.runtime/ace-step')
PYTHON=Path('/Users/jestin/.local/share/hermes-music-pipeline/ace-step/venv/bin/python')
PROBE=_HELPERS_DIR/'probe_singing.py'
VALIDATOR=_HELPERS_DIR/'validate_singing.py'
ANALYZER=_HELPERS_DIR/'analyze_vocals.py'
RUNTIME_MANIFEST=_REPO_ROOT/'configs'/'singing-runtime.json'


def build_singing_request(brief,lyrics,*,seed=20261202,caption=None):
    brief=validate_brief(brief)
    if brief.get('_user_locked_exact_note_alignment'):
        raise ValueError('Exact note/syllable alignment is not supported by this route')
    if brief.get('_user_locked_tuning','12TET')!='12TET' or brief.get('_user_locked_meter',[4,4])!=[4,4]:
        raise ValueError('Requested tuning or meter is not qualified by this route')
    if any(key.startswith('_user_locked_') and key not in {'_user_locked_exact_note_alignment','_user_locked_tempo','_user_locked_tuning','_user_locked_meter'} for key in brief):
        raise ValueError('Locked control is not implemented by the singing route')
    if brief['instrumental_vs_sung'] not in {'sung','mixed'}:
        raise ValueError('Singing adapter requires an explicit sung or mixed brief')
    if brief['use']!='research':
        raise ValueError('This route is research-only pending final release review')
    lang_info=normalize_lyric_language(brief['lyrics_language'])
    if lang_info is None:
        raise ValueError('Requested lyric language is not yet qualified')
    _lang_code, _lang_name = lang_info
    if not 10<=brief['duration']<=300:
        raise ValueError('Singing research duration must be 10..300 seconds')
    if not isinstance(lyrics,str) or not 1<=len(lyrics)<=10000 or not re.sub(r'\[[^\]]*\]','',lyrics).strip():
        raise ValueError('Original nonempty bounded lyrics are required')
    if type(seed) is not int or not 0<=seed<2**32:
        raise ValueError('A bounded integer seed is required')
    tempo=brief.get('_user_locked_tempo',96)
    if type(tempo) not in (int,float) or not math.isfinite(tempo) or not 30<=tempo<=240:
        raise ValueError('Unsupported tempo request')
    caption=caption or ('Original '+brief['genre_or_tradition']+' song about '+brief['subject_emotional_journey']+
        '. A clear melodic singer sings the complete original '+_lang_name+' verses and choruses, with instrumental support, musical breaths and a resolved ending. Not spoken narration. No extra words or reference voice.')
    controls = {}
    if brief.get('schema_version') == 2:
        if not isinstance(caption, str) or not caption.strip():
            raise ValueError('Caption must be bounded text')
        caption = (caption.rstrip('.') + '. Requested singing voice: ' + brief['vocal_type'] +
                   '. Subject: ' + brief['subject'] + '. Intended emotion: ' + brief['emotion'] + '.')
        controls = {'requested_vocal_type': brief['vocal_type'],
                    'vocal_type_verified': False,
                    'voice_conditioning': 'CAPTION_ONLY_REQUIRES_LISTENING',
                    'duration_range': brief['duration_range']}
    arrangement = brief.get('vocal_arrangement')
    if arrangement is not None:
        from ..vocal_arrangement import plan_vocal_arrangement
        plan = plan_vocal_arrangement(lyrics, arrangement, vocal_type=brief['vocal_type'],
                                      lyrics_language=_lang_code, base_caption=caption)
        lyrics = plan['emitted_lyrics']
        caption = plan['emitted_caption']
        if not 1 <= len(lyrics) <= 10000:
            raise ValueError('Planned multi-voice lyrics exceed the bounded length')
        controls['vocal_arrangement'] = arrangement
        controls['multivoice_caption_tokens'] = plan['caption_token_count']
        controls['multivoice_warnings'] = plan['warnings']
        controls['multivoice_limitations'] = plan['limitations']
        controls['multivoice_gender_report'] = plan['gender_report']
    if not isinstance(caption,str) or not 1<=len(caption)<=2000:
        raise ValueError('Caption must be bounded text')
    keyscale=brief.get('keyscale','G major')
    timesignature=brief.get('timesignature','4')
    # Default 16 steps (was 8): low-step Turbo sampling leaves micro-grain in dense
    # vocal+orchestra mixes; 16 steps measured lower noise-like residual and roughness.
    # Tamil keeps 32 (measured ASR reference-word coverage 0.41@8 -> 0.77@32).
    inference_steps=brief.get('inference_steps',{'ta':32}.get(_lang_code,16))
    guidance_scale=float(brief.get('guidance_scale',1.0))
    return {'title':'Original local research song','caption':caption,'lyrics':lyrics,
            'duration':brief['duration'],'bpm':tempo,'keyscale':keyscale,'timesignature':timesignature,
            'vocal_language':_lang_code,'seed':seed,'inference_steps':inference_steps,'guidance_scale':guidance_scale,'shift':3.0,
            'thinking':True,'use_cot_caption':False,'use_cot_language':False,
            'use_cot_metas':False,'use_cot_lyrics':False,'voice_cloning':False,
            'score_control':'UNSUPPORTED_EXACT_ALIGNMENT','rights_status':'RESEARCH_ONLY_PENDING_FINAL_REVIEW',
            'lyrics_origin':'Original supplied research lyrics; no private/reference audio',
            'audition_status':'PENDING',**controls}

def validate_analysis_format(brief, analysis):
    """Verify independently measured format without forcing a new interval to one second."""
    if (not duration_matches(brief, analysis.get('duration_seconds'))
            or analysis.get('channels') != 2 or analysis.get('sample_rate') != 48000):
        raise ValueError('Singing WAV differs from the requested duration/format')
    return True


def verify_asset(path,expected_bytes,expected_hash):
    """Read-only streamed hash check; never repair by downloading or switching assets."""
    path=Path(path)
    if not path.is_file() or path.stat().st_size!=expected_bytes:
        raise ValueError('Missing or size-mismatched singing asset: '+str(path))
    with path.open('rb') as stream:
        if len(expected_hash)==64:
            actual=hashlib.file_digest(stream,'sha256').hexdigest()
        elif len(expected_hash)==40:
            digest=hashlib.sha1(('blob '+str(expected_bytes)+'\0').encode())
            while block:=stream.read(1024*1024):digest.update(block)
            actual=digest.hexdigest()
        else:
            raise ValueError('Unknown pinned asset hash format')
    if actual!=expected_hash:
        raise ValueError('Singing asset hash mismatch: '+str(path))
    return {'path':str(path),'bytes':expected_bytes,'hash':actual,'verified':True}


def verify_runtime():
    from ..runtime import get_runtime
    if get_runtime().configured:
        raise ValueError('Portable singing is not qualified; legacy assets cannot be adopted')
    manifest=json.loads(RUNTIME_MANIFEST.read_text())
    results=[verify_asset(RUNTIME/'checkpoints'/row['path'],row['bytes'],row['hash']) for row in manifest['assets']]
    if len(results)!=27:raise ValueError('Expected the exact 27 approved singing assets')
    helper_hashes={}
    for key,path in (('probe_sha256',PROBE),('validator_sha256',VALIDATOR),('analyze_vocals_sha256',ANALYZER)):
        if not path.is_file():
            raise ValueError('Missing trusted singing helper: '+str(path))
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if digest!=manifest[key]:
            raise ValueError('Trusted singing helper changed')
        helper_hashes[key]=digest
    if not PYTHON.is_file():raise ValueError('Isolated singing Python is missing')
    return {'verified_count':len(results),'all_verified':True,'source_commit':manifest['source_commit'],
            'helper_hashes':helper_hashes,'assets':results}

_HELPER_CODE="""import json,os,sys,types
from pathlib import Path
script_fd=int(sys.argv[1])
script_label=sys.argv[2]
with os.fdopen(script_fd,'r',encoding='utf-8') as stream:
    source=stream.read()
module=types.ModuleType('owned_music_helper')
module.__file__=script_label
sys.modules[module.__name__]=module
exec(compile(source,script_label,'exec'),module.__dict__)
os.fchdir(int(sys.argv[3]))
for key,value in json.loads(sys.argv[4]).items():setattr(module,key,Path(value))
raise SystemExit(module.main() or 0)
"""


def _helper(python,script,job_fd,overrides,log_name,timeout,*,expected_sha256=None):
    """Give only a trusted helper a pinned working directory and verified fd; preserve every log."""
    import os
    import signal
    import stat
    import subprocess
    from ..delivery import _open_directory
    script=Path(script)
    script_dir=_open_directory(script.parent.absolute())
    script_fd=None
    try:
        script_fd=os.open(script.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=script_dir)
        st=os.fstat(script_fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size>16*1024*1024:
            raise ValueError('Trusted singing helper must be a bounded regular file')
        if expected_sha256 is not None:
            digest=hashlib.sha256()
            while True:
                chunk=os.read(script_fd,1024*1024)
                if not chunk:break
                digest.update(chunk)
            if digest.hexdigest()!=expected_sha256:
                raise ValueError('Trusted singing helper changed before execution')
            os.lseek(script_fd,0,os.SEEK_SET)
        env=dict(os.environ)
        env.pop('PYTHONPATH',None)
        env.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',ACESTEP_MLX_VAE_CHUNK='256')
        command=[str(python),'-I','-c',_HELPER_CODE,str(script_fd),str(script),str(job_fd),json.dumps(overrides)]
        fd=os.open(log_name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=job_fd)
        with os.fdopen(fd,'w',encoding='utf-8') as log:
            child=subprocess.Popen(command,cwd=PROBE.parent,env=env,pass_fds=(job_fd,script_fd),
                                   stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            try:code=child.wait(timeout=timeout)
            except BaseException:
                try:os.killpg(child.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    child.wait()
                raise
    finally:
        if script_fd is not None:os.close(script_fd)
        os.close(script_dir)
    if code:raise RuntimeError('Offline singing helper failed; inspect '+log_name)
    return {'helper':str(script),'python':str(python),'exit_code':code,'log':log_name}


def render_singing(brief,lyrics,workdir,*,seed=20261202,caption=None,retake_authorization=None):
    """Produce real full-audio singing and blind ASR evidence, never an audition pass."""
    import os
    import stat
    import time
    from ..delivery import _open_directory
    from ..owned_records import read_record, strict_json
    from ..runtime import get_runtime
    request=build_singing_request(brief,lyrics,seed=seed,caption=caption)
    runtime=verify_runtime()
    helper_hashes=runtime.get('helper_hashes',{})
    job=Path(workdir).absolute()
    parent=_open_directory(job.parent)
    try:
        os.mkdir(job.name,0o700,dir_fd=parent)
        directory=os.open(job.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
    finally:os.close(parent)
    def save(name,data):
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(data,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')
            stream.flush();os.fsync(stream.fileno())
    started=time.monotonic()
    identity=os.fstat(directory)
    try:
        save('request.json',request)
        save('runtime-verification.json',runtime)
        runs=[_helper(PYTHON,PROBE,directory,{'REQUEST':'request.json','OUT':'engine'},'generation.log',1800,
                      expected_sha256=helper_hashes.get('probe_sha256'))]
        check_fd=_open_directory(job)
        try:
            check=os.fstat(check_fd)
            if (check.st_dev,check.st_ino)!=(identity.st_dev,identity.st_ino):
                raise ValueError('Singing job directory moved during generation')
        finally:os.close(check_fd)
        raw_engine, _ = read_record(job/'engine/result.json', 1_048_576)
        engine=strict_json(raw_engine)
        if engine.get('engine_success') is not True or len(engine.get('audio',[]))!=1:
            raise ValueError('Singing engine did not produce one successful WAV')
        wav=Path(engine['audio'][0]['path'])
        if not wav.is_absolute():wav=job/wav
        if '..' in wav.parts or not wav.is_relative_to(job) or wav.is_symlink():
            raise ValueError('Engine output escaped its owned job')
        fd=_open_directory(wav.parent);os.close(fd)
        runs.append(_helper(get_runtime().runtime_python,VALIDATOR,directory,
                            {'ATTEMPT':'engine'},'independent-analysis.log',900,
                            expected_sha256=helper_hashes.get('validator_sha256')))
        raw_independent, _ = read_record(job/'engine/independent-validation.json', 1_048_576)
        independent=strict_json(raw_independent)
        if independent.get('status') not in {'DECODED_AND_TRANSCRIBED_NOT_AUDITIONED','DECODED_NON_ENGLISH_ASR_SKIPPED_NOT_AUDITIONED'}:
            raise ValueError('Blind offline validation did not finish')
        if independent['decode_exit_code']!=0 or independent['finite_samples'] is not True:
            raise ValueError('Singing WAV failed independent decoding/sample checks')
        validate_analysis_format(brief, independent)
        if not 0<independent['peak_amplitude']<1 or independent['rms_amplitude']<=0:
            raise ValueError('Singing WAV is silent or clipped')
        wav_dir=_open_directory(wav.parent)
        try:
            wav_fd=os.open(wav.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=wav_dir)
            with os.fdopen(wav_fd,'rb') as wav_stream:
                wav_stat=os.fstat(wav_stream.fileno())
                if not stat.S_ISREG(wav_stat.st_mode):
                    raise ValueError('Singing WAV must be a regular file')
                wav_sha256=hashlib.file_digest(wav_stream,'sha256').hexdigest()
                wav_bytes=wav_stat.st_size
        finally:os.close(wav_dir)
        if wav_sha256!=independent['sha256']:
            raise ValueError('Singing WAV changed after independent analysis')
        asr=independent['asr']
        asr_skipped=(independent.get('status')=='DECODED_NON_ENGLISH_ASR_SKIPPED_NOT_AUDITIONED'
                     or asr.get('status')=='SKIPPED_NON_ENGLISH'
                     or asr.get('word_edit_distance') is None)
        lyric_fidelity=('UNVERIFIED_NON_ENGLISH_ASR' if asr_skipped else ('ASR_MATCH_REQUIRES_LISTENING' if asr['word_edit_distance']==0 else 'ASR_MISMATCH_REQUIRES_REPAIR'))
        receipt={'status':'TECHNICAL_PASS_AUDITION_PENDING','route':'approximate_full_audio_singing',
            'wav':str(wav),'lyrics':lyrics,'request':str(job/'request.json'),'audition_approved':False,
            'exact_note_alignment':False,'lyric_fidelity':lyric_fidelity,
            'asr':asr,'audio':{'duration':independent['duration_seconds'],'sample_rate':48000,'channels':2,
                'codec':independent['ffprobe']['streams'][0]['codec_name'],'decoded':True,
                'sha256':independent['sha256'],'bytes':wav_bytes},
            'request_params':{'bpm':request['bpm'],'keyscale':request['keyscale'],
                'timesignature':request['timesignature'],'inference_steps':request['inference_steps'],
                'guidance_scale':request['guidance_scale'],'shift':request['shift'],'seed':request['seed']},
            'runtime_seconds':time.monotonic()-started,'runtime':runtime,'executions':runs,
            'rights_status':'RESEARCH_ONLY_PENDING_FINAL_REVIEW',
            'limitations':['ASR is fallible on singing and is not an audition.','Exact melody/syllable timing and true generated stems are unsupported.',
                           'Genre adherence, continuity and ending require listening; lyric discrepancies remain explicit.']}
        if retake_authorization is not None:
            receipt['vocal_retake_authorization']=retake_authorization
        if request.get('vocal_arrangement') is not None:
            receipt['vocal_arrangement']=request['vocal_arrangement']
            receipt['emitted_lyrics']=request['lyrics']
            receipt['emitted_caption']=request['caption']
            receipt['vocal_multivoice']={'caption_tokens':request.get('multivoice_caption_tokens'),
                'warnings':request.get('multivoice_warnings',[]),
                'gender_report':request.get('multivoice_gender_report')}
            for limitation in request.get('multivoice_limitations',[]):
                receipt['limitations'].append(limitation)
        save('receipt.json',receipt)
        return receipt
    except BaseException as exc:
        try:
            save('failure.json',{'error_type':type(exc).__name__,'message':str(exc),'audition_approved':False})
        except BaseException as save_exc:
            raise exc from save_exc
        raise
    finally:os.close(directory)
