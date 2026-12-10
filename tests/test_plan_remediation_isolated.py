"""Isolated-fixture regression tests for revise_run orchestration, bounded_plan clearing, and multi-word genre approval."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import wave

from music_pipeline import coordinator as c
from music_pipeline.engines import singing as singing_engine
from music_pipeline.engines.instrumental import compile_score
from music_pipeline.listening import prepare_review, record_review
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import (
    isolated as _isolated,
    allow_fixture_export,
    fixture_approval,
)

isolated = _isolated


def test_revise_run_passes_orchestration_flag(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    orch_brief = {**BRIEF, 'genre_or_tradition': 'orchestral'}
    run = c.new_run(orch_brief, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])
    assert run['evidence'].get('orchestration_version') == 1

    calls: list[dict[str, object]] = []
    original_compile = compile_score

    def spy_compile(*args, **kwargs):
        calls.append(dict(kwargs))
        return original_compile(*args, **kwargs)

    monkeypatch.setattr(c, 'compile_score', spy_compile)
    c.revise_run(path, reason='verify orchestration check', choices={**CHOICE, 'development': 'augment'})
    assert calls and calls[0].get('orchestration') is True


def test_revise_run_clears_legacy_bounded_plan_on_choice_revision(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    monkeypatch.setattr(c, 'export_piece', isolated[1])
    run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    path = Path(run['_path'])

    # Simulate a legacy/unmarked run (without specialist_jobs) that already has bounded_plan state.
    loaded = load_run(path)
    loaded['evidence'].pop('specialist_workflow_version', None)
    loaded['evidence'].pop('specialist_jobs', None)
    loaded['evidence'].pop('specialist_mode', None)
    loaded['evidence'].pop('specialist_order', None)
    loaded['evidence'].pop('workflow_settings', None)
    loaded['evidence']['plan_job'] = 'plan-' + 'a' * 32
    loaded['evidence']['bounded_plan'] = {'sections': []}
    loaded['evidence']['plan_receipt_sha256'] = 'b' * 64
    loaded['evidence']['plan_origin_choice_sha256'] = 'c' * 64
    save_run(loaded)

    revised_choice = {**CHOICE, 'development': 'augment'}
    revised = c.revise_run(path, reason='legacy plan rebind', choices=revised_choice)
    for key in ('plan_job', 'bounded_plan', 'plan_receipt_sha256', 'plan_origin_choice_sha256'):
        assert key not in revised['evidence']

    resumed = c.resume(path)
    assert resumed['state'] == 'AUDITION_PENDING'
    assert resumed['evidence']['choice'] == revised_choice
    assert resumed['evidence']['take_index'] == 2


def test_approve_run_multiword_sung_genre_stays_within_word_contract(tmp_path, monkeypatch, isolated):
    # Verify metadata_for + export_piece for 5-word and >8-word genres AND end-to-end sung approve_run.
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)

    five_word_genre = 'contemporary acoustic ballad vocal tradition'
    long_genre = 'very long multi word experimental ambient chamber folk fusion with extra words beyond limit'
    for idx, (genre, expected_phrase) in enumerate(((five_word_genre, five_word_genre), (long_genre, 'specified tradition'))):
        desc, tags = c.metadata_for(
            {'genre_or_tradition': genre, 'instrumental_vs_sung': 'sung'},
            {'audio': {'duration': 26.0, 'sample_rate': 48000}},
        )
        assert expected_phrase in desc
        assert 170 <= len(desc.split()) <= 190
        wav = tmp_path / f'synthetic-silence-{idx}.wav'
        with wave.open(str(wav), 'wb') as stream:
            stream.setnchannels(2)
            stream.setsampwidth(3)
            stream.setframerate(48000)
            stream.writeframes(b'\x00' * 48000 * 6)
        dest = tmp_path / f'export-{idx}'
        isolated[1](
            wav,
            dest,
            desc,
            tags,
            {'tag_vocabulary': tags, 'audition_status': 'PENDING'},
            output_root=tmp_path,
        )
        assert 170 <= len((dest / 'Description.md').read_text(encoding='utf-8').split()) <= 190

    sung_brief = {
        **BRIEF,
        'genre_or_tradition': 'general',
        'instrumental_vs_sung': 'sung',
        'vocal_type': 'female',
        'lyrics_language': 'English',
    }
    lyrics = '[Verse 1]\nMorning light rests upon the quiet floor\n'

    def fake_render_singing(brief, run_lyrics, workdir, **kwargs):
        workdir = Path(workdir)
        workdir.mkdir(parents=True, exist_ok=True)
        wav = workdir / 'synthetic-silence.wav'
        with wave.open(str(wav), 'wb') as stream:
            stream.setnchannels(2)
            stream.setsampwidth(3)
            stream.setframerate(48000)
            stream.writeframes(b'\x00' * int(26.0 * 48000) * 6)
        receipt = {
            'status': 'TECHNICAL_PASS_AUDITION_PENDING',
            'fixture_not_native_audio': True,
            'wav': str(wav),
            'planned_duration_seconds': 26.0,
            'audio': {
                'duration': 26.0,
                'sample_rate': 48000,
                'channels': 2,
                'codec': 'pcm_s24le',
                'decoded': True,
                'sha256': hashlib.sha256(wav.read_bytes()).hexdigest(),
            },
            'asr': {'word_edit_distance': 0, 'recognized_text': 'Morning light rests upon the quiet floor'},
            'audition_approved': False,
        }
        (workdir / 'receipt.json').write_text(json.dumps(receipt))
        return receipt

    monkeypatch.setattr(singing_engine, 'render_singing', fake_render_singing)
    run = c.new_run(sung_brief, tmp_path / 'runs', lyrics=lyrics)
    path = Path(run['_path'])
    assert run['state'] == 'AUDITION_PENDING'

    prepare_review(path, tmp_path / 'listening-pack')
    packet = json.loads((tmp_path / 'listening-pack' / 'packet.json').read_text(encoding='utf-8'))
    review_event = {
        'source': 'human',
        'reviewer': 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER',
        'audio_sha256': packet['audio_sha256'],
        'lyrics_sha256': packet['lyrics_sha256'],
        'take_index': 1,
        'heard_full_audio': True,
        'phrasing_pass': True,
        'ending_pass': True,
        'vocal_type_match': True,
        'judgments': [
            {'line_id': row['line_id'], 'heard_text': row['expected'], 'verdict': 'match'}
            for row in packet['lines']
        ],
    }
    record_review(path, review_event)

    approval = fixture_approval(path, monkeypatch, isolated)
    delivered = c.approve_run(path, approval)
    final = Path(delivered['evidence']['final_package'])
    desc = (final / 'Description.md').read_text(encoding='utf-8')
    assert 'Listening approval for this exact take and brief is recorded' in desc
    assert 170 <= len(desc.split()) <= 190
