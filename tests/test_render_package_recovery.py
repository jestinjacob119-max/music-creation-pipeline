"""Interrupted render/package adoption with owned synthetic PCM only."""
import hashlib
import json
from pathlib import Path
import wave

import pytest

from music_pipeline import coordinator as c
from music_pipeline.state import load_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import isolated as _isolated, forbidden, snapshot
from test_task3_cleanup import approval_for


isolated = _isolated

@pytest.mark.parametrize('corruption', ['previous_job', '16bit', 'off_clock'])
def test_interrupted_render_rejects_foreign_owner_or_wrong_output_contract(tmp_path, monkeypatch, isolated, corruption):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    first = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(first['_path']); old = c._load_receipt(path, first)
    c.revise_run(path, choices={**CHOICE,'development':'octave_return'}, reason='synthetic render recovery')
    c.resume(path, stop_after='render')
    original = c.render_choices

    def interrupted(brief, choice, workdir, **kwargs):
        receipt = original(brief, choice, workdir, **kwargs)
        if corruption == 'previous_job':
            receipt['wav'] = old['wav']; receipt['audio'] = old['audio']
        else:
            wav = Path(receipt['wav']); width = 2 if corruption == '16bit' else 3
            seconds = receipt['audio']['duration'] + (0.25 if corruption == 'off_clock' else 0)
            with wave.open(str(wav), 'wb') as stream:
                stream.setnchannels(2); stream.setsampwidth(width); stream.setframerate(48000)
                stream.writeframes(b'\0' * int(seconds * 48000) * 2 * width)
            receipt['audio'].update(duration=seconds, codec='pcm_s16le' if width == 2 else 'pcm_s24le',
                                    sha256=hashlib.sha256(wav.read_bytes()).hexdigest())
            receipt.pop('planned_duration_seconds', None)
        (workdir / 'receipt.json').write_text(json.dumps(receipt))
        raise KeyboardInterrupt('synthetic receipt-only render interruption')

    monkeypatch.setattr(c, 'render_choices', interrupted)
    with pytest.raises(KeyboardInterrupt):c.resume(path)
    monkeypatch.setattr(c, 'render_choices', forbidden)
    with pytest.raises(ValueError, match='owner|job|clock|format|codec'):
        c.resume(path)
    assert load_run(path)['state'] == 'RENDER'
    assert not (path / 'preview-r2').exists()


@pytest.mark.parametrize('corruption', ['status', 'engine', 'none'])
def test_interrupted_preview_requires_all_expected_metadata(tmp_path, monkeypatch, isolated, corruption):
    synthetic_engine(monkeypatch)
    def export(*args, **kwargs):
        isolated[1](*args, **kwargs)
        target = Path(args[1])
        if corruption != 'none':
            receipt = json.loads((target / 'production.json').read_bytes())
            if corruption == 'status':receipt['audition_status'] = 'EXPLICIT_HUMAN_APPROVAL_RECORDED'
            else:receipt['provenance']['engine_receipt'] = '/wrong/engine/receipt.json'
            (target / 'production.json').write_text(json.dumps(receipt))
        raise KeyboardInterrupt('synthetic after preview publication')
    monkeypatch.setattr(c, 'export_piece', export)
    with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = next((tmp_path / 'runs').glob('request-*/run-*'))
    monkeypatch.setattr(c, 'render_choices', forbidden)
    monkeypatch.setattr(c, 'export_piece', forbidden)
    before = snapshot(path / 'preview')
    if corruption == 'none':assert c.resume(path)['state'] == 'AUDITION_PENDING'
    else:
        with pytest.raises(ValueError, match='metadata|package|provenance'):c.resume(path)
        assert load_run(path)['state'] == 'TECHNICAL_REVIEW'
        assert 'preview_files' not in load_run(path)['evidence']
    assert snapshot(path / 'preview') == before


def test_final_publication_interruption_recovers_one_identical_package(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    monkeypatch.setattr(c, 'approve_run', isolated[2])
    path = Path(c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)['_path'])
    event = approval_for(path)
    def export(*args, **kwargs):
        isolated[1](*args, **kwargs)
        raise KeyboardInterrupt('synthetic after final publication, before state commit')
    monkeypatch.setattr(c, 'export_piece', export)
    with pytest.raises(KeyboardInterrupt):c.approve_run(path, event)
    packages = list(path.glob('delivery-*')); assert len(packages) == 1
    before = snapshot(packages[0])
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    result = c.approve_run(path, event)
    assert result['state'] == 'CLEANED'
    assert list(path.glob('delivery-*')) == packages
    assert snapshot(packages[0]) == before
