"""Project-local static gate. No installs, model calls, or source-file edits."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

SOURCE_DIRECTORIES = ('music_pipeline', 'scripts', 'tests')
ROOT_SOURCE_FILES = ('deliver_song.py',)
# Retained experiments are deliberately not components of the released pipeline.
UNRELEASED_EXPERIMENTS = frozenset({
    'music_pipeline/engines/regional.py',
    'tests/test_regional.py',
})


def source_inventory(root: Path) -> tuple[list[str], list[str]]:
    files: list[str] = []
    excluded: list[str] = []
    for directory in SOURCE_DIRECTORIES:
        base = root / directory
        if base.is_symlink():
            raise ValueError('Source directories must not be symlinks')
        for path in sorted(base.rglob('*')):
            if path.is_symlink():
                raise ValueError('Source inventory must not hide symlink targets')
            if path.suffix != '.py' or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if relative in UNRELEASED_EXPERIMENTS:
                excluded.append(relative)
            else:
                files.append(relative)
    for relative in ROOT_SOURCE_FILES:
        path = root / relative
        if path.is_symlink():
            raise ValueError('Source inventory must not hide symlink targets')
        if path.is_file():
            files.append(relative)
    files.sort()
    if not files:
        raise ValueError('No project Python source files were found')
    return files, sorted(excluded)


def check_project(root: Path) -> dict[str, Any]:
    root = root.resolve(strict=True)
    configuration = root / 'mypy.ini'
    if configuration.is_symlink() or not configuration.is_file():
        raise ValueError('A project-local regular mypy.ini is required')
    files, excluded = source_inventory(root)
    original_hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files}
    configuration_hash = hashlib.sha256(configuration.read_bytes()).hexdigest()
    environment = dict(os.environ)
    # Retain the caller's explicit safety environment even for isolated tools.
    environment.pop('MYPYPATH', None)
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    commands = [
        ('ruff', [sys.executable, '-I', '-m', 'ruff', 'check', '--isolated',
                  '--no-cache', '--select', 'F', *files]),
        ('mypy', [sys.executable, '-I', '-m', 'mypy', '--config-file',
                  str(configuration), '--no-incremental', '--cache-dir',
                  os.devnull, *files]),
    ]
    checks: list[dict[str, Any]] = []
    for name, command in commands:
        result = subprocess.run(command, cwd=root, env=environment,
                                capture_output=True, text=True, timeout=180)
        checks.append({'tool': name, 'command': command,
                       'exit_code': result.returncode,
                       'stdout': result.stdout, 'stderr': result.stderr})
    final_files, final_excluded = source_inventory(root)
    final_hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in final_files}
    source_unchanged = (files == final_files and excluded == final_excluded
                        and original_hashes == final_hashes
                        and not configuration.is_symlink()
                        and configuration_hash == hashlib.sha256(configuration.read_bytes()).hexdigest())
    return {
        'status': 'PASS' if source_unchanged and all(row['exit_code'] == 0 for row in checks) else 'FAIL',
        'source_unchanged': source_unchanged,
        'root': str(root), 'source_file_count': len(files), 'source_files': files,
        'source_sha256': original_hashes, 'final_source_sha256': final_hashes,
        'excluded_unreleased_experiments': excluded,
        'configuration_sha256': configuration_hash,
        'checks': checks,
        'limits': ['All released Python files are checked, not a claim of full strict typing.',
                   'Heterogeneous validated JSON boundaries retain explicit Any types.',
                   'No runtime/audio/musical acceptance is established by this gate.'],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    arguments = parser.parse_args()
    try:
        report = check_project(arguments.root)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps({'status': 'ERROR', 'error': str(error)}, indent=2))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
