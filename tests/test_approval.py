import os
from pathlib import Path
import tempfile
import unittest
from test_cli import BRIEF,CHOICE

@unittest.skipUnless(os.environ.get('MUSIC_REAL_AUDIO')=='1','Actual render plus synthetic approval-contract fixture')
class ApprovalTests(unittest.TestCase):
    def test_only_attributable_explicit_approval_can_make_a_separate_final_package(self):
        from music_pipeline import coordinator
        self.assertTrue(callable(getattr(coordinator,'approve_run',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            run=coordinator.new_run(BRIEF,Path(tmp)/'runs',choices=CHOICE)
            preview=Path(run['evidence']['preview']);before=(preview/'music.wav').read_bytes()
            approval={'audition_approved':True,'approval_source':'model','approved_by':'not a listener',
                      'brief_adherence_pass':True,'rights_status':'RESEARCH_ALLOWED',
                      'run':run['_path'],'take_index':run['evidence'].get('take_index',1),
                      'audio_sha256':run['evidence']['preview_files']['music.wav']}
            with self.assertRaises(ValueError):coordinator.approve_run(run['_path'],approval)
            self.assertEqual(list(Path(run['_path']).glob('delivery-*')),[])
            # A synthetic operator event verifies mechanics only, never real listening approval.
            approval.update(approval_source='human',approved_by='UNIT TEST HUMAN-GATE FIXTURE, NOT AN ACTUAL LISTENER')
            result=coordinator.approve_run(run['_path'],approval)
            # New marked runs finish the verified empty-inventory cleanup lifecycle.
            self.assertEqual(result['state'],'CLEANED')
            self.assertEqual(result['evidence']['cleanup_result']['removed'],[])
            final=Path(result['evidence']['final_package'])
            self.assertEqual((final/'music.wav').read_bytes(),before)
            self.assertEqual((preview/'music.wav').read_bytes(),before)
            self.assertTrue(170<=len((final/'Description.md').read_text().split())<=190)
            (final/'Tags.md').write_text('changed final tags')
            with self.assertRaisesRegex(ValueError,'final'):
                coordinator.resume(run['_path'])
