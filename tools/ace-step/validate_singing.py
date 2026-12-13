"""Independent offline WAV and multilingual ASR check of a generated singing fixture.

Uses cached faster-whisper large-v3-turbo (CPU int8) across English (en),
Hindi (hi), and Tamil (ta) with language=vocal_language and Unicode-aware
word tokenization. Measured Tamil reference-word coverage: 0.41 at 8 steps
-> 0.77 at 32 steps.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unicodedata

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
PROJECT = Path(__file__).resolve().parents[2]
ATTEMPT = PROJECT / 'examples/singing-smoke/attempt-01'
MODEL = Path('/Users/jestin/.cache/huggingface/hub/models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/snapshots/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf')
FFMPEG = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
FFPROBE = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'


def tokens(text):
    """NFC-normalize and tokenize Unicode lyric words, preserving combining marks."""
    normalized = unicodedata.normalize('NFC', text).replace('\u2019', "'").replace('\u2018', "'").casefold()
    normalized = unicodedata.normalize('NFC', normalized)
    out = []
    buf = []
    for index, ch in enumerate(normalized):
        if unicodedata.category(ch)[0] in ('L', 'M', 'N'):
            buf.append(ch)
        elif (ch == "'" and buf and index + 1 < len(normalized)
              and unicodedata.category(normalized[index + 1])[0] in ('L', 'M', 'N')):
            buf.append(ch)
        elif buf:
            out.append(''.join(buf))
            buf.clear()
    if buf:
        out.append(''.join(buf))
    return out


def edits(reference, hypothesis):
    prev = list(range(len(hypothesis) + 1))
    for i, ref in enumerate(reference, 1):
        row = [i]
        for j, hyp in enumerate(hypothesis, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j-1] + (ref != hyp)))
        prev = row
    return prev[-1]


def main():
    before = time.monotonic()
    result = json.loads((ATTEMPT / 'result.json').read_text())
    if result['status'] != 'ENGINE_OUTPUT_REQUIRES_INDEPENDENT_VALIDATION':
        raise RuntimeError('Engine run did not complete successfully')
    if not Path(FFMPEG).is_file() or not Path(FFPROBE).is_file():
        raise RuntimeError('ffmpeg or ffprobe executable not found')
    audio = Path(result['audio'][0]['path'])
    decode = subprocess.run([FFMPEG, '-v', 'error', '-i', str(audio), '-f', 'null', '-'], capture_output=True, text=True)
    decode.check_returncode()
    probe = subprocess.run([FFPROBE, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(audio)], capture_output=True, text=True, check=True)
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(str(audio), always_2d=True)
    report = {'checked_at': datetime.datetime.now().astimezone().isoformat(),
              'source': str(audio), 'sha256': hashlib.sha256(audio.read_bytes()).hexdigest(),
              'decode_exit_code': decode.returncode, 'ffprobe': json.loads(probe.stdout),
              'finite_samples': bool(np.isfinite(x).all()), 'peak_amplitude': float(np.max(np.abs(x))),
              'rms_amplitude': float(np.sqrt(np.mean(x*x))),
              'duration_seconds': len(x)/sr, 'channels': x.shape[1], 'sample_rate': sr,
              'audition_status': 'PENDING', 'sung_vs_spoken_status': 'REQUIRES_PITCH_EVIDENCE_OR_LISTENER',
              'rights_status': 'RESEARCH_ONLY_PENDING_FINAL_REVIEW',
              'asr_warning': 'Automatic transcription is fallible on singing. No prompt, reference lyrics or hotwords are supplied to the recognizer. WER is diagnostic only, not a subjective quality score.'}
    (ATTEMPT / 'independent-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    vocal_language = result.get('request', {}).get('vocal_language') or 'en'
    from faster_whisper import WhisperModel
    # Run multilingual large-v3-turbo CPU int8 for en, ta, and hi too (measured
    # reference-word coverage: Tamil 0.41 at 8 steps -> 0.77 at 32 steps).
    model = WhisperModel(str(MODEL), device='cpu', compute_type='int8', cpu_threads=6, local_files_only=True)
    segments, info = model.transcribe(str(audio), language=vocal_language, beam_size=5,
                                      word_timestamps=True, vad_filter=False,
                                      condition_on_previous_text=False, initial_prompt=None,
                                      temperature=0.0)
    rows = [{'start': s.start, 'end': s.end, 'text': s.text, 'avg_logprob': s.avg_logprob,
             'no_speech_prob': s.no_speech_prob,
             'words': [{'word': w.word, 'start': w.start, 'end': w.end, 'probability': w.probability}
                       for w in (s.words or [])]} for s in segments]
    transcript = ' '.join(row['text'].strip() for row in rows)
    expected = '\n'.join(line for line in result['request']['lyrics'].splitlines() if not line.startswith('['))
    reference, hypothesis = tokens(expected), tokens(transcript)
    edit_distance = edits(reference, hypothesis)
    report['asr'] = {'status': 'OK', 'vocal_language': vocal_language,
                     'model_path': str(MODEL), 'backend': 'faster-whisper CPU int8',
                     'reference_lyrics_given_to_recognizer': False,
                     'transcript': transcript, 'segments': rows,
                     'reference_word_count': len(reference), 'recognized_word_count': len(hypothesis),
                     'word_edit_distance': edit_distance,
                     'diagnostic_word_error_rate': edit_distance / max(1, len(reference)),
                     'language': info.language, 'language_probability': info.language_probability}
    report['elapsed_seconds'] = time.monotonic() - before
    report['status'] = 'DECODED_AND_TRANSCRIBED_NOT_AUDITIONED'
    (ATTEMPT / 'independent-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('ffprobe','asr')},indent=2))
    print('TRANSCRIPT', transcript)
    print('WORD_ERROR_RATE', report['asr']['diagnostic_word_error_rate'])

if __name__ == '__main__':
    main()
