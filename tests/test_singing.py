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

    def test_hindi_and_tamil_requests_set_vocal_language_and_avoid_double_period_captions(self):
        from music_pipeline.engines.singing import build_singing_request
        cases = [
            ('hi', 'hi', 'Hindi', '[Verse 1]\nतेरी आँखों में वो सुबह है'),
            ('Hindi', 'hi', 'Hindi', '[Verse 1]\nतेरी आँखों में वो सुबह है'),
            ('ta', 'ta', 'Tamil', '[Verse 1]\nஉன் கண்களில் ஒரு காலை'),
            ('Tamil', 'ta', 'Tamil', '[Verse 1]\nஉன் கண்களில் ஒரு காலை'),
        ]
        for lang_input, expected_code, expected_name, sample_lyrics in cases:
            for caption in (None, 'Custom folk melody.'):
                with self.subTest(lang_input=lang_input, custom=caption is not None):
                    brief = {
                        'schema_version': 2,
                        'genre_or_tradition': 'folk',
                        'subject': 'morning light',
                        'emotion': 'tender',
                        'vocal_type': 'female',
                        'duration': 25,
                        'duration_range': [20, 30],
                        'instrumental_vs_sung': 'sung',
                        'lyrics_language': lang_input,
                        'use': 'research',
                    }
                    req = build_singing_request(brief, sample_lyrics, caption=caption)
                    self.assertEqual(req['vocal_language'], expected_code)
                    self.assertNotIn('..', req['caption'])
                    if caption is None:
                        self.assertIn(f'original {expected_name} verses and choruses', req['caption'])

    def test_render_singing_non_english_marks_unverified_asr_and_uses_asr_python(self):
        import hashlib, json, tempfile, wave
        from pathlib import Path
        from unittest import mock
        from music_pipeline.engines import singing

        for lang_input, expected_code, sample_lyrics in (
            ('hi', 'hi', '[Verse 1]\nतेरी आँखों में वो सुबह है'),
            ('ta', 'ta', '[Verse 1]\nஉன் கண்களில் ஒரு காலை'),
        ):
            with self.subTest(lang_input=lang_input), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
                workdir = Path(tmp) / 'job'
                brief = {
                    'schema_version': 2,
                    'genre_or_tradition': 'folk',
                    'subject': 'morning light',
                    'emotion': 'tender',
                    'vocal_type': 'female',
                    'duration': 25,
                    'duration_range': [20, 30],
                    'instrumental_vs_sung': 'sung',
                    'lyrics_language': lang_input,
                    'use': 'research',
                }
                seen_calls: list[tuple[Path, Path, str | None]] = []

                def fake_helper(python, script, job_fd, overrides, log_name, timeout, *, expected_sha256=None):
                    seen_calls.append((python, script, expected_sha256))
                    engine_dir = workdir / 'engine'
                    audio_dir = engine_dir / 'audio'
                    audio_dir.mkdir(parents=True, exist_ok=True)
                    wav = audio_dir / 'sample.wav'
                    if script == singing.PROBE:
                        with wave.open(str(wav), 'wb') as stream:
                            stream.setnchannels(2)
                            stream.setsampwidth(2)
                            stream.setframerate(48000)
                            stream.writeframes(b'\x01\x00' * 2 * 48000 * 25)
                        (engine_dir / 'result.json').write_text(json.dumps({
                            'status': 'ENGINE_OUTPUT_REQUIRES_INDEPENDENT_VALIDATION',
                            'engine_success': True,
                            'audio': [{'path': str(wav)}],
                        }), encoding='utf-8')
                    elif script == singing.VALIDATOR:
                        (engine_dir / 'independent-validation.json').write_text(json.dumps({
                            'status': 'DECODED_NON_ENGLISH_ASR_SKIPPED_NOT_AUDITIONED',
                            'decode_exit_code': 0,
                            'finite_samples': True,
                            'duration_seconds': 25.0,
                            'channels': 2,
                            'sample_rate': 48000,
                            'peak_amplitude': 0.25,
                            'rms_amplitude': 0.05,
                            'sha256': hashlib.sha256(wav.read_bytes()).hexdigest(),
                            'ffprobe': {'streams': [{'codec_name': 'pcm_s16le'}]},
                            'asr': {
                                'status': 'SKIPPED_NON_ENGLISH',
                                'vocal_language': expected_code,
                                'reference_lyrics_given_to_recognizer': False,
                                'transcript': None,
                                'segments': [],
                                'reference_word_count': None,
                                'recognized_word_count': None,
                                'word_edit_distance': None,
                                'diagnostic_word_error_rate': None,
                            },
                        }), encoding='utf-8')
                    return {'helper': str(script), 'python': str(python), 'exit_code': 0, 'log': log_name}

                fake_runtime = {
                    'verified_count': 27,
                    'all_verified': True,
                    'source_commit': 'fixture',
                    'helper_hashes': {'probe_sha256': 'a' * 64, 'validator_sha256': 'b' * 64},
                    'assets': [],
                }
                from music_pipeline import runtime as runtime_mod
                fake_rt = mock.Mock(runtime_python=Path('/fake/asr-python'), configured=True)
                with mock.patch.object(singing, 'verify_runtime', return_value=fake_runtime), \
                        mock.patch.object(runtime_mod, 'get_runtime', return_value=fake_rt), \
                        mock.patch.object(singing, '_helper', side_effect=fake_helper):
                    receipt = singing.render_singing(brief, sample_lyrics, workdir)
                self.assertEqual(receipt['lyric_fidelity'], 'UNVERIFIED_NON_ENGLISH_ASR')
                self.assertEqual(receipt['asr']['status'], 'SKIPPED_NON_ENGLISH')
                self.assertEqual(seen_calls, [
                    (singing.PYTHON, singing.PROBE, 'a' * 64),
                    (Path('/fake/asr-python'), singing.VALIDATOR, 'b' * 64),
                ])
