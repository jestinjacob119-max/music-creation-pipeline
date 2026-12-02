"""Singing is a separate approximate full-audio route, not speech substitution."""
import unittest

BRIEF={'genre_or_tradition':'folk','subject_emotional_journey':'leave doubt behind','duration':60,
       'instrumental_vs_sung':'sung','lyrics_language':'English','use':'research'}
LYRICS='[Verse]\nA lantern waits beside the door\nI leave my fear upon the floor\n[Chorus]\nOne small light can lead me home\nI need not walk this road alone'


class SingingContractTests(unittest.TestCase):
    def test_missing_or_modified_runtime_asset_fails_without_a_download(self):
        import tempfile
        from pathlib import Path
        from music_pipeline.engines import singing
        self.assertTrue(callable(getattr(singing,'verify_asset',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path=Path(tmp)/'asset.bin'
            with self.assertRaises((ValueError,FileNotFoundError)):
                singing.verify_asset(path,3,'0'*64)
            path.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                singing.verify_asset(path,3,'0'*64)

    def test_unavailable_exact_note_control_is_not_a_tts_fallback(self):
        from music_pipeline.engines.singing import build_singing_request
        brief={**BRIEF,'_user_locked_exact_note_alignment':True}
        with self.assertRaisesRegex(ValueError,'alignment'):
            build_singing_request(brief,LYRICS)

    def test_request_preserves_original_lyrics_and_discloses_approximate_control(self):
        try:
            from music_pipeline.engines.singing import build_singing_request
        except ImportError:
            self.fail('A usable singing adapter contract is missing')
        request=build_singing_request(BRIEF,LYRICS,seed=20261202)
        self.assertEqual(request['lyrics'],LYRICS)
        self.assertEqual(request['duration'],60)
        self.assertEqual(request['vocal_language'],'en')
        self.assertFalse(request['voice_cloning'])
        self.assertEqual(request['score_control'],'UNSUPPORTED_EXACT_ALIGNMENT')
