"""Bounded musical choices compiled to the installed renderer's real JSON schema."""
from __future__ import annotations
import copy
import math
from typing import Any, TypedDict


class Section(TypedDict):
    id: str
    start_bar: int
    bars: int
    intent: str

from ..contracts import validate_brief, duration_matches

CHORDS = {
    'C':[48,52,55], 'Dm':[50,53,57], 'Em':[52,55,59], 'F':[53,57,60],
    'G':[55,59,62], 'Am':[57,60,64], 'Bb':[46,50,53], 'D':[50,54,57],
    'Cmaj7':[48,52,55,59], 'Dm7':[50,53,57,60], 'Em7':[52,55,59,62],
    'Fmaj7':[53,57,60,64], 'G7':[55,59,62,65]}
RHYTHMS: dict[str, tuple[int, list[tuple[float, float]]]] = {
    'spacious_quarters':(4,[(i*2,1.4) for i in range(8)]),
    'eighths_with_rest':(2,[(0,.4),(.5,.7),(1.5,.4),(2,.7),(3,.4),(3.5,.7),(4.5,1),(6,1.2)]),
    'syncopated':(2,[(0,.5),(.75,.5),(1.5,.7),(2.5,.5),(3.25,.5),(4,.9),(5.5,.5),(6.5,1)])}
INSTRUMENTS = {'folk':[73,24,32], 'orchestral':[40,46,42], 'jazz':[71,0,32], 'electronic':None}


CHOICE_FIELDS = {'title','tempo_hint','motif','chords','rhythm_id','development','source_ids'}


def validate_choice(choice, *, allowed_source_ids=None):
    """Validate only musical data; no model-produced programs or paths are accepted."""
    if not isinstance(choice,dict) or set(choice) != CHOICE_FIELDS:
        raise ValueError('Musical choice fields must match the exact bounded schema')
    title=choice['title']
    if not isinstance(title,str) or not 1 <= len(title.strip()) <= 80 or any(ord(c)<32 for c in title):
        raise ValueError('Invalid title')
    tempo=choice['tempo_hint']
    if type(tempo) not in (int,float) or not math.isfinite(tempo) or not 30 <= tempo <= 240:
        raise ValueError('Invalid tempo hint')
    pitches=choice['motif']
    if not isinstance(pitches,list) or len(pitches)!=8 or any(type(p) is not int or not 60<=p<=84 for p in pitches):
        raise ValueError('Exactly eight integer pitches in 60..84 are required')
    chords=choice['chords']
    if not isinstance(chords,list) or not 4<=len(chords)<=8 or any(not isinstance(c,str) or c not in CHORDS for c in chords):
        raise ValueError('Expected 4..8 supported chord identifiers')
    if not isinstance(choice['rhythm_id'],str) or choice['rhythm_id'] not in RHYTHMS:
        raise ValueError('Unsupported rhythm pattern')
    if choice['development'] not in ('fragment','augment','octave_return'):
        raise ValueError('Unsupported development')
    sources=choice['source_ids']
    if not isinstance(sources,list) or len(sources)>8 or any(not isinstance(s,str) or not s or len(s)>100 for s in sources):
        raise ValueError('Invalid source identifiers')
    if len(set(sources))!=len(sources) or (allowed_source_ids is not None and not set(sources)<=set(allowed_source_ids)):
        raise ValueError('Unknown or repeated cited sources')
    return copy.deepcopy(choice)


