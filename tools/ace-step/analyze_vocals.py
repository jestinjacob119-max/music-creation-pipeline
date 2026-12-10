"""Offline corroboration: separate vocals, blind ASR, and diagnostic pitch tracks."""
import datetime
import json
import os
from pathlib import Path
import time
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
BASE = Path(__file__).resolve().parents[2] / 'engine'
DEMUCS = Path('/Users/jestin/.cache/huggingface/hub/models--adefossez--HTDemucs/snapshots/cbc8a9b1a87023b7fd74e7b3412e6321c0eab003/955717e8.safetensors')
WHISPER = Path('/Users/jestin/.cache/huggingface/hub/models--Systran--faster-whisper-medium.en/snapshots/a29b04bd15381511a9af671baec01072039215e3')


def main():
    start = time.monotonic()
    import numpy as np
    import torch
    import soundfile as sf
    from scipy.signal import resample_poly, correlate, find_peaks
    from math import gcd
    from safetensors import safe_open
    from demucs.hf import load_safetensors_model
    from demucs.apply import apply_model
    torch.set_num_threads(6)
    result = json.loads((BASE/'result.json').read_text())
    path = Path(result['audio'][0]['path'])
    x, sr = sf.read(str(path), always_2d=True, dtype='float32')
    with safe_open(str(DEMUCS), framework='pt') as file:
        if file.metadata()['klass'] != 'demucs.htdemucs.HTDemucs':
            raise RuntimeError('Unexpected separator model class')
    model = load_safetensors_model(DEMUCS)
    model.eval()
    common = gcd(sr, model.samplerate)
    mix = torch.from_numpy(resample_poly(x.T, model.samplerate//common, sr//common, axis=-1).astype('float32'))
    ref = mix.mean(0)
    center, scale = ref.mean(), ref.std()
    with torch.inference_mode():
        estimate = apply_model(model, ((mix-center)/scale)[None], device='cpu',
                               shifts=0, split=True, overlap=0.25, progress=True)[0]
        estimate = estimate * scale + center
    vocal = estimate[model.sources.index('vocals')].cpu().numpy()
    out = BASE / 'derived-analysis'
    out.mkdir(exist_ok=True)
    sf.write(str(out/'vocals.wav'), vocal.T, model.samplerate, subtype='PCM_24')
    print('SEPARATED',float(np.sqrt(np.mean(vocal*vocal))),flush=True)
    del model, estimate
    from faster_whisper import WhisperModel
    asr = WhisperModel(str(WHISPER),device='cpu',compute_type='int8',cpu_threads=6,local_files_only=True)
    segments, info = asr.transcribe(str(out/'vocals.wav'), language='en', beam_size=5, temperature=0.0,
                                   word_timestamps=True, condition_on_previous_text=False,
                                   initial_prompt=None, vad_filter=False,
                                   hallucination_silence_threshold=1.0)
    transcript=[]
    for s in segments:
        transcript.append({'start':s.start,'end':s.end,'text':s.text,
                           'avg_logprob':s.avg_logprob,'no_speech_prob':s.no_speech_prob,
                           'words':[{'word':w.word,'start':w.start,'end':w.end,'probability':w.probability} for w in (s.words or [])]})
    print('TRANSCRIPT',' '.join(s['text'] for s in transcript),flush=True)
    # Diagnostic autocorrelation, not an authored score or a singing classifier.
    mono = resample_poly(vocal.mean(axis=0), 160, 441)
    frame, hop = 2048, 160
    f0, probability = [], []
    for offset in range(0, len(mono)-frame+1, hop):
        chunk = mono[offset:offset+frame].astype('float64')
        chunk -= chunk.mean()
        if np.sqrt(np.mean(chunk*chunk)) < 0.01:
            f0.append(float('nan')); probability.append(0.0); continue
        chunk *= np.hanning(frame)
        corr = correlate(chunk, chunk, mode='full', method='fft')[frame-1:]
        corr /= max(corr[0], 1e-12)
        peaks, _ = find_peaks(corr[20:201], height=0.6)
        if len(peaks):
            lag = int(peaks[np.argmax(corr[peaks+20])]+20)
            f0.append(16000.0/lag); probability.append(float(corr[lag]))
        else:
            f0.append(float('nan')); probability.append(0.0)
    f0, probability = np.array(f0), np.array(probability)
    voiced = np.isfinite(f0)
    rows=[]
    for a,b in [(0,5),(5,10),(10,15),(15,20),(20,25),(25,30)]:
        m=(np.arange(len(f0))*.01>=a)&(np.arange(len(f0))*.01<b)&np.isfinite(f0)&(probability>=0.6)
        hz=f0[m]
        midi=69+12*np.log2(hz/440) if hz.size else np.array([])
        rows.append({'start':a,'end':b,'periodic_frames_autocorrelation_ge_0_6':int(m.sum()),
                     'periodic_seconds':float(m.sum()*.01),
                     'median_f0_hz':float(np.median(hz)) if hz.size else None,
                     'pitch_10_90_range_semitones':float(np.percentile(midi,90)-np.percentile(midi,10)) if midi.size else None})
    np.savez_compressed(out/'pitch.npz',f0=f0,voiced=voiced,probability=probability)
    report={'checked_at':datetime.datetime.now().astimezone().isoformat(),'audio_path':str(path),
            'separator_checkpoint':str(DEMUCS),'asr_checkpoint':str(WHISPER),'new_downloads':False,
            'vocal_stem':str(out/'vocals.wav'),'asr_segments':transcript,'pitch_windows':rows,
            'limitations':['Source separation can leak accompaniment and produce artifacts.','ASR is fallible on singing and was not prompted with expected lyrics.','Pitch tracking on estimated vocals is corroboration only, not listening or score-alignment approval.'],
            'audition_status':'PENDING','elapsed_seconds':time.monotonic()-start}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PITCH',json.dumps(rows),flush=True)
    print('ELAPSED',report['elapsed_seconds'],flush=True)

if __name__ == '__main__':
    main()
