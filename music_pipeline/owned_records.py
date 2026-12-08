"""Bounded, stable, component-wise no-follow records for Task3 evidence."""
import hashlib
import json
import os
from pathlib import Path
import stat

from .delivery import _open_directory, _write_at


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result

    def constant(value):
        raise ValueError('Nonfinite JSON value: '+value)

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (RecursionError, UnicodeError) as exc:
        raise ValueError('Malformed bounded JSON') from exc


def data_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    ).hexdigest()


def identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink)


def read_record(path, limit):
    path = Path(path).absolute()
    directory = _open_directory(path.parent)
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
                raise ValueError('Record must be a bounded unshared regular file')
            raw = stream.read(limit+1)
            stream.seek(0)
            if len(raw) > limit or stream.read(limit+1) != raw or identity(before) != identity(os.fstat(stream.fileno())):
                raise ValueError('Record bytes changed during read')
            bound = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
            if identity(before) != identity(bound):
                raise ValueError('Record identity changed during read')
            current = _open_directory(path.parent)
            try:
                if identity(os.fstat(directory)) != identity(os.fstat(current)):
                    raise ValueError('Record directory changed during read')
            finally:
                os.close(current)
        return raw, before
    finally:
        os.close(directory)


def encode_record(value, *, limit=None):
    """Canonical UTF-8 bytes, bounded during serialization, before any publication."""
    if limit is not None and (type(limit) is not int or limit<1):
        raise ValueError('Explicit positive record byte limit required')
    encoder=json.JSONEncoder(ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)
    parts=[];size=1  # Include the canonical trailing newline in the budget.
    for text in encoder.iterencode(value):
        raw=text.encode('utf-8');size+=len(raw)
        if limit is not None and size>limit:
            raise ValueError('Canonical record exceeds byte limit')
        parts.append(raw)
    return b''.join(parts)+b'\n'


def publish_record(path, value, *, limit=None):
    payload=encode_record(value,limit=limit)
    directory = _open_directory(Path(path).parent)
    try:
        _write_at(directory, Path(path).name, payload)
        os.fsync(directory)
    finally:
        os.close(directory)
    return hashlib.sha256(payload).hexdigest()
