import unittest
from music_pipeline.engines.instrumental import compile_score
from test_instrumental import CHOICE

class LongReleaseTests(unittest.TestCase):
    def test_long_orchestral_score_reserves_a_final_release_bar_without_changing_duration(self):
        brief={'genre_or_tradition':'orchestral','subject_emotional_journey':'quiet resolve','duration':240,
               'instrumental_vs_sung':'instrumental','use':'research','_user_locked_tempo':120}
        score=compile_score(brief,CHOICE)
        stop=score['clock']['bars']*4-4
        self.assertLessEqual(max(n['on']+n['duration'] for t in score['tracks'] for n in t['notes']),stop)
        self.assertEqual(score['clock']['bars']*4*60/120+score['clock']['tail_seconds'],240)
