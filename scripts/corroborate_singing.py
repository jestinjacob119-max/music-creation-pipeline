"""Corroborate both real sung outputs with cached local separation and a second ASR."""
from pathlib import Path
import json
import os
import sys
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from music_pipeline.engines.singing import _helper, ANALYZER, RUNTIME_MANIFEST
from music_pipeline.delivery import _open_directory
Q=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qualification-90f4c3c778')
long=json.loads((Q/'four-minute-sung-result.json').read_text())
jobs=[Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Singing-9fcae11427/job'),Path(long['evidence']['engine_receipt']).parent]
analyzer_sha256=json.loads(RUNTIME_MANIFEST.read_text())['analyze_vocals_sha256']
rows=[]
for job in jobs:
    target=job/'engine/derived-analysis'
    if target.exists():
        if not (target/'report.json').is_file():raise RuntimeError('Preserve incomplete prior corroboration')
    else:
        fd=_open_directory(job)
        try:_helper(Path('/opt/anaconda3/bin/python3'),ANALYZER,fd,{'BASE':'engine'},'vocal-corroboration.log',900,expected_sha256=analyzer_sha256)
        finally:os.close(fd)
    report=json.loads((target/'report.json').read_text())
    rows.append({'job':str(job),'report':str(target/'report.json'),'transcript':' '.join(row['text'] for row in report['asr_segments']),
                 'pitch_windows':report['pitch_windows'],'limitations':report['limitations']})
    (Q/'vocal-corroboration.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('CORROBORATED_NOT_AUDITIONED',job,flush=True)
assert len(rows)==2
