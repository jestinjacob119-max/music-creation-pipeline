import unittest
from typing import Any

class NoveltyTests(unittest.TestCase):
    def test_empty_comparison_set_is_not_claimed_as_a_clean_screen(self):
        from music_pipeline.novelty import motif_similarity
        result=motif_similarity({'pitches':[60,62],'durations':[1,1]},[])
        self.assertEqual(result['status'],'UNASSESSED_EMPTY_CORPUS')

    def test_copy_transposition_and_uniform_retiming_are_flagged(self):
        from music_pipeline import novelty
        self.assertTrue(callable(getattr(novelty,'motif_similarity',None)))
        reference: dict[str, Any]={'id':'owned-original','pitches':[60,64,62,67,65,69,67,60],'durations':[1,1,.5,.5,2,1,1,1]}
        for pitches,durations in ((reference['pitches'],reference['durations']),([p+5 for p in reference['pitches']],reference['durations']),(reference['pitches'],[d*2 for d in reference['durations']])):
            with self.subTest(pitches=pitches,durations=durations):
                report=novelty.motif_similarity({'pitches':pitches,'durations':durations},[reference])
                self.assertTrue(report['review_required'])
                self.assertEqual(report['compared_items'],1)
                self.assertFalse(report['worldwide_uniqueness_established'])
