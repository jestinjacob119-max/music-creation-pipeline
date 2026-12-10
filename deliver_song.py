#!/usr/bin/env python3
"""Deliver a finished song into the Output files convention.

Places each finished piece in its own folder under
  /Users/jestin/Desktop/OutPut/Music_Works/Output files/<Song Title>/
containing:
  - <Song Title>.wav        (the render, named after the song - never "music.wav")
  - Description.md          (story + feelings only, for listener comparison)
  - Tags.md                 (>= 20 searchable tags: emotions, situations, ...)
  - plus any provenance files passed with --copy (lyrics.txt, brief.json, production.json)

Usage:
  deliver_song.py --title "Hold the Morning" \
      --audio /path/preview/music.wav \
      --description /path/description.md \
      --tags /path/tags.txt \
      --copy /path/lyrics.txt --copy /path/brief.json --copy /path/production.json
"""
from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from typing import Any
import uuid

OUT_ROOT = Path("/Users/jestin/Desktop/OutPut/Music_Works/Output files")
MIN_TAGS = 20
FORBIDDEN_TAG_TERMS = frozenset({
    "royalty-free",
    "copyright-free",
    "public domain",
    "commercially cleared",
    "human-made",
    "guaranteed original",
})
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_FILE_READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW
_RENAME_EXCL = 0x00000004


def _has_control_chars(value: str) -> bool:
    return any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)


def validate_title(raw_title: str) -> str:
    title = raw_title.strip()
    if (
        not title
        or title in {".", ".."}
        or title.startswith(".")
        or "/" in title
        or "\\" in title
        or ":" in title
        or _has_control_chars(title)
        or len(f"{title}.wav".encode("utf-8")) > 255
    ):
        raise ValueError(
            "Title must be a safe single folder name (non-empty, not '.'/'..'/hidden, "
            "and without '/', '\\', ':', or control characters)"
        )
    return title


def parse_tags(raw: str) -> list[str]:
    parts = [p.strip() for chunk in raw.splitlines() for p in chunk.split(",")]
    tags: list[str] = []
    seen: set[str] = set()
    for t in parts:
        if not t:
            continue
        if _has_control_chars(t):
            raise ValueError(f"Tag contains control characters: {t!r}")
        key = t.casefold()
        if key in seen:
            continue
        seen.add(key)
        tags.append(t)
    return tags


