"""One bounded long-song repair, preserving all original lyric words."""
from pathlib import Path
import json
import sys
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from music_pipeline.engines.singing import render_singing
from music_pipeline.coordinator import metadata_for,verify_render
from music_pipeline.delivery import export_piece
Q=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qualification-90f4c3c778')
brief=json.loads((Q/'four-minute-sung-brief.json').read_text())
lyrics=(Q/'four-minute-lyrics.txt').read_text()
caption=('A complete four-minute acoustic folk song in English, one warm melodic lead singer, fingerpicked acoustic guitar, restrained bass and brushed percussion. '
         'Clear deliberate diction and complete consonants. After a short instrumental pickup, sing the entire first line, A lantern waits beside the door, from its first word. '
         'Sing every supplied verse, chorus and bridge word in order. No spoken narration, extra lyrics or ad libs. '
         'Distinct verse and chorus melodies, a quieter bridge, a developed final chorus and a gentle resolved instrumental ending. G major, four-four, 96 BPM. No reference singer or cloned voice.')
result=render_singing(brief,lyrics,Q/'sung-repair-02',seed=20261203,caption=caption)
verify_render(result,brief,Q)
description,tags=metadata_for(brief,result)
package=export_piece(Path(result['wav']),Q/'four-minute-sung-repair-02',description,tags,
    {'tag_vocabulary':tags,'engine_receipt':str(Q/'sung-repair-02/receipt.json'),'lyrics_unchanged':True,
     'repair_budget':'second and final long-song generation in this qualification','lyric_fidelity':result['lyric_fidelity'],
     'audition_status':'PENDING','rights_status':'RESEARCH_ONLY_PENDING_FINAL_REVIEW'},output_root=Q.parent.parent)
print('LONG_SUNG_REPAIR_PACKAGE',package,flush=True)
print('LYRIC_FIDELITY',result['lyric_fidelity'],'ASR_EDITS',result['asr']['word_edit_distance'],flush=True)
