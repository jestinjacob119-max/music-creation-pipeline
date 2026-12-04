"""Stdlib-only real score/runtime/launch contracts; no banks, backends or calls."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from music_pipeline.runtime import load_config
from music_pipeline.engines.instrumental import compile_score, validate_choice

PROJECT = Path(__file__).resolve().parents[1]


class FastContracts(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='task5-recovery-e8a901-fast-', dir=os.environ['TMPDIR']))
        self.output = self.root / 'owned space é'
        self.output.mkdir(mode=0o700)
        self.config = self.root / 'operator.json'
        self.settings = {'schema_version': 1, 'output_root': str(self.output),
                         'runtime_python': str(self.root / 'not installed python'),
                         'studio_script': str(self.root / 'not installed studio.py'),
                         'renderer_config': str(self.root / 'not installed renderer.json')}
        self.config.write_text(json.dumps(self.settings))

    def test_runtime_freeze_and_strict_owned_config(self):
        selected = load_config(self.config)
        self.assertEqual(selected.output_root, self.output)
        self.assertEqual(selected.identity()['kind'], 'operator')
        selected.assert_unchanged()
        self.config.write_text(json.dumps(dict(self.settings, schema_version=True)))
        with self.assertRaises(ValueError):
            load_config(self.config)
        with self.assertRaises(ValueError):
            selected.assert_unchanged()

    def test_no_missing_root_creation_or_path_authority_in_choices(self):
        missing = self.root / 'missing'
        self.config.write_text(json.dumps(dict(self.settings, output_root=str(missing))))
        with self.assertRaises(ValueError):
            load_config(self.config)
        self.assertFalse(missing.exists())
        with self.assertRaises(ValueError):
            validate_choice({'output_root': str(self.output)})

    def test_real_score_clock_and_events_are_pure(self):
        from test_task5_integration import BRIEF
        choice = {'title': 'Pure clock', 'tempo_hint': 96, 'motif': [60, 64, 67, 69, 67, 65, 62, 60],
                  'chords': ['C', 'Am', 'F', 'G'], 'rhythm_id': 'eighths_with_rest', 'development': 'fragment', 'source_ids': []}
        score = compile_score(dict(BRIEF, genre_or_tradition='electronic'), choice)
        clock = score['clock']
        seconds = clock['bars'] * 240 / clock['tempo'][0][1] + clock['tail_seconds']
        self.assertTrue(24 <= seconds <= 30)
        self.assertTrue(all(track['notes'] for track in score['tracks']))

    def test_launcher_refuses_older_snapshot_before_exec(self):
        spec = importlib.util.spec_from_file_location('task5_launch_fixture', PROJECT / 'scripts/launch.py')
        assert spec is not None and spec.loader is not None
        launch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launch)
        store = self.output / 'Versions'
        store.mkdir()
        (store / 'active.json').write_text('{}')
        with patch.object(launch, 'get_runtime', return_value=load_config(self.config)), \
                patch.object(launch, '_owned', return_value=store), \
                patch.object(launch, 'active_root', return_value=self.output / 'older'), \
                patch.object(launch.os, 'execve') as execute, \
                patch('sys.argv', ['launch', '--version-store', str(store)]):
            with self.assertRaisesRegex(ValueError, 'runtime compatibility'):
                launch.main()
            execute.assert_not_called()

    def test_registered_finite_corpus_is_verified_without_models_or_banks(self):
        from music_pipeline.finite_comparison import load_corpus, validate_collection
        from music_pipeline.novelty import near_motif_similarity
        rows, receipts = load_corpus()
        validate_collection(rows)
        self.assertTrue(receipts)
        self.assertTrue(any(row['evidence_kind'] == 'HASH_VERIFIED_QUALIFIED_SCORE_LINE' for row in rows))
        result = near_motif_similarity(rows[0], rows)
        self.assertFalse(result['worldwide_uniqueness_established'])
        self.assertTrue(result['review_required'])
