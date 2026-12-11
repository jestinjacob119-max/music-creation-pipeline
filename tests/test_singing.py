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
                    expected_steps = 32 if expected_code == 'ta' else 16
                    self.assertEqual(req['inference_steps'], expected_steps)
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

    def test_helpers_are_sealed_in_repo_and_verified_by_verify_runtime(self):
        import hashlib, json, shutil, tempfile
        from pathlib import Path
        from unittest import mock
        from music_pipeline.engines import singing
        from music_pipeline import runtime as runtime_mod

        repo_root = Path(singing.__file__).resolve().parents[2]
        expected_dir = repo_root / 'tools' / 'ace-step'
        self.assertEqual(singing.PROBE, expected_dir / 'probe_singing.py')
        self.assertEqual(singing.VALIDATOR, expected_dir / 'validate_singing.py')
        self.assertEqual(singing.ANALYZER, expected_dir / 'analyze_vocals.py')

        manifest = json.loads(singing.RUNTIME_MANIFEST.read_text(encoding='utf-8'))
        for key, helper in (
            ('probe_sha256', singing.PROBE),
            ('validator_sha256', singing.VALIDATOR),
            ('analyze_vocals_sha256', singing.ANALYZER),
        ):
            self.assertTrue(helper.is_file(), f'Missing sealed helper: {helper}')
            self.assertEqual(hashlib.sha256(helper.read_bytes()).hexdigest(), manifest[key])

        fake_rt = mock.Mock(configured=False)
        fake_asset = {'path': 'fixture', 'bytes': 1, 'hash': '0' * 64, 'verified': True}
        with mock.patch.object(runtime_mod, 'get_runtime', return_value=fake_rt), \
                mock.patch.object(singing, 'verify_asset', return_value=fake_asset):
            result = singing.verify_runtime()
            self.assertTrue(result['all_verified'])
            self.assertEqual(result['helper_hashes']['probe_sha256'], manifest['probe_sha256'])
            self.assertEqual(result['helper_hashes']['validator_sha256'], manifest['validator_sha256'])
            self.assertEqual(result['helper_hashes']['analyze_vocals_sha256'], manifest['analyze_vocals_sha256'])

            with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
                tampered_probe = Path(tmp) / 'probe_singing.py'
                shutil.copyfile(singing.PROBE, tampered_probe)
                tampered_probe.write_text(tampered_probe.read_text(encoding='utf-8') + '\n# tampered\n', encoding='utf-8')
                with mock.patch.object(singing, 'PROBE', tampered_probe):
                    with self.assertRaisesRegex(ValueError, 'Trusted singing helper changed'):
                        singing.verify_runtime()

    def test_singing_request_and_receipt_expose_validated_acestep_params(self):
        import hashlib, json, tempfile, wave
        from pathlib import Path
        from unittest import mock
        from music_pipeline.engines import singing
        from music_pipeline import runtime as runtime_mod

        default_req = singing.build_singing_request(BRIEF, LYRICS)
        self.assertEqual(default_req['keyscale'], 'G major')
        self.assertEqual(default_req['timesignature'], '4')
        self.assertEqual(default_req['inference_steps'], 16)
        self.assertEqual(default_req['guidance_scale'], 1.0)

        tamil_brief = {**BRIEF, 'lyrics_language': 'ta'}
        tamil_req = singing.build_singing_request(tamil_brief, LYRICS)
        self.assertEqual(tamil_req['inference_steps'], 32)

        custom_brief = {
            **BRIEF,
            'keyscale': 'D minor',
            'timesignature': '3/4',
            'inference_steps': 24,
            'guidance_scale': 5.5,
        }
        custom_req = singing.build_singing_request(custom_brief, LYRICS)
        self.assertEqual(custom_req['keyscale'], 'D minor')
        self.assertEqual(custom_req['timesignature'], '3/4')
        self.assertEqual(custom_req['inference_steps'], 24)
        self.assertEqual(custom_req['guidance_scale'], 5.5)

        for bad in (
            {'keyscale': ''},
            {'keyscale': 'invalid-key'},
            {'keyscale': True},
            {'timesignature': '5'},
            {'timesignature': 4},
            {'inference_steps': 0},
            {'inference_steps': 201},
            {'inference_steps': True},
            {'inference_steps': 8.5},
            {'guidance_scale': -0.1},
            {'guidance_scale': 30.1},
            {'guidance_scale': float('nan')},
            {'guidance_scale': True},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                singing.build_singing_request({**BRIEF, **bad}, LYRICS)

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            workdir = Path(tmp) / 'job'
            seen_calls: list[tuple[Path, Path]] = []

            def fake_helper(python, script, job_fd, overrides, log_name, timeout, *, expected_sha256=None):
                seen_calls.append((python, script))
                engine_dir = workdir / 'engine'
                audio_dir = engine_dir / 'audio'
                audio_dir.mkdir(parents=True, exist_ok=True)
                wav = audio_dir / 'sample.wav'
                if script == singing.PROBE:
                    with wave.open(str(wav), 'wb') as stream:
                        stream.setnchannels(2)
                        stream.setsampwidth(2)
                        stream.setframerate(48000)
                        stream.writeframes(b'\x01\x00' * 2 * 48000 * 60)
                    (engine_dir / 'result.json').write_text(json.dumps({
                        'status': 'ENGINE_OUTPUT_REQUIRES_INDEPENDENT_VALIDATION',
                        'engine_success': True,
                        'audio': [{'path': str(wav)}],
                    }), encoding='utf-8')
                elif script == singing.VALIDATOR:
                    (engine_dir / 'independent-validation.json').write_text(json.dumps({
                        'status': 'DECODED_AND_TRANSCRIBED_NOT_AUDITIONED',
                        'decode_exit_code': 0,
                        'finite_samples': True,
                        'duration_seconds': 60.0,
                        'channels': 2,
                        'sample_rate': 48000,
                        'peak_amplitude': 0.25,
                        'rms_amplitude': 0.05,
                        'sha256': hashlib.sha256(wav.read_bytes()).hexdigest(),
                        'ffprobe': {'streams': [{'codec_name': 'pcm_s16le'}]},
                        'asr': {
                            'status': 'OK',
                            'reference_lyrics_given_to_recognizer': False,
                            'transcript': 'a lantern waits',
                            'segments': [],
                            'reference_word_count': 10,
                            'recognized_word_count': 3,
                            'word_edit_distance': 7,
                            'diagnostic_word_error_rate': 0.7,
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
            fake_rt = mock.Mock(runtime_python=Path('/fake/asr-python'), configured=True)
            with mock.patch.object(singing, 'verify_runtime', return_value=fake_runtime), \
                    mock.patch.object(runtime_mod, 'get_runtime', return_value=fake_rt), \
                    mock.patch.object(singing, '_helper', side_effect=fake_helper):
                receipt = singing.render_singing(custom_brief, LYRICS, workdir)
            self.assertEqual(seen_calls, [
                (singing.PYTHON, singing.PROBE),
                (Path('/fake/asr-python'), singing.VALIDATOR),
            ])
            self.assertEqual(receipt['request_params']['keyscale'], 'D minor')
            self.assertEqual(receipt['request_params']['timesignature'], '3/4')
            self.assertEqual(receipt['request_params']['inference_steps'], 24)
            self.assertEqual(receipt['request_params']['guidance_scale'], 5.5)
            persisted_req = json.loads((workdir / 'request.json').read_text(encoding='utf-8'))
            self.assertEqual(persisted_req['keyscale'], 'D minor')
            self.assertEqual(persisted_req['timesignature'], '3/4')
            self.assertEqual(persisted_req['inference_steps'], 24)
            self.assertEqual(persisted_req['guidance_scale'], 5.5)

    def test_render_singing_transcribed_non_english_evaluates_word_edit_distance(self):
        import hashlib, json, tempfile, wave
        from pathlib import Path
        from unittest import mock
        from music_pipeline.engines import singing
        from music_pipeline import runtime as runtime_mod

        cases = [
            ('hi', 16, '[Verse 1]\nतेरी आँखों में वो सुबह है', 0, 'ASR_MATCH_REQUIRES_LISTENING'),
            ('ta', 32, '[Verse 1]\nஉன் கண்களில் ஒரு காலை', 2, 'ASR_MISMATCH_REQUIRES_REPAIR'),
        ]
        for lang_code, expected_steps, sample_lyrics, edit_dist, expected_fidelity in cases:
            with self.subTest(lang_code=lang_code), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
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
                    'lyrics_language': lang_code,
                    'use': 'research',
                }

                def fake_helper(python, script, job_fd, overrides, log_name, timeout, *, expected_sha256=None):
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
                            'status': 'DECODED_AND_TRANSCRIBED_NOT_AUDITIONED',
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
                                'status': 'OK',
                                'vocal_language': lang_code,
                                'reference_lyrics_given_to_recognizer': False,
                                'transcript': 'sample',
                                'segments': [],
                                'reference_word_count': 4,
                                'recognized_word_count': 4,
                                'word_edit_distance': edit_dist,
                                'diagnostic_word_error_rate': edit_dist / 4,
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
                fake_rt = mock.Mock(runtime_python=Path('/fake/asr-python'), configured=True)
                with mock.patch.object(singing, 'verify_runtime', return_value=fake_runtime), \
                        mock.patch.object(runtime_mod, 'get_runtime', return_value=fake_rt), \
                        mock.patch.object(singing, '_helper', side_effect=fake_helper):
                    receipt = singing.render_singing(brief, sample_lyrics, workdir)
                self.assertEqual(receipt['request_params']['inference_steps'], expected_steps)
                self.assertEqual(receipt['lyric_fidelity'], expected_fidelity)

    def test_validate_singing_supports_multilingual_unicode_asr_and_repo_defaults(self):
        import importlib.util, json, os, subprocess, sys, tempfile, types, unicodedata, wave
        from pathlib import Path
        from unittest import mock
        from music_pipeline.engines import singing

        repo_root = Path(singing.__file__).resolve().parents[2]
        with mock.patch.dict(os.environ, {}, clear=False):
            spec = importlib.util.spec_from_file_location('validate_singing_under_test', singing.VALIDATOR)
            assert spec is not None and spec.loader is not None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

        self.assertEqual(mod.PROJECT, repo_root)
        self.assertEqual(mod.ATTEMPT, repo_root / 'examples/singing-smoke/attempt-01')
        self.assertIn('faster-whisper-large-v3-turbo', str(mod.MODEL))

        self.assertEqual(
            mod.tokens("A lantern's light, don\u2019t stop\u2014please! \u266a"),
            ['a', "lantern's", 'light', "don't", 'stop', 'please'],
        )
        hi_line = 'तेरी आँखों में वो सुबह है।'
        ta_line = 'உன் கண்களில் ஒரு காலை!'
        self.assertEqual(mod.tokens(hi_line), ['तेरी', 'आँखों', 'में', 'वो', 'सुबह', 'है'])
        self.assertEqual(mod.tokens(unicodedata.normalize('NFD', hi_line)), ['तेरी', 'आँखों', 'में', 'वो', 'सुबह', 'है'])
        self.assertEqual(mod.tokens(ta_line), ['உன்', 'கண்களில்', 'ஒரு', 'காலை'])
        self.assertEqual(mod.tokens(unicodedata.normalize('NFD', ta_line)), ['உன்', 'கண்களில்', 'ஒரு', 'காலை'])

        class FakeArray:
            def __init__(self, shape: tuple[int, int]) -> None:
                self.shape = shape

            def __len__(self) -> int:
                return self.shape[0]

            def __mul__(self, _other: object) -> 'FakeArray':
                return self

        fake_numpy = types.ModuleType('numpy')
        fake_numpy.isfinite = lambda _arr: types.SimpleNamespace(all=lambda: True)  # type: ignore[attr-defined]
        fake_numpy.max = lambda _arr: 0.25  # type: ignore[attr-defined]
        fake_numpy.abs = lambda arr: arr  # type: ignore[attr-defined]
        fake_numpy.sqrt = lambda _arr: 0.05  # type: ignore[attr-defined]
        fake_numpy.mean = lambda _arr: 0.0025  # type: ignore[attr-defined]

        fake_sf = types.ModuleType('soundfile')
        fake_sf.read = lambda _path, always_2d=True: (FakeArray((48000, 2)), 48000)  # type: ignore[attr-defined]

        transcribe_calls: list[dict[str, object]] = []
        fake_fw = types.ModuleType('faster_whisper')

        class FakeWhisperModel:
            def __init__(self, model_path: str, **_kwargs: object) -> None:
                self.model_path = model_path

            def transcribe(self, _audio: str, **kwargs: object) -> tuple[list[object], object]:
                transcribe_calls.append(dict(kwargs))
                lang = str(kwargs['language'])
                text_by_lang = {
                    'en': 'a lantern waits',
                    'hi': 'तेरी आँखों में वो सुबह है',
                    'ta': 'உன் கண்களில் ஒரு இரவு',
                }
                seg = types.SimpleNamespace(
                    start=0.0, end=1.0, text=text_by_lang[lang],
                    avg_logprob=-0.1, no_speech_prob=0.01, words=[],
                )
                info = types.SimpleNamespace(language=lang, language_probability=0.99)
                return [seg], info

        fake_fw.WhisperModel = FakeWhisperModel  # type: ignore[attr-defined]

        for lang_code, lyrics, expected_dist, expected_ref_words in (
            ('en', '[Verse]\nA lantern waits', 0, 3),
            ('hi', '[Verse 1]\nतेरी आँखों में वो सुबह है', 0, 6),
            ('ta', '[Verse 1]\nஉன் கண்களில் ஒரு காலை', 1, 4),
        ):
            with self.subTest(lang_code=lang_code), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
                attempt_dir = Path(tmp) / 'engine'
                attempt_dir.mkdir()
                wav = attempt_dir / 'sample.wav'
                with wave.open(str(wav), 'wb') as stream:
                    stream.setnchannels(2)
                    stream.setsampwidth(2)
                    stream.setframerate(48000)
                    stream.writeframes(b'\x01\x00' * 48000 * 2)
                (attempt_dir / 'result.json').write_text(json.dumps({
                    'status': 'ENGINE_OUTPUT_REQUIRES_INDEPENDENT_VALIDATION',
                    'request': {'vocal_language': lang_code, 'lyrics': lyrics},
                    'audio': [{'path': str(wav)}],
                }), encoding='utf-8')
                fake_bin = Path(tmp) / 'tool'
                fake_bin.write_text('#!/bin/sh\n', encoding='utf-8')

                def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
                    stdout = json.dumps({'streams': [{'codec_name': 'pcm_s16le'}]}) if '-show_format' in cmd else ''
                    return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr='')

                transcribe_calls.clear()
                with mock.patch.dict(sys.modules, {'numpy': fake_numpy, 'soundfile': fake_sf, 'faster_whisper': fake_fw}), \
                        mock.patch.object(mod, 'ATTEMPT', attempt_dir), \
                        mock.patch.object(mod, 'FFMPEG', str(fake_bin)), \
                        mock.patch.object(mod, 'FFPROBE', str(fake_bin)), \
                        mock.patch.object(mod.subprocess, 'run', side_effect=fake_run):
                    mod.main()

                self.assertEqual(len(transcribe_calls), 1)
                self.assertEqual(transcribe_calls[0]['language'], lang_code)
                report = json.loads((attempt_dir / 'independent-validation.json').read_text(encoding='utf-8'))
                self.assertEqual(report['status'], 'DECODED_AND_TRANSCRIBED_NOT_AUDITIONED')
                self.assertEqual(report['asr']['status'], 'OK')
                self.assertEqual(report['asr']['vocal_language'], lang_code)
                self.assertEqual(report['asr']['reference_word_count'], expected_ref_words)
                self.assertEqual(report['asr']['word_edit_distance'], expected_dist)

    def test_helper_default_paths_are_repo_anchored_and_overridable(self):
        import os, tempfile, types
        from pathlib import Path
        from unittest import mock
        from music_pipeline.engines import singing

        repo_root = Path(singing.__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            old_cwd = Path.cwd()
            try:
                os.chdir(tmp)
                with mock.patch.dict(os.environ, {}, clear=False):
                    probe_mod = types.ModuleType('probe_under_test')
                    probe_mod.__file__ = str(singing.PROBE)
                    exec(compile(singing.PROBE.read_text(encoding='utf-8'), str(singing.PROBE), 'exec'), probe_mod.__dict__)

                    analyze_mod = types.ModuleType('analyze_under_test')
                    analyze_mod.__file__ = str(singing.ANALYZER)
                    exec(compile(singing.ANALYZER.read_text(encoding='utf-8'), str(singing.ANALYZER), 'exec'), analyze_mod.__dict__)
            finally:
                os.chdir(old_cwd)

            self.assertEqual(probe_mod.PROJECT, repo_root)
            self.assertEqual(probe_mod.REQUEST, repo_root / 'examples/singing-smoke/request.json')
            self.assertEqual(probe_mod.OUT, repo_root / 'examples/singing-smoke/attempt-01')
            self.assertEqual(analyze_mod.BASE, repo_root / 'engine')
            self.assertNotIn('Music-Creation-Pipeline', singing.PROBE.read_text(encoding='utf-8'))
            self.assertNotIn('Music-Creation-Pipeline', singing.VALIDATOR.read_text(encoding='utf-8'))
            self.assertNotIn('Music-Creation-Pipeline', singing.ANALYZER.read_text(encoding='utf-8'))

            # Preserve singing._helper module-attribute override behavior.
            setattr(analyze_mod, 'BASE', Path('engine'))
            self.assertEqual(analyze_mod.BASE, Path('engine'))
            setattr(probe_mod, 'OUT', Path('engine'))
            self.assertEqual(probe_mod.OUT, Path('engine'))
