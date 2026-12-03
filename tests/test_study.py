"""Score-derived study, not listening or an authenticity assessment."""
import unittest

SCORE = b'''<score-partwise version="3.1"><work><work-title>Original fixture</work-title></work><identification><creator type="composer">Test author</creator></identification><part-list/><part id="P1"><measure number="1"><attributes><divisions>2</divisions></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration></note><note><pitch><step>D</step><octave>4</octave></pitch><duration>1</duration></note></measure><measure number="2"><note><rest/><duration>2</duration></note><note><pitch><step>E</step><octave>4</octave></pitch><duration>2</duration></note></measure></part></score-partwise>'''


class StudyTests(unittest.TestCase):
    def test_a_missing_pitch_octave_raises_a_domain_error(self):
        from music_pipeline.study import read_musicxml
        with self.assertRaises(ValueError):
            read_musicxml(SCORE.replace(b'<octave>4</octave>', b''))

    def test_a_missing_pitch_step_raises_a_domain_error(self):
        from music_pipeline.study import read_musicxml
        with self.assertRaises(ValueError):
            read_musicxml(SCORE.replace(b'<step>C</step>',b''))

    def test_utf16_cannot_bypass_the_dtd_rejection(self):
        from music_pipeline.study import read_musicxml
        text = '<!DOCTYPE score-partwise [<!ENTITY hidden "untrusted">]>' + SCORE.decode()
        with self.assertRaises(ValueError):
            read_musicxml(text.encode('utf-16'))

    def test_external_dtds_and_entities_are_rejected_not_expanded(self):
        from music_pipeline.study import read_musicxml
        for prefix in (b'<!DOCTYPE score-partwise SYSTEM "file:///etc/passwd">',
                       b'<!DOCTYPE score-partwise [<!ENTITY secret "data">]>'):
            with self.subTest(prefix=prefix), self.assertRaisesRegex(ValueError, 'DTD'):
                read_musicxml(prefix + SCORE)

    def test_bounded_measure_study_preserves_pitch_and_relative_duration(self):
        try:
            from music_pipeline.study import read_musicxml
        except ImportError:
            self.fail('A usable score-study parser is missing')
        report = read_musicxml(SCORE, measures=1)
        self.assertEqual(report['title'], 'Original fixture')
        self.assertEqual(report['composers'], ['Test author'])
        self.assertEqual([note['pitch'] for note in report['parts'][0]['notes']], [60, 62])
        self.assertEqual([note['duration_quarters'] for note in report['parts'][0]['notes']], [1.0, 0.5])
        self.assertEqual(report['parts'][0]['measures'], ['1'])
        self.assertEqual(report['evidence_kind'], 'SCORE_DERIVED_NOT_AUDIO')
