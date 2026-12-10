"""Harmless wrapper interpreter and verified print-only snapshot tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]


class WrapperTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='task5-recovery-e8a901-wrapper-', dir=os.environ['TMPDIR']))
        self.output = self.root / 'owned output'
        self.output.mkdir(mode=0o700)
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps({'schema_version': 1, 'output_root': str(self.output),
            'runtime_python': str(self.root / 'absent python'), 'studio_script': str(self.root / 'absent studio.py'),
            'renderer_config': str(self.root / 'absent renderer.json')}))
        self.env = dict(os.environ, MUSIC_PIPELINE_CONFIG=str(self.config))
        self.interpreter = self.root / 'selected python é'
        self.log = self.root / 'selection.log'
        self.interpreter.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$TASK5_SELECTION_LOG"\nexec "$TASK5_REAL_PYTHON" "$@"\n')
        self.interpreter.chmod(0o700)
        self.env.update(MUSIC_PIPELINE_PYTHON=str(self.interpreter), TASK5_REAL_PYTHON=sys.executable,
                        TASK5_SELECTION_LOG=str(self.log))

    def call(self, wrapper, *args):
        return subprocess.run(['/bin/sh', str(PROJECT / wrapper), *map(str, args)],
                              cwd=PROJECT, env=self.env, capture_output=True, text=True, timeout=90)

    def stage(self, compatible):
        source = self.output / 'source'
        package = source / 'music_pipeline'
        package.mkdir(parents=True)
        (package / '__init__.py').write_text('')
        (package / '__main__.py').write_text('import json,sys; print(json.dumps({"executable":sys.executable,"argv":sys.argv[1:]}))\n')
        if compatible:
            (package / 'runtime.py').write_bytes((PROJECT / 'music_pipeline/runtime.py').read_bytes())
        code = '''import sys
from pathlib import Path
from music_pipeline.versions import stage_version, promote
source, store = map(Path, sys.argv[1:])
names = [p.relative_to(source).as_posix() for p in source.rglob('*.py')]
m = stage_version(store, 'fixture', source, names)
promote(store, 'fixture', {'candidate_digest':m['digest'], 'test_exit_code':0, 'scope':'print-only launcher fixture, not native qualification'})
'''
        result = subprocess.run([sys.executable, '-B', '-c', code, str(source), str(self.output / 'Versions')],
                                cwd=PROJECT, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_explicit_interpreter_spaces_and_start_forwarding(self):
        self.stage(True)
        result = self.call('Start.command', '--', 'argument with spaces', 'é')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.log.is_file(), 'Explicit interpreter was not selected')
        data = json.loads(result.stdout)
        self.assertEqual(data['executable'], sys.executable)
        self.assertEqual(data['argv'], ['argument with spaces', 'é'])

    def test_old_snapshot_override_refuses_before_main(self):
        self.stage(False)
        result = self.call('Start.command', '--', 'must not execute')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('must not execute', result.stdout)
        self.assertIn('runtime', result.stderr.lower())

    def test_missing_or_fragment_explicit_interpreter_never_falls_back(self):
        for selection in (str(self.root / 'missing'), sys.executable + ' -B'):
            self.env['MUSIC_PIPELINE_PYTHON'] = selection
            for wrapper in ('Start.command', 'Test.command'):
                with self.subTest(wrapper=wrapper, selection=selection):
                    result = self.call(wrapper, '--help')
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('interpreter', result.stderr.lower())

    def test_test_wrapper_actually_uses_selected_interpreter(self):
        for name in ('conftest.py', 'music_test_policy.py'):
            (self.root / name).write_bytes((PROJECT / 'tests' / name).read_bytes())
        fixture = self.root / 'test_owned_wrapper.py'
        fixture.write_text('def test_selected():\n    import sys\n    assert sys.executable == ' + repr(sys.executable) + '\n')
        result = self.call('Test.command', fixture, '--music-test-lane=synthetic',
                           '--basetemp=' + str(self.root / 'pytest-owned'))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(self.log.is_file(), 'Test ignored explicit interpreter')
        self.assertIn(str(fixture), self.log.read_text())

    def test_path_fallback_when_legacy_is_absent_uses_one_executable(self):
        # An owned wrapper copy changes only the legacy availability fixture,
        # never the installed interpreters or operational version store.
        fixture = self.root / 'fallback'
        (fixture / 'scripts').mkdir(parents=True)
        path_bin = self.root / 'path bin'
        path_bin.mkdir()
        (path_bin / 'python3').symlink_to(sys.executable)
        (fixture / 'scripts/launch.py').write_text('import sys; print(repr(sys.argv[1:]))\n')
        wrapper = fixture / 'Start.command'
        wrapper.write_text((PROJECT / 'Start.command').read_text().replace('/opt/homebrew/bin/python3.12', str(self.root / 'unavailable-legacy')))
        environment = dict(self.env, PATH=str(path_bin) + ':/usr/bin:/bin')
        environment.pop('MUSIC_PIPELINE_PYTHON')
        result = subprocess.run(['/bin/sh', str(wrapper), 'space argument'], cwd=PROJECT,
                                env=environment, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "['space argument']")
