"""Unit tests for the standalone deliver_song.py packaging script."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import types
import wave

import pytest


def _find_deliver_song() -> Path:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "deliver_song.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not locate deliver_song.py in any ancestor directory")


def _load_deliver_song() -> types.ModuleType:
    path = _find_deliver_song()
    spec = importlib.util.spec_from_file_location("deliver_song_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_pcm_wav(path: Path, *, frames: int = 8000, rate: int = 48000, channels: int = 2) -> Path:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(b"\x01\x00" * channels * frames)
    return path


def _tags_text(count: int = 20) -> str:
    return ", ".join(f"tag-{i}" for i in range(count)) + "\n"


def _setup_valid_inputs(base: Path) -> tuple[Path, Path, Path, Path]:
    src_dir = base / "inputs"
    src_dir.mkdir(parents=True, exist_ok=True)
    audio = _write_pcm_wav(src_dir / "master.wav")
    desc = src_dir / "description.txt"
    desc.write_text("Quiet morning light through the window.\n", encoding="utf-8")
    tags = src_dir / "tags.txt"
    tags.write_text(_tags_text(20), encoding="utf-8")
    out_root = base / "Output files"
    out_root.mkdir(parents=True, exist_ok=True)
    return audio, desc, tags, out_root


def test_valid_delivery_allows_free_form_short_description_and_copies_provenance(tmp_path: Path) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)
    brief = tmp_path / "inputs" / "brief.json"
    brief.write_text('{"title": "Hold the Morning"}\n', encoding="utf-8")
    lyrics = tmp_path / "inputs" / "lyrics.txt"
    lyrics.write_text("[Verse 1]\nHold the morning.\n", encoding="utf-8")

    rc = mod.main([
        "--title", "Hold the Morning",
        "--audio", str(audio),
        "--description", str(desc),
        "--tags", str(tags),
        "--copy", str(brief),
        "--copy", str(lyrics),
        "--out-root", str(out_root),
    ])
    assert rc == 0
    dest = out_root / "Hold the Morning"
    assert dest.is_dir()
    assert (dest / "Hold the Morning.wav").read_bytes() == audio.read_bytes()
    assert (dest / "Description.md").read_text(encoding="utf-8") == "Quiet morning light through the window.\n"
    assert len((dest / "Description.md").read_text(encoding="utf-8").split()) == 6
    assert (dest / "Tags.md").read_text(encoding="utf-8") == _tags_text(20)
    assert (dest / "brief.json").read_text(encoding="utf-8") == '{"title": "Hold the Morning"}\n'
    assert (dest / "lyrics.txt").read_text(encoding="utf-8") == "[Verse 1]\nHold the morning.\n"
    assert list(out_root.glob(".deliver-tmp-*")) == []


@pytest.mark.parametrize(
    "bad_title",
    ["", "   ", ".", "..", ".hidden", "sub/dir", "sub\\dir", "a:b", "bad\x00title", "bad\ntitle"],
)
def test_rejects_traversal_and_unsafe_titles(tmp_path: Path, bad_title: str) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)

    with pytest.raises(SystemExit):
        mod.main([
            "--title", bad_title,
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []


def test_rejects_symlinks_on_audio_copy_and_out_root(tmp_path: Path) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)

    audio_link = tmp_path / "inputs" / "audio-link.wav"
    audio_link.symlink_to(audio)
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Symlink Audio",
            "--audio", str(audio_link),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])

    real_copy = tmp_path / "inputs" / "real.json"
    real_copy.write_text("{}\n", encoding="utf-8")
    copy_link = tmp_path / "inputs" / "copy-link.json"
    copy_link.symlink_to(real_copy)
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Symlink Copy",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--copy", str(copy_link),
            "--out-root", str(out_root),
        ])

    out_link = tmp_path / "out-link"
    out_link.symlink_to(out_root, target_is_directory=True)
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Symlink Out",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_link),
        ])
    assert list(out_root.iterdir()) == []


def test_refuses_overwrite_of_existing_destination(tmp_path: Path) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)
    existing = out_root / "Existing Song"
    existing.mkdir()
    sentinel = existing / "keep.txt"
    sentinel.write_text("original\n", encoding="utf-8")

    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Existing Song",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert sentinel.read_text(encoding="utf-8") == "original\n"
    assert list(out_root.glob(".deliver-tmp-*")) == []


def test_rejects_missing_or_colliding_copy_paths(tmp_path: Path) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)

    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Missing Copy",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--copy", str(tmp_path / "inputs" / "does-not-exist.json"),
            "--out-root", str(out_root),
        ])

    for colliding_name in ("Description.md", "tags.md", "Colliding Song.wav"):
        colliding = tmp_path / "inputs" / colliding_name
        colliding.write_text("collision\n", encoding="utf-8")
        with pytest.raises(SystemExit):
            mod.main([
                "--title", "Colliding Song",
                "--audio", str(audio),
                "--description", str(desc),
                "--tags", str(tags),
                "--copy", str(colliding),
                "--out-root", str(out_root),
            ])
        colliding.unlink()

    dir_a = tmp_path / "inputs" / "a"
    dir_b = tmp_path / "inputs" / "b"
    dir_a.mkdir()
    dir_b.mkdir()
    (dir_a / "notes.txt").write_text("a\n", encoding="utf-8")
    (dir_b / "Notes.txt").write_text("b\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Dup Copy",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--copy", str(dir_a / "notes.txt"),
            "--copy", str(dir_b / "Notes.txt"),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []


def test_rejects_zero_stream_non_pcm_and_corrupt_audio_before_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)

    bad_wav = tmp_path / "inputs" / "corrupt.wav"
    bad_wav.write_bytes(b"RIFF\x24\x00\x00\x00WAVEnot-a-valid-wav")
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Corrupt Audio",
            "--audio", str(bad_wav),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []

    # Simulate ffprobe returning zero streams
    def fake_probe_empty(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"streams": [], "format": {"duration": "1.0"}}), stderr="")

    monkeypatch.setattr(mod.subprocess, "run", fake_probe_empty)
    with pytest.raises(SystemExit, match="no audio stream"):
        mod.main([
            "--title", "Zero Stream",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []

    # Simulate ffprobe returning non-PCM codec (e.g. disguised MP3)
    def fake_probe_mp3(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        payload = {"streams": [{"codec_type": "audio", "codec_name": "mp3", "sample_rate": "44100", "channels": 2}],
                   "format": {"duration": "1.0"}}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(mod.subprocess, "run", fake_probe_mp3)
    with pytest.raises(SystemExit, match="PCM WAV"):
        mod.main([
            "--title", "Fake Wav",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []

    # Simulate ffprobe OK but ffmpeg decode failure
    def fake_decode_fail(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if Path(cmd[0]).name == "ffprobe":
            payload = {"streams": [{"codec_type": "audio", "codec_name": "pcm_s16le", "sample_rate": "48000", "channels": 2}],
                       "format": {"duration": "1.0"}}
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="corrupt frame")

    monkeypatch.setattr(mod.subprocess, "run", fake_decode_fail)
    with pytest.raises(SystemExit, match="ffmpeg decode failed"):
        mod.main([
            "--title", "Decode Fail",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []


def test_tag_validation_and_atomic_cleanup_on_copy_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)

    few_tags = tmp_path / "inputs" / "few-tags.txt"
    few_tags.write_text(_tags_text(19), encoding="utf-8")
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Few Tags",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(few_tags),
            "--out-root", str(out_root),
        ])

    ctrl_tags = tmp_path / "inputs" / "ctrl-tags.txt"
    ctrl_tags.write_text(_tags_text(19) + ", bad\x00tag\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Ctrl Tags",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(ctrl_tags),
            "--out-root", str(out_root),
        ])

    forbidden_tags = tmp_path / "inputs" / "forbidden-tags.txt"
    forbidden_tags.write_text(_tags_text(19) + ", royalty-free\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        mod.main([
            "--title", "Forbidden Tags",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(forbidden_tags),
            "--out-root", str(out_root),
        ])

    def fail_mid_stage(*args: object, **kwargs: object) -> None:
        raise OSError("simulated mid-copy failure")

    monkeypatch.setattr(mod, "_copy_fd_exclusive", fail_mid_stage)
    with pytest.raises(SystemExit, match="simulated mid-copy failure"):
        mod.main([
            "--title", "Mid Failure",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert list(out_root.iterdir()) == []


def test_deliver_validates_open_fd_and_rejects_staged_checksum_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load_deliver_song()
    audio, desc, tags, out_root = _setup_valid_inputs(tmp_path)

    seen_cmds: list[list[str]] = []
    real_run = mod.subprocess.run

    def spy_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen_cmds.append(list(cmd))
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(mod.subprocess, "run", spy_run)
    rc = mod.main([
        "--title", "FD Checked",
        "--audio", str(audio),
        "--description", str(desc),
        "--tags", str(tags),
        "--out-root", str(out_root),
    ])
    assert rc == 0
    assert len(seen_cmds) == 4
    assert all(any(arg.startswith("/dev/fd/") for arg in cmd) for cmd in seen_cmds)
    assert all(str(audio) not in cmd for cmd in seen_cmds)

    # Corrupting staged copy during _copy_fd_exclusive must fail checksum re-verification.
    def corrupt_stage_copy(src_fd: int, dir_fd: int, name: str) -> None:
        mod._write_bytes_exclusive(dir_fd, name, b"not-the-opened-audio")

    monkeypatch.setattr(mod, "_copy_fd_exclusive", corrupt_stage_copy)
    with pytest.raises(SystemExit, match="checksum differs"):
        mod.main([
            "--title", "Staged Mismatch",
            "--audio", str(audio),
            "--description", str(desc),
            "--tags", str(tags),
            "--out-root", str(out_root),
        ])
    assert not (out_root / "Staged Mismatch").exists()
    assert list(out_root.glob(".deliver-tmp-*")) == []
