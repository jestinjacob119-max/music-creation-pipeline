import unittest
from typing import Any
from music_pipeline.contracts import validate_brief

CURRENT = {
    'schema_version': 2, 'genre_or_tradition': 'folk',
    'subject': 'leaving home', 'emotion': 'hesitation becoming shared resolve',
    'vocal_type': 'female', 'duration': 270, 'duration_range': [240, 300],
    'instrumental_vs_sung': 'sung', 'lyrics_language': 'English', 'use': 'research',
}

class EnglishControlTests(unittest.TestCase):
    @unittest.skipUnless(__import__('os').environ.get('MUSIC_REAL_AUDIO')=='1', 'Real independent planned-duration check')
    def test_in_range_audio_must_also_match_the_actual_score_clock(self):
        import json, tempfile
        from pathlib import Path
        from music_pipeline.coordinator import new_run, verify_render
        from test_cli import BRIEF, CHOICE
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            run = new_run(BRIEF, Path(tmp)/'runs', choices=CHOICE)
            receipt = json.loads(Path(run['evidence']['engine_receipt']).read_text())
            # Real rendered audio remains unchanged; only a deliberately contradictory receipt is tested.
            wrong = {**receipt,'planned_duration_seconds':29.5}
            with self.assertRaisesRegex(ValueError,'planned|clock'):
                verify_render(wrong,run['brief'],Path(run['_path']))


    def test_intake_cancellation_and_language_deferral_do_not_create_music(self):
        from music_pipeline.intake import collect_brief
        from music_pipeline.contracts import require_current_brief
        with self.assertRaises(ValueError):
            require_current_brief({**CURRENT, 'lyrics_language': 'Malayalam'})
        for lang in ('Hindi', 'Tamil', 'hi', 'ta'):
            require_current_brief({**CURRENT, 'lyrics_language': lang})
        answers = iter(['fixture', 'fixture emotion', 'sung', 'male', 'folk', 'English', '', 'no'])
        with self.assertRaisesRegex(ValueError, 'not confirmed'):
            collect_brief(lambda prompt: next(answers))
        with self.assertRaisesRegex(ValueError, 'interrupted'):
            collect_brief(lambda prompt: (_ for _ in ()).throw(EOFError()))

    def test_current_range_does_not_silently_violate_a_locked_tempo(self):
        from music_pipeline.engines.instrumental import compile_score
        from test_cli import CHOICE
        brief = {**CURRENT, 'instrumental_vs_sung': 'instrumental',
                 'vocal_type': 'not_applicable', 'lyrics_language': None,
                 'duration': 270, 'duration_range': [270, 270], '_user_locked_tempo': 96}
        with self.assertRaisesRegex(ValueError, 'phrase'):
            compile_score(brief, CHOICE)


    def test_singing_analysis_respects_current_range_but_not_legacy_drift(self):
        from music_pipeline.engines import singing
        self.assertTrue(callable(getattr(singing, 'validate_analysis_format', None)))
        actual = {'duration_seconds': 240, 'channels': 2, 'sample_rate': 48000}
        self.assertTrue(singing.validate_analysis_format(CURRENT, actual))
        old = {'genre_or_tradition': 'folk', 'subject_emotional_journey': 'legacy',
               'duration': 270, 'instrumental_vs_sung': 'sung',
               'lyrics_language': 'English', 'use': 'research'}
        with self.assertRaises(ValueError):
            singing.validate_analysis_format(old, actual)
        with self.assertRaises(ValueError):
            singing.validate_analysis_format(CURRENT, {**actual, 'duration_seconds': 301})
        with self.assertRaises(ValueError):
            singing.validate_analysis_format(CURRENT, {**actual, 'channels': 1})


    def test_actual_singing_request_carries_choices_even_with_custom_caption(self):
        from music_pipeline.engines.singing import build_singing_request
        for vocal in ('male', 'female'):
            brief = {**CURRENT, 'vocal_type': vocal}
            for caption in (None, 'An original acoustic song.'):
                with self.subTest(vocal=vocal, custom=caption is not None):
                    result = build_singing_request(brief, '[Verse]\nA lantern waits beside the door', caption=caption)
                    self.assertEqual(result.get('requested_vocal_type'), vocal)
                    self.assertIn('Requested singing voice: '+vocal, result['caption'])
                    self.assertIn(CURRENT['subject'], result['caption'])
                    self.assertIn(CURRENT['emotion'], result['caption'])
                    self.assertEqual(result.get('duration_range'), [240, 300])
                    self.assertIs(result.get('vocal_type_verified'), False)
                    self.assertIs(result['voice_cloning'], False)


    def test_actual_duration_uses_range_only_for_current_briefs(self):
        import music_pipeline.contracts as contracts
        self.assertTrue(callable(getattr(contracts, 'duration_matches', None)))
        accepts = contracts.duration_matches
        for seconds in (240, 272, 300):
            self.assertTrue(accepts(CURRENT, seconds))
        for invalid_seconds in (239.9, 300.1, float('nan'), float('inf'), True):
            self.assertFalse(accepts(CURRENT, invalid_seconds))
        legacy = {'genre_or_tradition':'folk','subject_emotional_journey':'legacy',
                  'duration':240,'instrumental_vs_sung':'instrumental','use':'research'}
        self.assertTrue(accepts(legacy, 240))
        self.assertFalse(accepts(legacy, 272))


    def test_duration_interval_keeps_whole_bars_at_the_requested_tempo(self):
        from music_pipeline.engines.instrumental import compile_score
        from test_cli import CHOICE
        brief = {**CURRENT, 'vocal_type': 'not_applicable',
                 'instrumental_vs_sung': 'instrumental', 'lyrics_language': None,
                 '_user_locked_tempo': 96}
        score = compile_score(brief, CHOICE)
        self.assertEqual(score['clock']['tempo'], [[0, 96]])
        self.assertEqual(score['clock']['bars'] % 4, 0)
        duration = score['clock']['bars'] * 240 / 96 + score['clock']['tail_seconds']
        self.assertGreaterEqual(duration, 240)
        self.assertLessEqual(duration, 300)
        self.assertNotEqual(duration, brief['duration'])
        self.assertEqual(brief['duration'], 270)


    def test_brief_cli_exclusively_saves_confirmed_intake_without_generation(self):
        import json, subprocess, sys, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            output = Path(tmp) / 'brief.json'
            command = [sys.executable, '-m', 'music_pipeline', 'brief', '--output', str(output)]
            answers = 'fixture subject\nfixture emotion\ninstrumental\nfolk\n\nyes\n'
            result = subprocess.run(command, input=answers, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = json.loads(output.read_text())
            self.assertEqual(saved['vocal_type'], 'not_applicable')
            self.assertEqual(saved['subject'], 'fixture subject')
            before = output.read_bytes()
            repeated = subprocess.run(command, input=answers, capture_output=True, text=True)
            self.assertNotEqual(repeated.returncode, 0)
            self.assertEqual(output.read_bytes(), before)
            self.assertEqual(set(Path(tmp).iterdir()), {output})


    def test_interactive_intake_collects_and_confirms_explicit_answers(self):
        import importlib
        from importlib.util import find_spec
        self.assertIsNotNone(find_spec('music_pipeline.intake'))
        collect = importlib.import_module('music_pipeline.intake').collect_brief
        answers = iter(['leaving home', 'quiet resolve', 'sung', 'female', 'folk', 'English', '', 'yes'])
        prompts = []
        def answer(prompt):
            prompts.append(prompt)
            return next(answers)
        result = collect(answer)
        self.assertEqual(result['subject'], 'leaving home')
        self.assertEqual(result['emotion'], 'quiet resolve')
        self.assertEqual(result['vocal_type'], 'female')
        self.assertEqual(result['duration_range'], [240, 300])
        self.assertEqual(result['duration'], 270)
        self.assertIn('female', prompts[-1])
        self.assertIn('leaving home', prompts[-1])

    def test_intake_and_metadata_support_hindi_and_tamil(self):
        from music_pipeline.intake import collect_brief
        from music_pipeline.coordinator import metadata_for
        for lang_input, expected_name in (('hi', 'Hindi'), ('Hindi', 'Hindi'), ('ta', 'Tamil'), ('Tamil', 'Tamil')):
            with self.subTest(lang_input=lang_input):
                answers = iter(['morning light', 'tender', 'sung', 'female', 'folk', lang_input, '20,30', 'yes'])
                brief = collect_brief(lambda _prompt: next(answers))
                self.assertEqual(brief['lyrics_language'], lang_input)
                description, _tags = metadata_for(brief, {'audio': {'duration': 25.0, 'sample_rate': 48000}})
                self.assertIn(f'Original {expected_name} lyrics', description)
                self.assertNotIn('Original English lyrics', description)
                self.assertTrue(170 <= len(description.split()) <= 190)


    def test_new_legacy_request_is_refused_before_creating_its_root(self):
        import tempfile
        from pathlib import Path
        from music_pipeline.coordinator import new_run
        old = {'genre_or_tradition': 'folk', 'subject_emotional_journey': 'legacy',
               'duration': 26, 'instrumental_vs_sung': 'instrumental', 'use': 'research'}
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            target = Path(tmp) / 'uncreated'
            with self.assertRaisesRegex(ValueError, 'intake|schema_version'):
                new_run(old, target, stop_after='plan')
            self.assertFalse(target.exists())


    def test_current_brief_preserves_separate_intake_and_range(self):
        result = validate_brief(CURRENT)
        for key in ('schema_version', 'subject', 'emotion', 'vocal_type', 'duration_range'):
            self.assertEqual(result[key], CURRENT[key])
        self.assertEqual(validate_brief(result), result)
        self.assertNotIn('subject_emotional_journey', CURRENT)

    def test_invalid_current_intake_is_rejected_not_dropped(self):
        malformed: list[dict[str, Any]] = [
            {'vocal_type': None}, {'vocal_type': 'auto'}, {'vocal_type': True},
            {'subject': ' '}, {'emotion': 12}, {'emotion': 'sad\x00hidden'},
            {'schema_version': 3}, {'schema_version': True}, {'schema_version': 2.0},
            {'duration_range': [300, 240]}, {'duration_range': [True, 300]},
            {'duration_range': [240, float('nan')]}, {'duration_range': [240, 300, 400]},
            {'duration_range': [280, 300]}, {'duration_range': [0, 300]},
            {'subject_emotional_journey': 'silently replaces the explicit subject'},
            {'vocal_typo': 'male'},
            {'instrumental_vs_sung': 'instrumental', 'vocal_type': 'female'},
            {'instrumental_vs_sung': 'instrumental', 'vocal_type': 'not_applicable'},
        ]
        for changed in malformed:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                validate_brief({**CURRENT, **changed})
        for key in ('subject', 'emotion', 'vocal_type', 'duration_range'):
            missing = {k: v for k, v in CURRENT.items() if k != key}
            with self.subTest(missing=key), self.assertRaises(ValueError):
                validate_brief(missing)
        legacy = {'genre_or_tradition': 'folk', 'subject_emotional_journey': 'legacy',
                  'duration': 26, 'instrumental_vs_sung': 'instrumental', 'use': 'research'}
        with self.assertRaises(ValueError):
            validate_brief({**legacy, 'vocal_type': 'female'})
