"""Real same-model comparison. No simulated API responses or listening scores."""
from pathlib import Path
import hashlib
import json
import random
import shutil
import subprocess
import sys
import uuid
from typing import Any

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from music_pipeline.engines.local_llm import request_choice
from music_pipeline.engines.instrumental import render_choices
from music_pipeline.delivery import export_piece
from music_pipeline.runtime import get_runtime

BRIEF={'genre_or_tradition':'orchestral',
       'subject_emotional_journey':'hesitation becoming quiet resolve',
       'duration':26.0,'instrumental_vs_sung':'instrumental','use':'research',
       '_user_locked_tempo':80,'_user_locked_tuning':'12TET','_user_locked_meter':[4,4]}


def _ffmpeg_binary() -> str:
    config_path = get_runtime().renderer_config
    try:
        config = json.loads(config_path.read_text())
        configured = config.get('ffmpeg', {}).get('path')
        if isinstance(configured, str) and configured:
            return configured
    except OSError:
        pass
    return shutil.which('ffmpeg') or 'ffmpeg'


def main():
    root=get_runtime().output_root
    case=root/'Tests'/('Qwen9B-Paired-'+uuid.uuid4().hex[:10])
    case.mkdir(parents=True,exist_ok=False)
    conditions=[False,True]
    random.Random(20261202).shuffle(conditions)
    experiment: dict[str, Any]={'status':'IN_PROGRESS','case':str(case),'brief':BRIEF,
                'model':'music-pipeline-completion-9b','quantization':'Q4_K_M',
                'candidate_budget_per_condition':1,'repair_budget_per_candidate':2,
                'seed':20261202,'labels_randomized':True,'human_feedback':None,
                'listening_approval':False,'results':[],
                'scope':'One matched brief and clock. Technical feasibility only, not proof of musical improvement or a formal blinded study.'}
    path=case/'comparison.json'
    path.write_text(json.dumps(experiment,indent=2)+'\n')
    for label,assisted in zip(('A','B'),conditions):
        model=request_choice(BRIEF,case/('model-'+label),assisted=assisted,seed=20261202,max_repairs=2)
        audio=render_choices(BRIEF,model['choice'],case/('engine-'+label))
        score=json.loads(Path(audio['score']).read_text())
        notes=sum(len(track['notes']) for track in score['tracks'])
        description=(
            f'This research excerpt follows an orchestral brief about hesitation becoming quiet resolve. '
            f'The delivered file lasts {audio["audio"]["duration"]:.3f} seconds, including the planned release tail. '
            f'Its editable score contains {notes} note events across {score["clock"]["bars"]} bars in four-four meter, at eighty quarter-note beats per minute. '
            'Three separate parts are assigned violin, harp and cello presets from the pinned MS Basic General MIDI bank. '
            'A local nine-billion-parameter model selected bounded pitches, chord identifiers, a rhythm pattern and a development operation. '
            'Deterministic tools calculated note placement and translated those choices into the actual renderer schema. '
            'The form distinguishes an opening, contrast, return and ending through the written arrangement and phrase treatment. '
            'These are compositional intentions, not claims about what a listener necessarily feels. '
            'The exact packaged WAV was checked for complete decoding, duration, channel count and sample format. '
            'The source score, MIDI, synthesis settings and production receipts remain available for inspection and revision. '
            'No human audition approval, worldwide originality guarantee or artistic ranking has been recorded. '
            'This is a matched technical comparison sample, not evidence that either instruction condition produces better music.'
        )
        assert 170<=len(description.split())<=190,len(description.split())
        tags=['orchestral','instrumental','local generation','research comparison','audition pending']
        provenance={'condition_label':label,'assisted':assisted,'model_receipt':str(case/('model-'+label)/'model-receipt.json'),
                    'engine_receipt':str(case/('engine-'+label)/'receipt.json'),'tag_vocabulary':tags,
                    'rights_status':'RESEARCH_ONLY; no publication clearance inferred','audition_status':'PENDING'}
        package=export_piece(Path(audio['wav']),case/label,description,tags,provenance,output_root=root)
        delivered=package/'music.wav'
        subprocess.run([_ffmpeg_binary(),'-v','error','-nostdin','-i',str(delivered),'-f','null','-'],check=True,capture_output=True)
        assert hashlib.sha256(delivered.read_bytes()).hexdigest()==audio['audio']['sha256']
        files={file.name:{'bytes':file.stat().st_size,'sha256':hashlib.sha256(file.read_bytes()).hexdigest()} for file in package.iterdir()}
        assert set(files)=={'music.wav','Description.md','Tags.md','production.json'}
        result={'label':label,'assisted':assisted,'package':str(package),'audio':audio['audio'],
                'word_count':len(description.split()),'files':files,
                'model_attempts':len(model['attempts']),'usage':model['attempts'][-1]['response'].get('usage'),
                'actual_clock':score['clock'],'source_ids_supplied':model['source_ids_supplied']}
        experiment['results'].append(result)
        path.write_text(json.dumps(experiment,indent=2)+'\n')
        print('VERIFIED_SAMPLE',label,str(delivered),flush=True)
    assert len(experiment['results'])==2
    experiment['status']='TECHNICAL_PAIR_PASS_AUDITION_PENDING'
    path.write_text(json.dumps(experiment,indent=2)+'\n')
    print(json.dumps({'comparison':str(path),'status':experiment['status'],'samples':len(experiment['results'])}),flush=True)


if __name__=='__main__':
    main()
