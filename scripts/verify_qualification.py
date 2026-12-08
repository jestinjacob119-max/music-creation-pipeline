"""Read actual WAV packages; no inference or listening claim is performed."""
from pathlib import Path
import array
import json
import math
import re
import subprocess
import sys
import uuid

PROJECT=Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
from music_pipeline.coordinator import _preview_hashes
from music_pipeline.engines.instrumental import CANONICAL_CONFIG


def verify_package(package,expected_duration):
    package=Path(package);hashes=_preview_hashes(package)
    description=(package/'Description.md').read_text(encoding='utf-8')
    tags=(package/'Tags.md').read_text(encoding='utf-8')
    words=len(description.split())
    if not 170<=words<=190 or re.search(r'^\s*#|```|<[^>]+>',description,re.M):raise ValueError('Description violates plain-text/word contract')
    if not tags.strip() or any(not item.strip() for item in tags.strip().split(',')) or '\n' in tags.strip():raise ValueError('Tags violate comma-separated plain-text contract')
    production=json.loads((package/'production.json').read_bytes())
    if production['audio_sha256']!=hashes['music.wav']:raise ValueError('Package audio differs from its production receipt')
    ffmpeg=json.loads(CANONICAL_CONFIG.read_bytes())['ffmpeg']['path'];ffprobe=str(Path(ffmpeg).with_name('ffprobe'))
    probe=subprocess.run([ffprobe,'-v','error','-show_format','-show_streams','-of','json',str(package/'music.wav')],check=True,capture_output=True,text=True,timeout=60)
    details=json.loads(probe.stdout);audio=[row for row in details['streams'] if row['codec_type']=='audio']
    if len(audio)!=1:raise ValueError('Expected one audio stream')
    stream=audio[0];duration=float(details['format']['duration'])
    if stream['channels']!=2 or stream['sample_rate']!='48000' or abs(duration-expected_duration)>.01 or stream['codec_name'] not in {'pcm_s16le','pcm_s24le'}:raise ValueError('Delivered format/duration differs')
    child=subprocess.Popen([ffmpeg,'-v','error','-nostdin','-i',str(package/'music.wav'),'-f','f32le','-acodec','pcm_f32le','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    assert child.stdout is not None and child.stderr is not None
    count=0;peak=0.;squares=0.;finite=True;last=array.array('f')
    try:
        while True:
            raw=child.stdout.read(65536)
            if not raw:break
            samples=array.array('f');samples.frombytes(raw)
            if sys.byteorder!='little':samples.byteswap()
            finite=finite and all(math.isfinite(value) for value in samples)
            peak=max(peak,max(map(abs,samples),default=0.));squares+=sum(value*value for value in samples);count+=len(samples)
            last=(last+samples)[-4800:]
        error=child.stderr.read().decode(errors='replace');code=child.wait(timeout=180)
    except BaseException:
        child.kill();child.wait();raise
    finally:
        child.stdout.close();child.stderr.close()
    if code or not finite or not 0<peak<1 or not count:raise ValueError('Actual WAV decoding/sample check failed: '+error)
    actual_frames=count//2
    if abs(actual_frames/48000-expected_duration)>.01:raise ValueError('Decoded sample duration differs')
    tail=max(map(abs,last),default=0.)
    return {'package':str(package),'decoded':True,'finite_samples':finite,'duration_seconds':duration,
        'sample_rate':48000,'channels':2,'codec':stream['codec_name'],'decoded_frames':actual_frames,
        'peak_amplitude':peak,'rms_amplitude':math.sqrt(squares/count),'last_50ms_peak':tail,
        'description_words':words,'tags':[item.strip() for item in tags.strip().split(',')],
        'files':hashes,'bytes':(package/'music.wav').stat().st_size,'audition_approved':False,
        'scope':'Actual delivered bytes and diagnostics only; no human listening or genre-quality inference.'}


def main():
    q=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qualification-90f4c3c778')
    prior=json.loads((q/'instrumental-results.json').read_bytes())
    cases=[{'id':row['id'],'package':row['package'],'duration':26,'model_receipt':row['model_receipt']} for row in prior]
    states=[('instrumental-four-minute',q/'instrumental-four-minute/runs/run-8458d9354726',240),
            ('sung-four-minute-first',q/'sung-runs/run-b68b00c3ccc2',240)]
    for identifier,path,duration in states:
        state=json.loads((path/'state.json').read_bytes())
        cases.append({'id':identifier,'package':state['evidence']['preview'],'duration':duration,'engine_receipt':state['evidence']['engine_receipt']})
    cases.extend([{'id':'verse-chorus','package':str(q/'verse-chorus-60s'),'duration':60},
        {'id':'sung-four-minute-repair-rejected','package':str(q/'four-minute-sung-repair-02'),'duration':240},
        {'id':'orchestral-paired-A','package':'/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qwen9B-Paired-584f227e52/A','duration':26},
        {'id':'orchestral-paired-B','package':'/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qwen9B-Paired-584f227e52/B','duration':26}])
    if len(cases)!=9 or len({row['id'] for row in cases})!=9:raise ValueError('Qualification inventory does not reconcile')
    results=[]
    for case in cases:
        report={**case,**verify_package(case['package'],case['duration'])};results.append(report)
        print('VERIFIED',case['id'],report['duration_seconds'],report['description_words'],flush=True)
    for row in results:
        if row['id'].startswith('sung-four-minute'):
            receipt_path=Path(row.get('engine_receipt',q/'sung-repair-02/receipt.json'))
            receipt=json.loads(receipt_path.read_bytes());row.update(lyric_fidelity=receipt['lyric_fidelity'],asr_word_edits=receipt['asr']['word_edit_distance'])
    verse=json.loads((PROJECT/'docs/evidence/singing-verse-chorus.json').read_bytes())
    for row in results:
        if row['id']=='verse-chorus':row.update(asr_word_edits=verse['word_edit_distance'],reference_words=verse['reference_word_count'])
    evidence={'status':'TECHNICAL_ARTIFACTS_VERIFIED_NOT_FULL_SCOPE_ACCEPTED','count':len(results),'packages':results,
        'human_auditions':0,'long_sung_lyric_fidelity':'UNMET','repair_policy':'Budget exhausted; retain first long take, never silently replace it with the worse repair.'}
    target=PROJECT/'docs/evidence'/('qualification-'+uuid.uuid4().hex+'.json')
    with target.open('x',encoding='utf-8') as file:json.dump(evidence,file,indent=2,ensure_ascii=False);file.write('\n')
    print('QUALIFICATION_EVIDENCE',target,flush=True)

if __name__=='__main__':main()
