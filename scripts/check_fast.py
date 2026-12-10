"""Closed stdlib fast tier. Not the full synthetic suite or native qualification."""
import argparse
import importlib.abc
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
TEST_MODULES = ('test_contract_safety', 'test_study', 'test_novelty', 'test_task5_fast_contracts')


def install_barriers():
    """Default deny before collection, including when -I ignores PYTHONPATH."""
    required = {'MUSIC_REAL_AUDIO': '0', 'MUSIC_REAL_MODEL': '0', 'MUSIC_REAL_SINGING': '0',
                'PYTHONDONTWRITEBYTECODE': '1'}
    if any(os.environ.get(key) != value for key, value in required.items()):
        raise ValueError('Fast tier requires all native flags frozen to zero and no bytecode')
    scratch = Path(os.environ['TMPDIR'])
    if not scratch.is_absolute() or scratch.is_symlink() or not scratch.is_dir():
        raise ValueError('Explicit existing no-alias TMPDIR required')
    sys.dont_write_bytecode = True
    environment = dict(os.environ)
    sys.path.insert(0, str(PROJECT / 'tests'))
    # This stdlib policy is loaded before any tests or production components.
    from music_test_policy import audit_policy

    def audit(event, arguments):
        audit_policy(event, arguments, lane='synthetic', environment=environment)
        if event.startswith('socket.') or event in {'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.fork'}:
            raise PermissionError('Fast tier forbids backend, subprocess and network effects')
        if event == 'open':
            path, mode, flags = arguments
            writing = (isinstance(mode, str) and any(c in mode for c in 'wax+')) or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC))
            if writing and not isinstance(path, int):
                target = Path(os.fsdecode(path)).absolute()
                if not target.is_relative_to(scratch) or '..' in target.parts:
                    raise PermissionError('Fast writes require owned scratch fixtures')
        if event in {'os.remove', 'os.rmdir', 'os.rename', 'os.mkdir', 'os.symlink', 'os.link'}:
            path = Path(os.fsdecode(arguments[0])).absolute()
            if not path.is_relative_to(scratch) or '..' in path.parts:
                raise PermissionError('Fast filesystem effects require owned scratch fixtures')
    sys.addaudithook(audit)

    class StdlibOnly(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            top = fullname.split('.')[0]
            if top not in sys.stdlib_module_names and top not in {'music_pipeline', 'music_test_policy', 'test_task5_integration', *TEST_MODULES}:
                raise ImportError('Fast tier forbids third-party/unselected import: ' + fullname)
            return None
    sys.meta_path.insert(0, StdlibOnly())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--music-test-lane', choices=('synthetic',), default='synthetic')
    parser.parse_args()
    try:
        install_barriers()
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))
    sys.path.insert(0, str(PROJECT))
    import unittest
    suite = unittest.defaultTestLoader.loadTestsFromNames(TEST_MODULES)
    print('stdlib fast tier; closed named subset; no model/bank/third-party/native execution', flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
