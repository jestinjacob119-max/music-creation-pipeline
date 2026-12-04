"""Trusted process-operator settings. Musical/model JSON never selects paths."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
import threading

_MAX_BYTES = 16384
_FIELDS = frozenset({'schema_version', 'output_root', 'runtime_python', 'studio_script', 'renderer_config'})
_PATH_FIELDS = ('output_root', 'runtime_python', 'studio_script', 'renderer_config')
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _path(value: object) -> Path:
    if type(value) is not str or not value:
        raise ValueError('Expected a nonempty absolute operator path')
    try:
        raw = value.encode('utf-8', errors='strict')
    except UnicodeError as exc:
        raise ValueError('Invalid operator path encoding') from exc
    if len(raw) > 4096 or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value):
        raise ValueError('Operator path exceeds byte/control limits')
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Operator paths must be absolute without parent traversal')
    return path


def _directory(path: Path) -> int:
    """Return an opened no-follow directory, including every parent component."""
    fd = os.open(path.anchor, _DIR_FLAGS)
    try:
        for component in path.parts[1:]:
            parent = os.fstat(fd)
            if parent.st_uid not in (0, os.getuid()) or parent.st_mode & 0o022:
                raise ValueError('Operator parent chain must not permit untrusted replacement')
            child = os.open(component, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        directory = os.fstat(fd)
        if directory.st_uid not in (0, os.getuid()) or directory.st_mode & 0o022:
            raise ValueError('Operator directory must not be shared-write')
        return fd
    except BaseException:
        os.close(fd)
        raise


def _signature(value: os.stat_result) -> tuple[int, ...]:
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_mode, value.st_nlink, value.st_uid)


def _read_operator_file(path: Path) -> bytes:
    parent = _directory(path.parent)
    fd = None
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_mode & 0o022 or before.st_uid != os.getuid()
                or before.st_size > _MAX_BYTES):
            raise ValueError('Configuration must be owned, private-write, bounded and unshared')
        chunks = []
        total = 0
        while total <= _MAX_BYTES:
            chunk = os.read(fd, min(4096, _MAX_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > _MAX_BYTES:
            raise ValueError('Configuration exceeds encoded byte budget')
        after = os.fstat(fd)
        named = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        if _signature(before) != _signature(after) or _signature(after) != _signature(named):
            raise ValueError('Configuration changed during bounded read')
        current_parent = _directory(path.parent)
        try:
            current = os.fstat(current_parent)
            opened = os.fstat(parent)
            if (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError('Configuration parent changed during bounded read')
        finally:
            os.close(current_parent)
        return b''.join(chunks)
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def _pairs(items: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in items:
        if key in result:
            raise ValueError('Duplicate operator configuration key')
        result[key] = value
    return result


def _constant(value: str) -> object:
    raise ValueError('Nonfinite JSON constants are forbidden: ' + value)


@dataclass(frozen=True)
class RuntimeConfig:
    output_root: Path
    runtime_python: Path
    studio_script: Path
    renderer_config: Path
    config_path: Path | None = None
    config_sha256: str | None = None

    @property
    def configured(self) -> bool:
        return self.config_path is not None

    def identity(self) -> dict[str, object]:
        """Comparison-only data. Never use stored identity paths as authority."""
        return {'version': 1, 'kind': 'operator' if self.configured else 'legacy',
                'config_sha256': self.config_sha256,
                **{key: str(getattr(self, key)) for key in _PATH_FIELDS}}

    def assert_unchanged(self) -> None:
        if self.config_path is not None:
            try:
                digest = hashlib.sha256(_read_operator_file(self.config_path)).hexdigest()
            except OSError as exc:
                raise ValueError('Selected operator configuration is no longer readable') from exc
            if digest != self.config_sha256:
                raise ValueError('Selected operator configuration changed; no silent reload')


def load_config(config_path: str | Path | None = None) -> RuntimeConfig:
    """Explicit trusted loader; callers in production use frozen get_runtime()."""
    selection = config_path if config_path is not None else os.environ.get('MUSIC_PIPELINE_CONFIG')
    if selection is None:
        return RuntimeConfig(
            Path('/Users/jestin/Desktop/OutPut/Music-Work'),
            Path('/opt/anaconda3/bin/python3'),
            Path('/Users/jestin/.hermes/profiles/tessa/skills/music-production/scripts/studio.py'),
            Path('/Users/jestin/.music-skill/local-config.json'))
    path = _path(str(selection) if isinstance(selection, Path) else selection)
    try:
        raw = _read_operator_file(path)
        value = json.loads(raw.decode('utf-8', errors='strict'), object_pairs_hook=_pairs,
                           parse_constant=_constant)
        if type(value) is not dict or set(value) != _FIELDS:
            raise ValueError('Operator configuration requires exactly the declared fields')
        if type(value['schema_version']) is not int or value['schema_version'] != 1:
            raise ValueError('Unsupported operator configuration version')
        paths = {key: _path(value[key]) for key in _PATH_FIELDS}
        output = paths['output_root']
        if output == Path(output.anchor) or output == Path.home().absolute():
            raise ValueError('Filesystem root and user home cannot be output roots')
        directory = _directory(output)
        try:
            owner = os.fstat(directory)
            if owner.st_uid != os.getuid() or owner.st_mode & 0o022:
                raise ValueError('Output root must be operator-owned and not shared-write')
        finally:
            os.close(directory)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Invalid or unreadable operator configuration') from exc
    return RuntimeConfig(output, paths['runtime_python'], paths['studio_script'],
                         paths['renderer_config'], path, hashlib.sha256(raw).hexdigest())


_lock = threading.Lock()
_selected: RuntimeConfig | None = None


def get_runtime() -> RuntimeConfig:
    """Select once per process; file changes refuse rather than adopting new paths."""
    global _selected
    with _lock:
        if _selected is None:
            _selected = load_config()
        _selected.assert_unchanged()
        return _selected
