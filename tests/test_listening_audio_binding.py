"""Source-report listening counterexamples, using owned synthetic silence only."""
import hashlib
import json
from pathlib import Path

import pytest

from music_pipeline import coordinator as c
from music_pipeline.listening import prepare_review
from music_pipeline.state import save_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import isolated as _isolated


isolated = _isolated

def test_listening_packet_uses_canonical_take_not_stale_pointer(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    c.revise_run(path, choices={**CHOICE, 'development': 'octave_return'}, reason='synthetic revision')
    run = c.resume(path)
    assert run['evidence']['take_index'] == 2
    run['evidence']['preview'] = str(path / 'preview')
    save_run(run)
    target = tmp_path / 'listening'
    prepare_review(path, target)
    packet = json.loads((target / 'packet.json').read_bytes())
    assert packet['audio_path'] == str(path / 'preview-r2' / 'music.wav')
    assert hashlib.sha256(Path(packet['audio_path']).read_bytes()).hexdigest() == packet['audio_sha256']
    assert packet['audio_path'] in (target / 'README.md').read_text()


def test_listening_rejects_preview_digest_different_from_verified_engine(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    audio = path / 'preview' / 'music.wav'
    raw = bytearray(audio.read_bytes())
    raw[-1] ^= 1
    audio.write_bytes(raw)
    run['evidence']['preview_files'] = c._preview_hashes(path / 'preview')
    save_run(run)
    with pytest.raises(ValueError, match='audio|Audio|engine'):
        prepare_review(path, tmp_path / 'listening')
    assert not (tmp_path / 'listening').exists()
