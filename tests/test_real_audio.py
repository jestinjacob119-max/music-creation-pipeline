"""Opt-in actual renderer integration, never satisfied by mock audio."""
import os
from pathlib import Path
import tempfile
import unittest
from test_instrumental import BRIEF, CHOICE


@unittest.skipUnless(os.environ.get('MUSIC_REAL_AUDIO') == '1', 'set MUSIC_REAL_AUDIO=1 for real engine integration')
class RealAudioTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('MUSIC_REAL_MODEL')=='1','set MUSIC_REAL_MODEL=1 for an actual served model')
    def test_actual_9b_choice_reaches_the_decoded_wav_adapter(self):
        from music_pipeline.engines import local_llm, instrumental
        self.assertTrue(callable(getattr(local_llm,'request_choice',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp)
            result=local_llm.request_choice(BRIEF,root/'model',assisted=True)
            self.assertEqual(result['status'],'VALIDATED_BOUNDED_CHOICES')
            self.assertEqual(result['model'],'music-pipeline-completion-9b')
            self.assertGreater(result['attempts'][-1]['response']['usage']['prompt_tokens'],0)
            rendered=instrumental.render_choices(BRIEF,result['choice'],root/'audio')
            self.assertTrue(rendered['audio']['decoded'])
            self.assertFalse(rendered['audition_approved'])

    def test_actual_instrumental_adapter_produces_a_decoded_wav(self):
        from music_pipeline.engines import instrumental
        self.assertTrue(callable(getattr(instrumental,'render_choices',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            result = instrumental.render_choices(BRIEF, CHOICE, Path(tmp)/'job')
            self.assertEqual(result['status'],'TECHNICAL_PASS_AUDITION_PENDING')
            self.assertTrue(Path(result['wav']).is_file())
            self.assertAlmostEqual(result['audio']['duration'],BRIEF['duration'],places=3)
            self.assertEqual(result['audio']['sample_rate'],48000)
            self.assertEqual(result['audio']['channels'],2)
            self.assertTrue(result['audio']['decoded'])
            self.assertTrue(Path(result['score']).is_file())
            self.assertTrue(Path(result['midi']).is_file())
            self.assertFalse(result['audition_approved'])
