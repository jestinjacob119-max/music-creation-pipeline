"""Real Ruff/mypy canaries on disposable source fixtures, never music evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import importlib.util

PROJECT = Path(__file__).resolve().parents[1]
GATE = PROJECT / 'scripts/check_quality.py'


class QualityGateTests(unittest.TestCase):
    def test_source_changed_between_real_checks_cannot_claim_a_pass(self):
        specification = importlib.util.spec_from_file_location('owned_quality_gate_fixture', GATE)
        assert specification is not None and specification.loader is not None
        module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(module)
        with tempfile.TemporaryDirectory(prefix='music-quality-change-') as tmp:
            root = Path(tmp)
            (root / 'music_pipeline').mkdir()
            (root / 'mypy.ini').write_text((PROJECT / 'mypy.ini').read_text())
            source = root / 'music_pipeline/example.py'
            source.write_text('def value() -> int:\n    return 1\n')
            real_run = subprocess.run
            changed = False

            def run_with_owned_fixture_edit(*args, **kwargs):
                nonlocal changed
                result = real_run(*args, **kwargs)
                if not changed:
                    source.write_text('def value() -> int:\n    return 2\n')
                    changed = True
                return result

            # Actual tools execute; this wrapper only schedules a fixture write.
            with mock.patch.object(module.subprocess, 'run', side_effect=run_with_owned_fixture_edit):
                report = module.check_project(root)
            self.assertTrue(all(row['exit_code'] == 0 for row in report['checks']))
            self.assertEqual(report['status'], 'FAIL')
            self.assertFalse(report['source_unchanged'])

    def test_current_project_passes_the_public_quality_gate(self):
        completed = subprocess.run(
            [sys.executable, str(GATE), '--root', str(PROJECT)],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads(completed.stdout)
        self.assertEqual(report['status'], 'PASS')
        self.assertIn('scripts/check_quality.py', report['source_files'])
        self.assertIn('music_pipeline/engines/local_llm.py', report['source_files'])
        self.assertIn('tests/test_quality_gate.py', report['source_files'])
        self.assertIn('deliver_song.py', report['source_files'])
        self.assertEqual(report['source_file_count'], len(report['source_files']))

    def test_real_failure_canaries_are_not_ignored(self):
        cases = [
            ('ruff', 'import math\n'),
            ('mypy', 'def value() -> int:\n    return "wrong"\n'),
            ('mypy', 'def unchecked():\n    values: list[int] = []\n    values.append("wrong")\n'),
            ('mypy', 'def incomplete(first: int, second):\n    return first\n'),
            ('mypy', 'from missing_music_quality_dependency import value\nvalue()\n'),
        ]
        for expected_tool, contents in cases:
            with self.subTest(contents=contents), tempfile.TemporaryDirectory(prefix='music-quality-canary-') as tmp:
                root = Path(tmp)
                (root / 'music_pipeline').mkdir()
                (root / 'mypy.ini').write_text((PROJECT / 'mypy.ini').read_text())
                (root / '.gitignore').write_text('music_pipeline/\n')
                (root / 'music_pipeline/canary.py').write_text(contents)
                completed = subprocess.run(
                    [sys.executable, str(GATE), '--root', str(root)],
                    capture_output=True, text=True, timeout=90,
                )
                self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
                report = json.loads(completed.stdout)
                self.assertEqual(report['status'], 'FAIL')
                check = next(row for row in report['checks'] if row['tool'] == expected_tool)
                self.assertNotEqual(check['exit_code'], 0, report)
                self.assertIn('music_pipeline/canary.py', report['source_files'])

    def test_empty_scope_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix='music-quality-empty-') as tmp:
            root = Path(tmp)
            (root / 'mypy.ini').write_text((PROJECT / 'mypy.ini').read_text())
            completed = subprocess.run(
                [sys.executable, str(GATE), '--root', str(root)],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertEqual(json.loads(completed.stdout)['status'], 'ERROR')

    def test_valid_fixture_is_checked_by_both_real_tools(self):
        with tempfile.TemporaryDirectory(prefix='music-quality-') as tmp:
            root = Path(tmp)
            (root / 'music_pipeline').mkdir()
            (root / 'mypy.ini').write_text((PROJECT / 'mypy.ini').read_text())
            (root / 'music_pipeline/example.py').write_text('def value() -> int:\n    return 1\n')
            completed = subprocess.run(
                [sys.executable, str(GATE), '--root', str(root)],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(completed.stdout)
            self.assertEqual(report['source_files'], ['music_pipeline/example.py'])
            self.assertEqual([row['tool'] for row in report['checks']], ['ruff', 'mypy'])
            self.assertTrue(all(row['exit_code'] == 0 for row in report['checks']))