def _open_descendant(root_fd: int, parts: tuple[str, ...]) -> int:
    fd = os.dup(root_fd)
    try:
        for part in parts:
            next_fd = os.open(part, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _open_from_reachable_ancestor(target: Path, blocked_index: int) -> int:
    parts = target.parts[1:]
    for index in range(blocked_index):
        prefix = Path(target.anchor, *parts[: index + 1])
        st = os.lstat(prefix)
        if stat.S_ISLNK(st.st_mode):
            raise OSError(errno.ELOOP, os.strerror(errno.ELOOP), str(prefix))
    for index in range(blocked_index, len(parts)):
        prefix = Path(target.anchor, *parts[: index + 1])
        st = os.lstat(prefix)
        if stat.S_ISLNK(st.st_mode):
            raise OSError(errno.ELOOP, os.strerror(errno.ELOOP), str(prefix))
        try:
            anchor_fd = os.open(prefix, _DIR_FLAGS)
        except PermissionError:
            if index == len(parts) - 1:
                raise
            continue
        try:
            return _open_descendant(anchor_fd, parts[index + 1 :])
        finally:
            os.close(anchor_fd)
    raise PermissionError(errno.EPERM, os.strerror(errno.EPERM), str(target))


def _open_directory_nofollow(path: Path) -> int:
    target = Path(path).absolute()
    if ".." in target.parts:
        raise ValueError(f"Path traversal is not allowed: {path}")
    parts = target.parts[1:]
    fd = os.open(target.anchor or "/", _DIR_FLAGS)
    try:
        for index, part in enumerate(parts):
            try:
                next_fd = os.open(part, _DIR_FLAGS, dir_fd=fd)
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


def _ensure_directory_nofollow(path: Path) -> int:
    target = Path(path).absolute()
    if ".." in target.parts:
        raise ValueError(f"Path traversal is not allowed: {path}")
    if target == Path(target.anchor or "/"):
        raise ValueError(f"Output root cannot be filesystem root: {target}")
    try:
        return _open_directory_nofollow(target)
    except FileNotFoundError:
        parent_fd = _ensure_directory_nofollow(target.parent)
        try:
            try:
                os.mkdir(target.name, 0o755, dir_fd=parent_fd)
            except FileExistsError:
                pass
            return os.open(target.name, _DIR_FLAGS, dir_fd=parent_fd)
        finally:
            os.close(parent_fd)


def _open_regular_nofollow(path: Path) -> int:
    target = Path(path).absolute()
    if ".." in target.parts:
        raise ValueError(f"Path traversal is not allowed: {path}")
    parent_fd = _open_directory_nofollow(target.parent)
    try:
        fd = os.open(target.name, _FILE_READ_FLAGS, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Path is not a regular file: {path}")
        return fd
    except BaseException:
        os.close(fd)
        raise


def _read_text_nofollow(path: Path) -> str:
    fd = _open_regular_nofollow(path)
    with os.fdopen(fd, "r", encoding="utf-8") as stream:
        return stream.read()


def _resolve_tool(name: str) -> str:
    exe = shutil.which(name) or f"/opt/homebrew/bin/{name}"
    if not Path(exe).is_file():
        raise ValueError(f"{name} executable not found: {exe}")
    return exe


def _sha256_fd(fd: int) -> str:
    os.lseek(fd, 0, os.SEEK_SET)
    digest = hashlib.sha256()
    while True:
        chunk = os.read(fd, 1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
    return digest.hexdigest()


def validate_audio_fd(audio_fd: int) -> dict[str, Any]:
    ffprobe = _resolve_tool("ffprobe")
    ffmpeg = shutil.which("ffmpeg") or str(Path(ffprobe).with_name("ffmpeg"))
    if not Path(ffmpeg).is_file():
        ffmpeg = _resolve_tool("ffmpeg")

    fd_target = f"/dev/fd/{audio_fd}"
    os.lseek(audio_fd, 0, os.SEEK_SET)
    probe_res = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_type,sample_rate,channels,codec_name:format=duration",
            "-of",
            "json",
            fd_target,
        ],
        capture_output=True,
        text=True,
        pass_fds=(audio_fd,),
        timeout=60,
    )
    if probe_res.returncode != 0:
        raise ValueError(f"ffprobe failed: {probe_res.stderr.strip()}")
    try:
        info = json.loads(probe_res.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("ffprobe returned invalid JSON") from exc

    streams = info.get("streams")
    if not isinstance(streams, list) or not streams or not isinstance(streams[0], dict):
        raise ValueError("Audio file has no audio stream")
    stream = streams[0]
    if stream.get("codec_type") != "audio":
        raise ValueError("Selected stream is not an audio stream")
    codec = stream.get("codec_name")
    if not isinstance(codec, str) or not codec.startswith("pcm_"):
        raise ValueError(f"Audio must be PCM WAV, got codec {codec!r}")
    try:
        sample_rate = int(stream["sample_rate"])
        channels = int(stream["channels"])
        duration = float(info["format"]["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Audio probe metadata is missing sample_rate, channels, or duration") from exc
    if sample_rate <= 0 or channels <= 0 or duration <= 0:
        raise ValueError("Audio metadata has non-positive sample_rate, channels, or duration")

    os.lseek(audio_fd, 0, os.SEEK_SET)
    decode_res = subprocess.run(
        [ffmpeg, "-v", "error", "-nostdin", "-i", fd_target, "-f", "null", "-"],
        capture_output=True,
        text=True,
        pass_fds=(audio_fd,),
        timeout=120,
    )
    if decode_res.returncode != 0:
        detail = decode_res.stderr.strip() or f"exit {decode_res.returncode}"
        raise ValueError(f"ffmpeg decode failed: {detail}")

    return info


def validate_audio(audio: Path) -> dict[str, Any]:
    audio_fd = _open_regular_nofollow(audio)
    try:
        return validate_audio_fd(audio_fd)
    finally:
        os.close(audio_fd)


def _publish_exclusive_dir(out_fd: int, stage_name: str, dest_name: str) -> None:
    if sys.platform == "darwin":
        library = ctypes.CDLL(None, use_errno=True)
        rename = library.renameatx_np
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        if rename(out_fd, os.fsencode(stage_name), out_fd, os.fsencode(dest_name), _RENAME_EXCL):
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err), dest_name)
        return
    try:
        os.stat(dest_name, dir_fd=out_fd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), dest_name)
    os.rename(stage_name, dest_name, src_dir_fd=out_fd, dst_dir_fd=out_fd)


def _write_bytes_exclusive(dir_fd: int, name: str, data: bytes) -> None:
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dir_fd)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        raise


def _copy_fd_exclusive(src_fd: int, dir_fd: int, name: str) -> None:
    dst_fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dir_fd)
    try:
        with os.fdopen(dst_fd, "wb") as dst_stream:
            os.lseek(src_fd, 0, os.SEEK_SET)
            while True:
                chunk = os.read(src_fd, 1024 * 1024)
                if not chunk:
                    break
                dst_stream.write(chunk)
            dst_stream.flush()
            os.fsync(dst_stream.fileno())
    except BaseException:
        raise


def _cleanup_stage(out_fd: int, stage_name: str) -> None:
    try:
        stage_fd = os.open(stage_name, _DIR_FLAGS, dir_fd=out_fd)
    except FileNotFoundError:
        return
    try:
        for entry in os.listdir(stage_fd):
            os.unlink(entry, dir_fd=stage_fd)
    finally:
        os.close(stage_fd)
    os.rmdir(stage_name, dir_fd=out_fd)


