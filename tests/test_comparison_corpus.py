import json
from pathlib import Path
import unittest
from music_pipeline.novelty import motif_similarity

class ComparisonCorpusTests(unittest.TestCase):
    def test_real_declared_prior_score_corpus_can_be_screened(self):
        path=Path(__file__).resolve().parents[1]/'knowledge/novelty-corpus.json'
        self.assertTrue(path.is_file(),'Missing declared comparison corpus')
        corpus=json.loads(path.read_bytes())
        self.assertEqual(len(corpus),5)
        self.assertEqual(len({row['id'] for row in corpus}),5)
        for row in corpus:
            src=Path(row['source_path'])
            if not src.is_absolute():
                src=path.parents[1]/src
            self.assertTrue(src.is_file())
        found=motif_similarity(corpus[0],corpus)
        self.assertEqual(found['status'],'ASSESSED_LIMITED_CORPUS')
        self.assertTrue(found['review_required'])
        self.assertFalse(found['worldwide_uniqueness_established'])
