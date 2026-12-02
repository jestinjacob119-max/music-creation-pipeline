import json
from pathlib import Path
import tempfile
import unittest
from music_pipeline.contracts import create_run,transition,RunState
from test_cli import BRIEF

class CoordinatorSafetyTests(unittest.TestCase):
    def test_receipt_path_must_be_canonical_before_reading_its_contents(self):
        from music_pipeline.coordinator import resume
        from music_pipeline.state import load_run,save_run
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);path=create_run(root,BRIEF);run=load_run(path)
            sequence=[RunState.CAPABILITY_CHECK,RunState.RESEARCH,RunState.PLAN,RunState.CANDIDATES,RunState.ARRANGE,RunState.RENDER,RunState.TECHNICAL_REVIEW]
            for state in sequence:run=transition(run,RunState[run['state']],state,{})
            outside=root/'outside.json';outside.write_text('{}')
            run['evidence'].update(engine_receipt=str(outside),active_job='engine-'+'a'*32);save_run(run)
            with self.assertRaisesRegex(ValueError,'receipt'):
                resume(path)
    def test_active_run_lease_prevents_a_second_real_coordinator_process(self):
        import subprocess,sys
        from music_pipeline.coordinator import _lease
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path=create_run(Path(tmp),BRIEF)
            with _lease(path):
                result=subprocess.run([sys.executable,'-m','music_pipeline','resume','--run',str(path),'--stop-after','plan'],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('Another coordinator',result.stderr)
