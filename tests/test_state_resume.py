from pathlib import Path
import tempfile
import unittest
from music_pipeline.contracts import create_run,transition,RunState
from music_pipeline.state import load_run,save_run

class ResumeStateTests(unittest.TestCase):
    def test_forward_transition_refreshes_the_following_save_compare_and_swap(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path=create_run(Path(tmp),{'genre_or_tradition':'folk','subject_emotional_journey':'resolve','duration':26,'instrumental_vs_sung':'instrumental','use':'research'})
            run=load_run(path)
            run=transition(run,RunState.NEEDS_BRIEF,RunState.CAPABILITY_CHECK,{})
            run=transition(run,RunState.CAPABILITY_CHECK,RunState.RESEARCH,{})
            run['evidence']['job_intent']='persist after forward transitions'
            save_run(run)
            actual=load_run(path)
            self.assertEqual(actual['state'],'RESEARCH')
            self.assertEqual(actual['revision'],4)
            self.assertEqual(actual['evidence']['job_intent'],'persist after forward transitions')
