"""Task5A real bootstrap boundaries, never native model/audio or live asset fixtures."""
from dataclasses import FrozenInstanceError
import json
import os
from pathlib import Path

import pytest
from music_pipeline import runtime as r


@pytest.fixture
def config_fixture(tmp_path, monkeypatch):
    monkeypatch.delenv('MUSIC_PIPELINE_CONFIG', raising=False)
    if hasattr(r, '_selected'):
        monkeypatch.setattr(r, '_selected', None)
    root = tmp_path / 'owned output é'
    root.mkdir(mode=0o700)
    value = {'schema_version': 1, 'output_root': str(root),
             'runtime_python': str(tmp_path / 'not-installed-python'),
             'studio_script': str(tmp_path / 'not-installed-studio.py'),
             'renderer_config': str(tmp_path / 'not-installed-renderer.json')}
    path = tmp_path / 'operator.json'
    def write(data=None, raw=None):
        path.write_bytes(raw if raw is not None else json.dumps(value if data is None else data, ensure_ascii=False).encode())
        path.chmod(0o600)
        return path
    write()
    return path, value, root, write


def test_exact_legacy_defaults_do_not_require_installed_assets(monkeypatch):
    monkeypatch.delenv('MUSIC_PIPELINE_CONFIG', raising=False)
    selected = r.load_config()
    assert selected.output_root == Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work')
    assert selected.renderer_config == Path('/Users/jestin/.music-skill/local-config.json')
    assert selected.runtime_python == Path('/opt/anaconda3/bin/python3')
    assert selected.studio_script == Path('/Users/jestin/.hermes/profiles/tessa/skills/music-production/scripts/studio.py')
    assert selected.configured is False


def test_real_owned_root_unicode_spaces_and_no_installed_runtime_required(config_fixture):
    path, value, root, _ = config_fixture
    selected = r.load_config(path)
    assert selected.output_root == root
    assert selected.runtime_python == Path(value['runtime_python'])
    assert not selected.runtime_python.exists()
    assert selected.configured is True
    assert selected.identity()['kind'] == 'operator'
    with pytest.raises(FrozenInstanceError):
        setattr(selected, 'output_root', Path('/'))


@pytest.mark.parametrize('version', [False, True, 0, 2, 999, '1', None])
def test_only_integer_version_one(config_fixture, version):
    path, value, _, write = config_fixture
    write(dict(value, schema_version=version))
    with pytest.raises(ValueError):
        r.load_config(path)


@pytest.mark.parametrize('kind', ['duplicate', 'unknown', 'missing', 'nan', 'non_object', 'bad_utf8', 'oversized'])
def test_strict_json_shape_and_encoded_budget(config_fixture, kind):
    path, value, _, write = config_fixture
    if kind == 'duplicate':
        raw = json.dumps(value).encode()[:-1] + b',"schema_version":1}'
    elif kind == 'unknown':
        raw = json.dumps(dict(value, command='untrusted')).encode()
    elif kind == 'missing':
        raw = json.dumps({k:v for k,v in value.items() if k != 'output_root'}).encode()
    elif kind == 'nan':
        raw = json.dumps(value).encode().replace(b'"schema_version": 1', b'"schema_version": NaN')
    elif kind == 'non_object':
        raw = b'[]'
    elif kind == 'bad_utf8':
        raw = b'\xff'
    else:
        raw = b' ' * 16385
    write(raw=raw)
    with pytest.raises(ValueError):
        r.load_config(path)


@pytest.mark.parametrize('bad', [None, 3, False, {}, [], '', 'relative/file', '/safe/../bad', '/bad\npath', '/bad\tpath', '/bad\rpath', '/bad\x00path', '/bad\x7fpath', '/bad\u0085path', '/'+'é'*2048])
def test_path_fields_never_coerce_repair_or_accept_controls(config_fixture, bad):
    path, value, _, write = config_fixture
    write(dict(value, studio_script=bad))
    with pytest.raises(ValueError):
        r.load_config(path)


@pytest.mark.parametrize('kind', ['missing', 'root', 'home', 'symlink', 'shared_write'])
def test_output_root_is_existing_owned_no_follow_directory(config_fixture, tmp_path, kind):
    path, value, root, write = config_fixture
    if kind == 'missing':
        output = tmp_path / 'missing'
    elif kind == 'root':
        output = Path('/')
    elif kind == 'home':
        output = Path.home()
    elif kind == 'symlink':
        output = tmp_path / 'root-alias'
        output.symlink_to(root, target_is_directory=True)
    else:
        output = root
        root.chmod(0o777)
    write(dict(value, output_root=str(output)))
    with pytest.raises(ValueError):
        r.load_config(path)


@pytest.mark.parametrize('kind', ['file_symlink', 'parent_symlink', 'hardlink', 'shared_write'])
def test_config_path_alias_and_mode_rejection(config_fixture, tmp_path, kind):
    path, _, _, _ = config_fixture
    chosen = path
    if kind == 'file_symlink':
        chosen = tmp_path / 'file-alias.json'
        chosen.symlink_to(path)
    elif kind == 'parent_symlink':
        alias = tmp_path / 'parent-alias'
        alias.symlink_to(tmp_path, target_is_directory=True)
        chosen = alias / path.name
    elif kind == 'hardlink':
        chosen = tmp_path / 'hardlink.json'
        os.link(path, chosen)
    else:
        path.chmod(0o666)
    with pytest.raises(ValueError):
        r.load_config(chosen)


def test_relative_configuration_path_refused(config_fixture, monkeypatch):
    path, _, _, _ = config_fixture
    monkeypatch.chdir(path.parent)
    with pytest.raises(ValueError):
        r.load_config(path.name)


def test_configured_process_never_adopts_later_environment(config_fixture, tmp_path, monkeypatch):
    path, value, root, _ = config_fixture
    monkeypatch.setenv('MUSIC_PIPELINE_CONFIG', str(path))
    first = r.get_runtime()
    second_path = tmp_path / 'second.json'
    second_root = tmp_path / 'second-root'
    second_root.mkdir(mode=0o700)
    second_path.write_text(json.dumps(dict(value, output_root=str(second_root))))
    second_path.chmod(0o600)
    monkeypatch.setenv('MUSIC_PIPELINE_CONFIG', str(second_path))
    assert r.get_runtime() is first
    assert r.get_runtime().output_root == root


def test_selected_file_change_refuses_without_reload(config_fixture, tmp_path, monkeypatch):
    path, value, _, write = config_fixture
    monkeypatch.setenv('MUSIC_PIPELINE_CONFIG', str(path))
    first = r.get_runtime()
    replacement = tmp_path / 'replacement-root'
    replacement.mkdir(mode=0o700)
    write(dict(value, output_root=str(replacement)))
    with pytest.raises(ValueError):
        r.get_runtime()
    with pytest.raises(ValueError):
        first.assert_unchanged()


def test_stable_read_detects_changed_open_file(config_fixture, monkeypatch):
    path, _, _, _ = config_fixture
    original = r.os.read
    touched = False
    def changed(fd, limit):
        nonlocal touched
        data = original(fd, limit)
        if not touched:
            touched = True
            with path.open('ab') as stream:
                stream.write(b' ')
        return data
    monkeypatch.setattr(r.os, 'read', changed)
    with pytest.raises(ValueError):
        r.load_config(path)