def compile_score(brief, choice, *, plan=None, orchestration=False, controls=None):
    """Choose notes musically; compute all event arithmetic in tools, not an LLM."""
    brief = validate_brief(brief)
    if type(orchestration) is not bool:
        raise ValueError("Explicit boolean orchestration control required")
    if orchestration and brief["genre_or_tradition"] != "orchestral":
        raise ValueError("Measured ensemble projection is qualified only for the orchestral route")
    choice = validate_choice(choice)
    if plan is not None:
        from ..planning import validate_plan
        plan = validate_plan(plan)
    allowed_locked={'_user_locked_tuning','_user_locked_meter','_user_locked_tempo'}
    if any(key.startswith('_user_locked_') and key not in allowed_locked for key in brief):
        raise ValueError('Locked control is not implemented by this compiler')
    if brief.get('_user_locked_tuning' ,'12TET') != '12TET':
        raise ValueError('Requested tuning is not supported by this compiler')
    if brief.get('_user_locked_meter',[4,4]) != [4,4]:
        raise ValueError('Requested meter is not yet qualified by this compiler')
    genre = brief['genre_or_tradition']
    from ..specialist_controls import validate_controls
    controls = validate_controls(controls, genre)
    if controls and controls['arrangement']['lead_handoff'] != 'none' and not orchestration:
        raise ValueError('Specialist handoff requires qualified orchestral projection')
    duration = brief['duration']
    if genre not in INSTRUMENTS:
        raise ValueError('Tradition is not qualified by this instrumental compiler')
    if brief['instrumental_vs_sung'] != 'instrumental':
        raise ValueError('Instrumental compiler cannot supply sung lyrics')
    if not 10 <= duration <= 1800:
        raise ValueError('Qualified instrumental duration is 10..1800 seconds')
    tail = 2.0
    locked = brief.get('_user_locked_tempo')
    if locked is not None and (type(locked) not in (int,float) or not math.isfinite(locked) or not 30<=locked<=240):
        raise ValueError('Unsupported locked tempo')
    if brief.get('schema_version') == 2:
        bpm = locked if locked is not None else choice['tempo_hint']
        low, high = brief['duration_range']
        candidates = [count for count in range(4, 513)
                      if (count < 16 or count % 4 == 0) and low <= count*240/bpm+tail <= high]
        if not candidates:
            raise ValueError('No complete musical phrase fits the requested tempo and duration_range')
        bars = min(candidates, key=lambda count: (abs(count*240/bpm+tail-duration), count))
    else:
        bars = max(4, int(round((duration-tail)*choice['tempo_hint']/240)))
        if bars >= 16:
            bars = max(16,int(round(bars/4))*4)
        if locked is not None:
            exact_bars=(duration-tail)*locked/240
            if not math.isclose(exact_bars,round(exact_bars),abs_tol=1e-9) or exact_bars<4:
                raise ValueError('Locked tempo and duration do not fit whole 4/4 bars plus release tail')
            bars=int(round(exact_bars))
        bpm = bars*240/(duration-tail)
    if not 30 <= bpm <= 300 or bars>512:
        raise ValueError('Requested duration cannot fit supported clock limits')
    sections: list[Section]=[]
    lengths = None
    if plan is not None:
        from ..planning import section_lengths
        lengths = section_lengths(bars, plan)
    for index,name in enumerate(('opening','contrast','return','ending')):
        start = sum(lengths[:index]) if lengths else index*bars//4
        end = start+lengths[index] if lengths else (index+1)*bars//4
        sections.append({'id':name,'start_bar':start,'bars':end-start,
                         'intent':['state the idea','change support and phrasing','return with development','release the question'][index]})
    score: dict[str, Any]={'schema':'music-production/v1','title':choice['title'],'version':'1.0.r1',
           'brief':brief['subject_emotional_journey']+'; direction: '+genre,
           'clock':{'bars':bars,'meter':[4,4],'tempo':[[0,bpm]],'tail_seconds':tail},
           'sections':sections,'tracks':[],
           'mix':{'chain':'bus','rules':2,'target_lufs':-18},
           'plan':{'identity':'Original bounded motif with deliberate section contrasts',
                   'high_point':{'section':'return','means':'register, support and phrasing'},
                   'sections':[{'section':s['id'],'leads':'lead','differs':s['intent']} for s in sections]},
           'harmony':[],'decisions':['Source heuristics are contextual, not universal musical bans.']}
    if plan is not None:
        score['plan']['high_point'] = {'section':plan['high_point'], 'means':'section-specific note velocity, not a listening judgment'}
        score['decisions'].append('Bounded PLAN reason (reference data): '+plan['reason'])
        score['decisions'].append('Bounded PLAN ending: '+plan['ending'])
    if genre=='orchestral':score['mix']['dynamics']='wide'
    programs=INSTRUMENTS[genre]
    for index,(name,role,level,pan) in enumerate((('lead','melody',-22,0),('harmony','harmony',-29,-.2),('bass','bass',-28,.1))):
        track: dict[str, Any]={'id':name,'name':name,'role':role,'engine':'synth' if programs is None else 'soundfont',
               'program':0 if programs is None else programs[index],'bank':0,'drums':False,
               'range':[24,108],'notes':[],'performance':{'notes':{}},
               'mix':{'level_dbfs':level,'pan':pan,'highpass':25 if name=='bass' else 60,
                      'lowpass':15000,'reverb_db':-23 if name=='bass' else -18}}
        if programs is None:track['synth']={'preset':['pluck','trance_pad','sub_bass'][index]}
        score['tracks'].append(track)
    lead,harmony,bass=score['tracks']
    performance_end=bars*4-4 if genre=='orchestral' and duration>=120 else bars*4
    if performance_end<bars*4:
        score['decisions'].append('Reserve the final written bar for the long orchestral samples and reverb to release; total clock and locked tempo remain unchanged.')
    def add(track,on,pitch,length,velocity,phrase):
        if on>=performance_end:return
        length=min(length,performance_end-on)
        if plan is not None:
            velocity += 7 if phrase==plan['high_point'] else -3
            if phrase=='ending' and plan['ending']=='taper':
                ending_start=sections[-1]['start_bar']*4
                progress=(on-ending_start)/max(1,performance_end-ending_start)
                velocity=round(velocity*(1-.65*max(0,min(1,progress))))
            velocity=max(1,min(127,velocity))
        ident=track['id']+'_'+str(len(track['notes']))
        track['notes'].append({'id':ident,'on':on,'duration':length,'pitch':int(pitch),'phrase':phrase})
        if controls and track['id']=='lead':track['notes'][-1]['melodic_owner']=True
        track['performance']['notes'][ident]={'velocity':int(velocity),'timing_ms':0,'gate':.9}
    phrase_bars,pattern=RHYTHMS[choice['rhythm_id']]
    starts = ([(bar,s) for s in sections for bar in range(s['start_bar'],s['start_bar']+s['bars'],phrase_bars)]
              if plan is not None else [(bar,next(s for s in sections if s['start_bar']<=bar<s['start_bar']+s['bars'])) for bar in range(0,bars,phrase_bars)])
    for start_bar,section in starts:
        motif=list(choice['motif'])
        positions=pattern
        if section['id']=='contrast' and choice['development']=='fragment':
            motif=motif[:4];positions=pattern[:4]
        if section['id']=='return' and choice['development']=='octave_return':
            motif=[pitch+12 for pitch in motif]
        for index,((offset,length),pitch) in enumerate(zip(positions,motif)):
            if section['id']=='ending' and start_bar>=bars-1 and index>3:continue
            velocity=68+[0,4,7,10,8,5,2,0][index]
            if plan is None:
                if section['id']=='contrast':velocity-=7
                if section['id']=='return':velocity+=5
            on=start_bar*4+offset
            if section['id']=='return' and choice['development']=='augment':length*=1.4
            if plan is not None:
                section_end=(section['start_bar']+section['bars'])*4
                if on>=section_end:continue
                length=min(length,section_end-on)
            add(lead,on,pitch,length,velocity,section['id'])
    for bar in range(bars):
        selected=controls['harmony'] if controls else {'chords':choice['chords'],'change_every_bars':2,'voicing':'close'}
        symbol=selected['chords'][(bar//selected['change_every_bars'])%len(selected['chords'])]
        notes=list(CHORDS[symbol])
        if selected['voicing']=='open':notes=[pitch+(12 if index%2 else 0) for index,pitch in enumerate(notes)]
        score['harmony'].append({'bar':bar+1,'beat':0,'symbol':symbol})
        section=next(s for s in sections if s['start_bar']<=bar<s['start_bar']+s['bars'])
        if genre in {'folk','electronic'}:
            for index in range(4):add(harmony,bar*4+index,notes[index%len(notes)],.8,52+(index%2)*5,section['id'])
        else:
            for pitch in notes:add(harmony,bar*4,pitch,3.5,54,section['id'])
        root=notes[0]-12
        add(bass,bar*4,root,1.7,62,section['id'])
        add(bass,bar*4+2,root+(7 if bar%2 else 12),1.4,56,section['id'])
    if genre=='jazz':
        for track in score['tracks']:track['performance']['swing']={'ratio':.6,'unit':.5}
    if orchestration:
        from ..orchestration import orchestrate
        score = orchestrate(score, high_point=plan['high_point'] if plan else 'return',
                            lead_handoff=controls['arrangement']['lead_handoff'] if controls else None)
    if controls:
        from ..specialist_controls import apply_controls
        score = apply_controls(score, controls)
        reached=min(len(controls['harmony']['chords']),math.ceil(bars/controls['harmony']['change_every_bars']))
        score['specialist_resolutions']['unreached_harmonic_cells']=list(range(reached,len(controls['harmony']['chords'])))
    return copy.deepcopy(score)

# Trusted operator/runtime configuration, never supplied by model output.
from pathlib import Path
from ..runtime import get_runtime


def __getattr__(name: str) -> Path:
    attr = {
        'STUDIO': 'studio_script',
        'RUNTIME_PYTHON': 'runtime_python',
        'CANONICAL_CONFIG': 'renderer_config',
    }.get(name)
    if attr is None:
        raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
    return getattr(get_runtime(), attr)


def _runtime_setting(name: str, attr: str) -> Path:
    override = globals().get(name)
    return override if isinstance(override, Path) else getattr(get_runtime(), attr)


def render_choices(brief, choice, workdir, *, config_path=None, plan=None, orchestration=False, controls=None):
    """Compile, validate and render in a fresh job, independently decoding its WAV."""
    import hashlib
    import json
    import os
    import subprocess
    import time
    from ..delivery import _open_directory
    get_runtime().assert_unchanged()
    studio = _runtime_setting('STUDIO', 'studio_script')
    runtime_python = _runtime_setting('RUNTIME_PYTHON', 'runtime_python')
    if config_path is None:
        config_path = _runtime_setting('CANONICAL_CONFIG', 'renderer_config')
    score = compile_score(brief,choice,plan=plan,orchestration=orchestration,controls=controls)
    workdir = Path(workdir).absolute()
    parent_fd = _open_directory(workdir.parent)
    try:
        os.mkdir(workdir.name, mode=0o700, dir_fd=parent_fd)
        job_fd = os.open(workdir.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent_fd)
    finally:
        os.close(parent_fd)
    try:
        fd = os.open('score.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=job_fd)
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(score,stream,ensure_ascii=False,allow_nan=False,indent=2)
            stream.write('\n');stream.flush();os.fsync(stream.fileno())
    finally:
        os.close(job_fd)
    started = time.monotonic()
    config_path = Path(config_path).absolute()
    config = json.loads(config_path.read_text())
    commands = [
        [str(runtime_python),str(studio),'doctor','--config',str(config_path)],
        [str(runtime_python),str(studio),'validate',str(workdir/'score.json')],
        [str(runtime_python),str(studio),'render',str(workdir/'score.json'),'--config',str(config_path),'--output',str(workdir/'render')]]
    execution = []
    env = dict(os.environ)
    env.pop('PYTHONPATH',None)
    for index,command in enumerate(commands):
        result = subprocess.run(command,cwd=studio.parent,env=env,capture_output=True,text=True,timeout=900)
        (workdir/f'tool-{index}.log').write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
        execution.append({'command':command,'exit_code':result.returncode})
        if result.returncode:
            raise RuntimeError('Local renderer failed; inspect '+str(workdir/f'tool-{index}.log'))
    rendered = workdir/'render'
    report = json.loads((rendered/'report.json').read_text())
    if report.get('status') != 'TECHNICAL_PASS_AUDITION_PENDING' or not all(report.get('checks',{}).values()):
        raise ValueError('Renderer did not report a complete technical pass')
    wav = rendered/'master.wav'
    ffmpeg = config['ffmpeg']['path']
    ffprobe = str(Path(ffmpeg).with_name('ffprobe'))
    probe = subprocess.run([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(wav)],capture_output=True,text=True,check=True,timeout=60)
    details = json.loads(probe.stdout)
    audio_stream = next(row for row in details['streams'] if row['codec_type']=='audio')
    subprocess.run([ffmpeg,'-v','error','-nostdin','-i',str(wav),'-f','null','-'],capture_output=True,check=True,timeout=120)
    seconds = float(details['format']['duration'])
    planned = score['clock']['bars']*240/score['clock']['tempo'][0][1]+score['clock']['tail_seconds']
    if abs(seconds-planned) > .01:
        raise ValueError('Actual WAV differs from the planned score clock')
    if not duration_matches(brief,seconds) or audio_stream['sample_rate']!='48000' or audio_stream['channels']!=2 or audio_stream['codec_name']!='pcm_s24le':
        raise ValueError('Actual WAV differs from duration or output format contract')
    import stat
    wav_dir = _open_directory(wav.parent)
    try:
        wav_fd = os.open(wav.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=wav_dir)
        with os.fdopen(wav_fd, 'rb') as wav_stream:
            if not stat.S_ISREG(os.fstat(wav_stream.fileno()).st_mode):
                raise ValueError('Rendered WAV must be a regular file')
            wav_sha256 = hashlib.file_digest(wav_stream, 'sha256').hexdigest()
    finally:
        os.close(wav_dir)
    receipt={'status':'TECHNICAL_PASS_AUDITION_PENDING','route':'note_authored','planned_duration_seconds':planned,
             'wav':str(wav),'score':str(workdir/'score.json'),'midi':str(rendered/'composition.mid'),
             'report':str(rendered/'report.json'), 'audition_approved':False,
             'audio':{'duration':seconds,'sample_rate':int(audio_stream['sample_rate']),'channels':audio_stream['channels'],'codec':audio_stream['codec_name'],'decoded':True,
                      'bytes':wav.stat().st_size,'sha256':wav_sha256},
             'runtime_seconds':time.monotonic()-started,'executions':execution,'bounded_plan':plan,'orchestration':orchestration,
             'runtime':{'python':str(runtime_python),'studio_sha256':hashlib.sha256(studio.read_bytes()).hexdigest(),
                        'config_path':str(config_path),'config_sha256':hashlib.sha256(config_path.read_bytes()).hexdigest(),
                        'soundfont_sha256':config['soundfont']['sha256']},
             'limitations':['General-MIDI/builtin synth fixture; timbre and genre adherence require listening.','No score-controlled singing.']}
    if controls is not None:
        receipt['specialist_controls']=score['specialist_controls']
        receipt['specialist_resolutions']=score['specialist_resolutions']
        receipt['score_sha256']=hashlib.sha256((workdir/'score.json').read_bytes()).hexdigest()
    if orchestration:
        from ..sounds import CATALOGUE
        receipt['runtime']['sounds_catalogue_path'] = str(CATALOGUE)
        receipt['runtime']['sounds_catalogue_sha256'] = hashlib.sha256(CATALOGUE.read_bytes()).hexdigest()
        receipt['limitations'].append('Finite deterministic eight-part palette projection, not independent arrangement-model or listening approval.')
    with (workdir/'receipt.json').open('x',encoding='utf-8') as stream:json.dump(receipt,stream,indent=2)
    return receipt
