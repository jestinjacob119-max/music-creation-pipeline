"""Subprocess proof that the fast entry is closed, isolated and stdlib-only."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

PROJECT = Path(__file__).resolve().parents[1]


class FastEntryTests(unittest.TestCase):
    def call(self, *args):
        return subprocess.run([sys.executable, '-I', '-B', str(PROJECT / 'scripts/check_fast.py'), *args],
                              cwd=PROJECT, env=dict(os.environ), capture_output=True, text=True, timeout=90)

    def test_actual_closed_fast_command(self):
        result = self.call('--music-test-lane=synthetic')
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('Ran ', result.stderr)
        self.assertIn('OK', result.stderr)
        self.assertIn('stdlib fast tier', result.stdout)

    def test_cannot_widen_to_native_or_arbitrary_collection(self):
        for arguments in (('--music-test-lane=native',), ('tests/test_cli.py',), ('--real-audio',)):
            with self.subTest(arguments=arguments):
                result = self.call(*arguments)
                self.assertEqual(result.returncode, 2, result.stderr)

    def test_barriers_are_installed_before_test_import_even_under_isolation(self):
        code = '''import importlib.util,sys
from pathlib import Path
root=Path(sys.argv[1])
spec=importlib.util.spec_from_file_location('fast_entry',root/'scripts/check_fast.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.install_barriers()
import socket,subprocess
for action in (lambda:socket.socket().connect(('127.0.0.1',1234)), lambda:subprocess.run([sys.executable,'-c','raise SystemExit(0)'])):
    try:action()
    except PermissionError:continue
    raise AssertionError('Fast barrier allowed a side effect')
assert 'pytest' not in sys.modules
'''
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(PROJECT)],
                                cwd=PROJECT, env=dict(os.environ), capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
