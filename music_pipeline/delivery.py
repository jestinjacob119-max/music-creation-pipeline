"""Exact plain-text/WAV packages, not musical-quality or rights certification.

Publication is qualified on macOS/APFS. Same-user hostile directory reparenting
outside the trusted output tree and machine/power-loss recovery are not promised.
"""
from contextlib import ExitStack
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import uuid
import wave

from .runtime import get_runtime

_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def __getattr__(name: str) -> Path:
    if name == 'DEFAULT_ROOT':
        return get_runtime().output_root
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def _default_root() -> Path:
    override = globals().get('DEFAULT_ROOT')
    return override if isinstance(override, Path) else get_runtime().output_root


def _publish_exclusive(source_fd, source_name, dest_fd, dest_name):
    """Use macOS SDK sys/stdio.h RENAME_EXCL (0x00000004), never replace."""
    if sys.platform != 'darwin':
        raise NotImplementedError('Exclusive publication is qualified on macOS only')
    library = ctypes.CDLL(None, use_errno=True)
    try:
        rename = library.renameatx_np
    except AttributeError as exc:
        raise RuntimeError('Native exclusive rename is unavailable') from exc
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(source_fd, os.fsencode(source_name), dest_fd, os.fsencode(dest_name), 0x00000004):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), dest_name)


def _publish_exclusive_dir(source_fd, source_name, dest_fd, dest_name):
    """Non-replacing directory publication for core POSIX run/review setup."""
    if sys.platform == 'darwin':
        return _publish_exclusive(source_fd, source_name, dest_fd, dest_name)
    if sys.platform.startswith('linux'):
        library = ctypes.CDLL(None, use_errno=True)
        renameat2 = getattr(library, 'renameat2', None)
        if renameat2 is not None:
            renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
            renameat2.restype = ctypes.c_int
            if renameat2(source_fd, os.fsencode(source_name), dest_fd, os.fsencode(dest_name), 1) == 0:
                return
            error = ctypes.get_errno()
            if error != errno.ENOSYS:
                raise OSError(error, os.strerror(error), dest_name)
    try:
        os.stat(dest_name, dir_fd=dest_fd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), dest_name)
    os.rename(source_name, dest_name, src_dir_fd=source_fd, dst_dir_fd=dest_fd)


def _validate_tags(tags, provenance=None):
    if not isinstance(tags, (list, tuple)) or not tags:
        raise ValueError('Tags must be a nonempty list of strings')
    if any(not isinstance(tag, str) or not tag.strip() or tag != tag.strip() for tag in tags):
        raise ValueError('Tags must contain nonblank, unpadded strings')
    if len(tags) != len({tag.casefold() for tag in tags}):
        raise ValueError('Duplicate tags are not allowed')
    for tag in tags:
        if tag.casefold() in {'royalty-free', 'copyright-free', 'public domain',
                              'commercially cleared', 'human-made', 'guaranteed original'}:
            raise ValueError('Tags cannot assert unverified rights or authorship')
        if ',' in tag or any(ord(c) < 32 or ord(c) == 127 for c in tag):
            raise ValueError(f'Tag contains a comma or control character: {tag!r}')
    vocabulary = provenance.get('tag_vocabulary') if isinstance(provenance, dict) else None
    if vocabulary is None:
        return 'UNVERIFIED'
    if not isinstance(vocabulary, list) or not all(isinstance(t, str) for t in vocabulary):
        raise ValueError('tag_vocabulary must be a list of strings')
    if any(t not in vocabulary for t in tags):
        raise ValueError('Tag is not in the caller-supplied vocabulary')
    return 'INPUT_VOCABULARY_MATCH'


