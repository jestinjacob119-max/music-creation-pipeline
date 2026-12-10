import os
from pathlib import Path
import unittest
import uuid

@unittest.skipUnless(os.environ.get('MUSIC_REAL_SINGING')=='1','Explicit heavy offline singing qualification only')
class RealSingingTests(unittest.TestCase):
    def test_original_verse_and_chorus_reach_an_independently_decoded_wav(self):
        from music_pipeline.engines import singing
        self.assertTrue(callable(getattr(singing,'render_singing',None)), 'A usable singing render adapter is missing')
        root=Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests')/('Singing-'+uuid.uuid4().hex[:10])
        root.mkdir()
        brief={'genre_or_tradition':'folk','subject_emotional_journey':'a hesitant departure becomes a shared road',
               'duration':60,'instrumental_vs_sung':'sung','lyrics_language':'English','use':'research'}
        lyrics="[Verse]\nA lantern waits beside the door\nMy coat lies folded on the floor\nI turn the key and leave the light\nA small warm star against the night\n[Chorus]\nLeave one light and I will follow\nPast the fields and through the hollow\nEvery step is mine to choose\nThere is more than fear to lose"
        result=singing.render_singing(brief,lyrics,root/'job')
        self.assertTrue(result['audio']['decoded'])
        self.assertAlmostEqual(result['audio']['duration'],60,places=2)
        self.assertFalse(result['audition_approved'])
        self.assertFalse(result['exact_note_alignment'])
        self.assertFalse(result['asr']['reference_lyrics_given_to_recognizer'])
        self.assertIn(result['lyric_fidelity'],{'ASR_MATCH_REQUIRES_LISTENING','ASR_MISMATCH_REQUIRES_REPAIR'})
        self.assertTrue(Path(result['wav']).is_file())
        print('REAL_SINGING_RECEIPT',root/'job/receipt.json',flush=True)
