"""Prepare actual local-model decisions for declared qualification fixtures."""
from pathlib import Path
import json
import sys
import uuid
from typing import Any

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from music_pipeline.engines.local_llm import request_choice
from music_pipeline.engines.instrumental import compile_score


def main():
    root=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests')/('Qualification-'+uuid.uuid4().hex[:10])
    root.mkdir(exist_ok=False)
    cases=[('jazz',26,80),('electronic',26,80),('folk',26,80),('instrumental-four-minute',240,120)]
    manifest: dict[str, Any]={'status':'DECISIONS_IN_PROGRESS','root':str(root),'cases':[],
              'existing_orchestral_example':'/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qwen9B-Paired-584f227e52/A/music.wav',
              'limitations':['Fixtures demonstrate rendering, not human-certified genre authenticity.']}
    for name,duration,tempo in cases:
        case=root/name;case.mkdir()
        genre='orchestral' if name=='instrumental-four-minute' else name
        brief={'genre_or_tradition':genre,'subject_emotional_journey':'hesitation, gathering confidence, a quieter settled return',
               'duration':duration,'instrumental_vs_sung':'instrumental','use':'research',
               '_user_locked_tempo':tempo,'_user_locked_tuning':'12TET','_user_locked_meter':[4,4]}
        (case/'brief.json').write_text(json.dumps(brief,indent=2)+'\n')
        result=request_choice(brief,case/'model',assisted=True,seed=20261202,max_repairs=2)
        score=compile_score(brief,result['choice'])
        (case/'choice.json').write_text(json.dumps(result['choice'],indent=2)+'\n')
        (case/'compiled-score.json').write_text(json.dumps(score,indent=2)+'\n')
        manifest['cases'].append({'id':name,'brief':str(case/'brief.json'),'choice':str(case/'choice.json'),
            'model_receipt':str(case/'model/model-receipt.json'),'duration':duration,'status':'CHOICES_VALIDATED_RENDER_PENDING'})
        (root/'qualification.json').write_text(json.dumps(manifest,indent=2)+'\n')
        print('ACTUAL_MODEL_CHOICE',name,'attempts',len(result['attempts']),flush=True)
    assert len(manifest['cases'])==4
    manifest['status']='FOUR_ACTUAL_DECISIONS_RENDER_PENDING'
    (root/'qualification.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('QUALIFICATION_MANIFEST',str(root/'qualification.json'),flush=True)


if __name__=='__main__':main()