def _validate_destination(destination, output_root):
    destination, root = Path(destination), Path(output_root)
    if '..' in destination.parts or '..' in root.parts:
        raise ValueError('Path traversal is not allowed')
    destination, root = destination.absolute(), root.absolute()
    try:
        parts = destination.relative_to(root).parts
    except ValueError as exc:
        raise ValueError(f'Destination must be within output_root {root}') from exc
    if not parts:
        raise ValueError('Destination must be a child of output_root')
    return root, destination, parts


def _open_descendant(root_fd, parts):
    fd = os.dup(root_fd)
    try:
        for part in parts:
            next_fd = os.open(part, _DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _open_from_reachable_ancestor(target, blocked_index):
    """Open target when an intermediate ancestor (e.g. macOS TCC Desktop) blocks open."""
    parts = target.parts[1:]
    for index in range(blocked_index):
        prefix = Path(target.anchor, *parts[:index + 1])
        st = os.lstat(prefix)
        if stat.S_ISLNK(st.st_mode):
            raise OSError(errno.ELOOP, os.strerror(errno.ELOOP), str(prefix))
    for index in range(blocked_index, len(parts)):
        prefix = Path(target.anchor, *parts[:index + 1])
        st = os.lstat(prefix)
        if stat.S_ISLNK(st.st_mode):
            raise OSError(errno.ELOOP, os.strerror(errno.ELOOP), str(prefix))
        try:
            anchor_fd = os.open(prefix, _DIRECTORY_FLAGS)
        except PermissionError:
            if index == len(parts) - 1:
                raise
            continue
        try:
            return _open_descendant(anchor_fd, parts[index + 1:])
        finally:
            os.close(anchor_fd)
    raise PermissionError(errno.EPERM, os.strerror(errno.EPERM), str(target))


def _open_directory(path):
    target = Path(path)
    if not target.is_absolute() or '..' in target.parts:
        raise ValueError('Directory path must be absolute without parent traversal')
    fd = os.open(target.anchor, _DIRECTORY_FLAGS)
    parts = target.parts[1:]
    try:
        for index, part in enumerate(parts):
            try:
                next_fd = os.open(part, _DIRECTORY_FLAGS, dir_fd=fd)
            except PermissionError:
                os.close(fd)
                fd = -1
                return _open_from_reachable_ancestor(target, index)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        if fd >= 0:
            os.close(fd)
        raise


def _identity(fd):
    value = os.fstat(fd)
    return value.st_dev, value.st_ino


def _assert_bindings(root, root_fd, parent_fd, parts):
    with ExitStack() as stack:
        current_root = _open_directory(root)
        stack.callback(os.close, current_root)
        current_parent = _open_descendant(current_root, parts[:-1])
        stack.callback(os.close, current_parent)
        if _identity(current_root) != _identity(root_fd) or _identity(current_parent) != _identity(parent_fd):
            raise ValueError('Output directory identity changed during export')


def _wav_info(stream):
    try:
        stream.seek(0)
        with wave.open(stream, 'rb') as audio:
            frames, channels, width = audio.getnframes(), audio.getnchannels(), audio.getsampwidth()
            if frames <= 0:
                raise ValueError('Source WAV has empty payload')
            remaining = frames
            while remaining:
                count = min(remaining, 65536)
                if len(audio.readframes(count)) != count * channels * width:
                    raise ValueError('Source WAV has truncated payload')
                remaining -= count
            return {'channels': channels, 'sample_rate': audio.getframerate(),
                    'bits_per_sample': width * 8, 'frames': frames}
    except (wave.Error, EOFError) as exc:
        raise ValueError(f'Invalid PCM WAV file: {exc}') from exc


def _write_at(stage_fd, name, data):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=stage_fd)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def export_piece(source_wav, destination, description, tags, provenance, *, output_root=None,
                 audition_status='PENDING'):
    """Package exact bytes in a unique folder; keep audition and rights separate.

    Existing output_root and destination.parent are required. All destination
    components are opened no-follow, and all writes use anchored descriptors.
    The source is copied then its staged PCM payload is independently checked.
    """
    source_wav, returned_destination = Path(source_wav), Path(destination)
    source_fd = os.open(source_wav, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with ExitStack() as stack:
        source = stack.enter_context(os.fdopen(source_fd, 'rb'))
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError('Source WAV must be a regular file')
        _wav_info(source)
        source.seek(0)
        word_count = len(description.split())
        if not 170 <= word_count <= 190:
            raise ValueError(f'Description.md must contain 170–190 words; got {word_count}')
        tag_status = _validate_tags(tags, provenance)
        provenance_copy = json.loads(json.dumps(provenance, allow_nan=False))
        if audition_status not in {'PENDING', 'EXPLICIT_HUMAN_APPROVAL_RECORDED'}:
            raise ValueError('Unsupported explicit audition status')
        if (isinstance(provenance_copy, dict)
                and provenance_copy.get('audition_status', audition_status) != audition_status):
            raise ValueError('Audition status contradicts approval provenance')
        if audition_status != 'PENDING' and (not isinstance(provenance_copy, dict)
                or provenance_copy.get('audition_status') != audition_status):
            raise ValueError('Recorded approval requires matching explicit provenance')
        root, destination, parts = _validate_destination(
            returned_destination, output_root if output_root is not None else _default_root())
        root_fd = _open_directory(root)
        stack.callback(os.close, root_fd)
        parent_fd = _open_descendant(root_fd, parts[:-1])
        stack.callback(os.close, parent_fd)
        try:
            target_info = os.stat(parts[-1], dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            target_info = None
        if target_info is not None:
            if stat.S_ISLNK(target_info.st_mode):
                raise ValueError('Symlink destination is not allowed')
            raise FileExistsError(f'Delivery destination already exists: {destination}')
        stage_name = '.music-delivery-' + uuid.uuid4().hex
        os.mkdir(stage_name, 0o700, dir_fd=root_fd)
        stage_fd = os.open(stage_name, _DIRECTORY_FLAGS, dir_fd=root_fd)
        created = []
        published = False
        try:
            audio_fd = os.open('music.wav', os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                               0o600, dir_fd=stage_fd)
            created.append('music.wav')
            with os.fdopen(audio_fd, 'w+b') as output:
                shutil.copyfileobj(source, output, length=1024*1024)
                output.flush()
                os.fsync(output.fileno())
                audio_info = _wav_info(output)
                output.seek(0)
                digest = hashlib.file_digest(output, 'sha256').hexdigest()
            receipt = {'export_status': 'PACKAGED', 'audition_status': audition_status,
                       'description_word_count': word_count, 'audio': audio_info,
                       'audio_sha256': digest, 'provenance': provenance_copy,
                       'tag_validation_status': tag_status}
            payloads = {
                'Description.md': (description.strip()+'\n').encode('utf-8'),
                'Tags.md': (', '.join(tags)+'\n').encode('utf-8'),
                'production.json': (json.dumps(receipt, indent=2, ensure_ascii=False,
                                               allow_nan=False)+'\n').encode('utf-8')}
            for name, data in payloads.items():
                created.append(name)
                _write_at(stage_fd, name, data)
            os.fsync(stage_fd)
            _assert_bindings(root, root_fd, parent_fd, parts)
            _publish_exclusive(root_fd, stage_name, parent_fd, parts[-1])
            published = True
            os.fsync(parent_fd)
        finally:
            if not published:
                for name in created:
                    try:
                        os.unlink(name, dir_fd=stage_fd)
                    except FileNotFoundError:
                        pass
                try:
                    entry = os.stat(stage_name, dir_fd=root_fd, follow_symlinks=False)
                    original = os.fstat(stage_fd)
                    if (entry.st_dev, entry.st_ino) == (original.st_dev, original.st_ino):
                        os.rmdir(stage_name, dir_fd=root_fd)
                except FileNotFoundError:
                    pass
            os.close(stage_fd)
    return returned_destination
