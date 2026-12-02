import json
from pathlib import Path
import tempfile
import unittest

class LearningTests(unittest.TestCase):
    def test_feedback_changes_the_actual_compiled_score_not_only_a_report(self):
        from music_pipeline.learning import apply_preferences
        from music_pipeline.engines.instrumental import compile_score
        from test_cli import BRIEF,CHOICE
        updated=apply_preferences(CHOICE,{'values':{'rhythm_id':'spacious_quarters'}})
        before=compile_score(BRIEF,CHOICE);after=compile_score(BRIEF,updated)
        self.assertNotEqual(before['tracks'][0]['notes'],after['tracks'][0]['notes'])
        self.assertEqual(CHOICE['rhythm_id'],'eighths_with_rest')

    def test_scoped_recorded_feedback_changes_a_next_choice_but_not_another_genre(self):
        from music_pipeline import learning
        self.assertTrue(callable(getattr(learning,'record_feedback',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            event=learning.record_feedback(Path(tmp),{'source':'test','by':'automated fixture, not a listener',
                'genre_or_tradition':'folk','decision':'rhythm_id','value':'spacious_quarters','approved':True,
                'reason':'Exercise the workflow only; no musical preference has been observed.'})
            path=Path(event['record_path'])
            self.assertEqual(json.loads(path.read_text())['id'],event['id'])
            selected=learning.choose_preferences({'genre_or_tradition':'folk'},[event],allow_test_events=True)
            self.assertEqual(selected['values']['rhythm_id'],'spacious_quarters')
            self.assertIn(event['id'],selected['event_ids'])
            self.assertEqual(learning.choose_preferences({'genre_or_tradition':'jazz'},[event],allow_test_events=True)['values'],{})
            self.assertEqual(learning.choose_preferences({'genre_or_tradition':'folk'},[event])['values'],{})
            self.assertFalse(selected['model_retraining'])
