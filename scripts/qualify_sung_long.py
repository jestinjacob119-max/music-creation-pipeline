"""Real four-minute local singing via the resumable coordinator, no audio fixtures."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from music_pipeline.coordinator import new_run
Q=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qualification-90f4c3c778')
brief=json.loads((Q/'four-minute-sung-brief.json').read_text())
lyrics=(Q/'four-minute-lyrics.txt').read_text()
result=new_run(brief,Q/'sung-runs',lyrics=lyrics)
(Q/'four-minute-sung-result.json').write_text(json.dumps(result,indent=2)+'\n')
print('LONG_SUNG_STATE',result['state'],flush=True)
print('LONG_SUNG_PREVIEW',result['evidence'].get('preview'),flush=True)
print('LONG_SUNG_RUN',result['_path'],flush=True)
