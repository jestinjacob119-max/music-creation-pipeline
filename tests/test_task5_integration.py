"""Owned pure subprocess regressions for process configuration and run identity."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import Any

PROJECT = Path(__file__).resolve().parents[1]
BRIEF = {'schema_version': 2, 'genre_or_tradition': 'folk', 'subject': 'runtime fixture',
         'emotion': 'mechanical only', 'subject_emotional_journey': 'runtime fixture; intended emotion: mechanical only',
         'vocal_type': 'not_applicable', 'duration': 26, 'duration_range': [24, 30],
         'instrumental_vs_sung': 'instrumental', 'lyrics_language': None, 'use': 'research'}


class RuntimeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='task5-recovery-e8a901-integration-', dir=os.environ['TMPDIR']))
        self.output = self.root / 'owned output é'
        self.output.mkdir(mode=0o700)
        self.config = self.root / 'operator.json'
        self.settings: dict[str, Any] = {'schema_version': 1, 'output_root': str(self.output),
                         'runtime_python': str(self.root / 'unavailable python'),
                         'studio_script': str(self.root / 'unavailable studio.py'),
                         'renderer_config': str(self.root / 'unavailable renderer.json')}
        self.config.write_text(json.dumps(self.settings))
        self.env = dict(os.environ, MUSIC_PIPELINE_CONFIG=str(self.config))

    def call(self, code, *args, env=None):
        return subprocess.run([sys.executable, '-B', '-c', code, *map(str, args)],
                              cwd=PROJECT, env=self.env if env is None else env,
                              capture_output=True, text=True, timeout=60)

    def create(self):
        result = self.call('import json; from music_pipeline.coordinator import new_run; '
                           'print(json.dumps(new_run(json.loads(__import__("sys").argv[1]), __import__("pathlib").Path(__import__("sys").argv[2]), stop_after="plan")))', json.dumps(BRIEF), self.output / 'Runs')
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_all_consumers_share_selection_without_installed_assets(self):
        result = self.call('''import json
from music_pipeline import coordinator, delivery, sounds, cli
from music_pipeline.engines import instrumental
from music_pipeline.runtime import get_runtime
r = get_runtime()
assert coordinator.OUTPUT_ROOT == delivery.DEFAULT_ROOT == cli.OUTPUT_ROOT == r.output_root
assert instrumental.RUNTIME_PYTHON == r.runtime_python
assert instrumental.STUDIO == r.studio_script
assert instrumental.CANONICAL_CONFIG == sounds.CONFIG == r.renderer_config
assert coordinator.new_run.__defaults__[0] == r.output_root / 'Runs'
print(json.dumps(r.identity()))
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['kind'], 'operator')

    def test_new_run_binds_current_identity_before_any_job(self):
        run = self.create()
        self.assertTrue(Path(run['_path']).is_relative_to(self.output / 'Runs'))
        self.assertEqual(run['evidence']['trusted_runtime']['output_root'], str(self.output))
        self.assertEqual(run['evidence']['trusted_runtime']['version'], 1)
        self.assertNotIn('specialist_jobs', run['evidence'])

    def test_changed_config_resume_refuses_before_reservation_without_mutation(self):
        run = self.create()
        path = Path(run['_path'])
        before = (path / 'state.json').read_bytes()
        self.settings['runtime_python'] += '-changed'
        self.config.write_text(json.dumps(self.settings))
        result = self.call('from music_pipeline.coordinator import resume; import sys; resume(sys.argv[1], stop_after="render")', path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('runtime', result.stderr.lower())
        self.assertEqual((path / 'state.json').read_bytes(), before)

    def test_stored_paths_are_not_authority_and_historical_override_refuses(self):
        run = self.create()
        path = Path(run['_path'])
        for historical in (False, True):
            if historical:
                run['evidence'].pop('trusted_runtime')
            else:
                run['evidence']['trusted_runtime']['output_root'] = str(self.root)
            (path / 'state.json').write_text(json.dumps(run))
            before = (path / 'state.json').read_bytes()
            result = self.call('from music_pipeline.coordinator import resume; import sys; resume(sys.argv[1], stop_after="plan")', path)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('runtime', result.stderr.lower())
            self.assertEqual((path / 'state.json').read_bytes(), before)

    def test_portable_singing_refuses_before_runtime_or_backend(self):
        result = self.call('from music_pipeline.engines.singing import verify_runtime; verify_runtime()')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('portable singing', result.stderr.lower())