def deliver(
    *,
    title: str,
    audio: Path,
    description_path: Path,
    tags_path: Path,
    copy_paths: list[Path],
    out_root: Path,
) -> Path:
    safe_title = validate_title(title)

    # Validate inputs and open regular files no-follow before touching out_root.
    audio_fd = _open_regular_nofollow(audio)
    copy_fds: list[tuple[str, int]] = []
    try:
        desc = _read_text_nofollow(description_path).strip()
        if not desc:
            raise ValueError("description is empty")

        tags = parse_tags(_read_text_nofollow(tags_path))
        if len(tags) < MIN_TAGS:
            raise ValueError(f"need >= {MIN_TAGS} tags, got {len(tags)}")
        bad = [t for t in tags if t.casefold() in FORBIDDEN_TAG_TERMS]
        if bad:
            raise ValueError(f"invalid tags: {bad}")

        wav_name = f"{safe_title}.wav"
        reserved_names = {wav_name.casefold(), "description.md", "tags.md"}
        seen_copy_names: set[str] = set()
        for copy_path in copy_paths:
            src_fd = _open_regular_nofollow(copy_path)
            try:
                name = copy_path.name
                folded = name.casefold()
                if folded in reserved_names:
                    raise ValueError(f"--copy filename collides with delivered file: {name}")
                if folded in seen_copy_names:
                    raise ValueError(f"duplicate --copy basename: {name}")
                seen_copy_names.add(folded)
                copy_fds.append((name, src_fd))
            except BaseException:
                os.close(src_fd)
                raise

        source_sha256 = _sha256_fd(audio_fd)
        validate_audio_fd(audio_fd)

        out_root_abs = Path(out_root).absolute()
        out_fd = _ensure_directory_nofollow(out_root_abs)
        try:
            song_dir = out_root_abs / safe_title
            if song_dir.parent != out_root_abs:
                raise ValueError(f"Destination escaped output root: {song_dir}")
            try:
                os.stat(safe_title, dir_fd=out_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise FileExistsError(f"destination already exists: {song_dir} (refusing to overwrite)")

            stage_name = f".deliver-tmp-{uuid.uuid4().hex}"
            os.mkdir(stage_name, 0o700, dir_fd=out_fd)
            published = False
            try:
                stage_fd = os.open(stage_name, _DIR_FLAGS, dir_fd=out_fd)
                try:
                    _copy_fd_exclusive(audio_fd, stage_fd, wav_name)
                    staged_fd = os.open(wav_name, _FILE_READ_FLAGS, dir_fd=stage_fd)
                    try:
                        if not stat.S_ISREG(os.fstat(staged_fd).st_mode):
                            raise ValueError("Staged WAV must be a regular file")
                        if _sha256_fd(staged_fd) != source_sha256:
                            raise ValueError("Staged WAV checksum differs from opened source audio")
                        info = validate_audio_fd(staged_fd)
                    finally:
                        os.close(staged_fd)
                    _write_bytes_exclusive(stage_fd, "Description.md", (desc + "\n").encode("utf-8"))
                    _write_bytes_exclusive(stage_fd, "Tags.md", (", ".join(tags) + "\n").encode("utf-8"))
                    for name, src_fd in copy_fds:
                        _copy_fd_exclusive(src_fd, stage_fd, name)
                    os.fsync(stage_fd)
                finally:
                    os.close(stage_fd)

                _publish_exclusive_dir(out_fd, stage_name, safe_title)
                published = True
                os.fsync(out_fd)
            finally:
                if not published:
                    try:
                        _cleanup_stage(out_fd, stage_name)
                    except OSError:
                        pass
        finally:
            os.close(out_fd)
    finally:
        os.close(audio_fd)
        for _, src_fd in copy_fds:
            os.close(src_fd)

    print(f"Delivered -> {out_root_abs / safe_title}")
    print(f"  {wav_name}")
    print(f"  Description.md ({len(desc.split())} words)")
    print(f"  Tags.md ({len(tags)} tags)")
    stream = info["streams"][0]
    print(
        f"  audio: {stream['codec_name']} "
        f"{stream['sample_rate']}Hz "
        f"{stream['channels']}ch "
        f"{float(info['format']['duration']):.3f}s"
    )
    return out_root_abs / safe_title


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--description", required=True)
    ap.add_argument("--tags", required=True)
    ap.add_argument("--copy", action="append", default=[])
    ap.add_argument("--out-root", default=str(OUT_ROOT))
    a = ap.parse_args(argv)
    try:
        deliver(
            title=a.title,
            audio=Path(a.audio),
            description_path=Path(a.description),
            tags_path=Path(a.tags),
            copy_paths=[Path(c) for c in a.copy],
            out_root=Path(a.out_root),
        )
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
