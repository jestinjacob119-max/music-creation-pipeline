"""Additional strict bootstrap admission cases beyond preserved Stage A tests."""
import json
import os
from pathlib import Path

import pytest
from music_pipeline import runtime


def fixture_config(tmp_path):
    output = tmp_path / 'output'
    output.mkdir(mode=0o700)
    parent = tmp_path / 'config-parent'
    parent.mkdir(mode=0o700)
    config = parent / 'operator.json'
    config.write_text(json.dumps({'schema_version': 1, 'output_root': str(output),
        'runtime_python': str(tmp_path / 'unavailable-python'), 'studio_script': str(tmp_path / 'unavailable-studio'),
        'renderer_config': str(tmp_path / 'unavailable-renderer')}))
    return config


def test_writable_config_parent_chain_is_not_trusted(tmp_path):
    config = fixture_config(tmp_path)
    config.parent.chmod(0o777)
    with pytest.raises(ValueError):
        runtime.load_config(config)


def test_reparented_config_during_read_is_not_a_stable_named_selection(tmp_path, monkeypatch):
    config = fixture_config(tmp_path)
    original = os.read
    moved = False
    def read(fd, limit):
        nonlocal moved
        raw = original(fd, limit)
        if not moved:
            moved = True
            config.parent.rename(tmp_path / 'moved-parent')
        return raw
    monkeypatch.setattr(runtime.os, 'read', read)
    with pytest.raises(ValueError):
        runtime.load_config(config)


def test_executable_symlink_spelling_is_preserved_not_followed_for_pure_import(tmp_path):
    config = fixture_config(tmp_path)
    target = tmp_path / 'executable-target'
    target.write_text('not an executable; never invoked')
    alias = tmp_path / 'executable-alias'
    alias.symlink_to(target)
    value = json.loads(config.read_text())
    value['runtime_python'] = str(alias)
    config.write_text(json.dumps(value))
    assert runtime.load_config(config).runtime_python == Path(alias)
