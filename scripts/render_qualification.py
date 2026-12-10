"""Render the four previously captured actual 9B decisions through the coordinator."""
from pathlib import Path
import hashlib
import json
import sys
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from music_pipeline.coordinator import new_run
Q=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qualification-90f4c3c778')
manifest=json.loads((Q/'qualification.json').read_text())
results=[]
for case in manifest['cases']:
    brief=json.loads(Path(case['brief']).read_text())
    choice=json.loads(Path(case['choice']).read_text())
    captured=json.loads(Path(case['model_receipt']).read_text())
    assert captured['status']=='VALIDATED_BOUNDED_CHOICES' and captured['choice']==choice
    run=new_run(brief,Path(case['brief']).parent/'runs',choices=choice)
    assert run['state']=='AUDITION_PENDING'
    package=Path(run['evidence']['preview'])
    row={'id':case['id'],'run':run['_path'],'package':str(package),'model_receipt':case['model_receipt'],
         'model_attempts':len(captured['attempts']),'state':run['state'],
         'description_words':len((package/'Description.md').read_text().split()),
         'wav_sha256':hashlib.sha256((package/'music.wav').read_bytes()).hexdigest()}
    results.append(row)
    (Q/'instrumental-results.json').write_text(json.dumps(results,indent=2)+'\n')
    print('VERIFIED_RENDER',case['id'],str(package/'music.wav'),flush=True)
assert len(results)==4 and len({row['id'] for row in results})==4
print('ALL_FOUR_RENDERED_AUDITION_PENDING',flush=True)
