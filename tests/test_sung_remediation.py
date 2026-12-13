"""Regression tests for sung free-text genres, operator-authorized sung retakes, and musical params."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import wave
from typing import Any

import pytest

from music_pipeline import coordinator as c
from music_pipeline.contracts import validate_brief
from music_pipeline.engines import singing as singing_engine
from music_pipeline.state import load_run, save_run
from test_task2_evidence_boundaries import isolated as _isolated, snapshot


isolated = _isolated
PROJECT = Path(__file__).resolve().parents[1]

SUNG_V2_BRIEF = {
    'schema_version': 2,
    'genre_or_tradition': 'pop ballad',
    'subject': 'quiet dawn',
    'emotion': 'hopeful',
    'vocal_type': 'female',
    'duration': 25,
    'duration_range': [20, 30],
    'instrumental_vs_sung': 'sung',
    'lyrics_language': 'English',
    'use': 'research',
}

LYRICS_1 = '[Verse]\nHold the morning light\nWait beside the door\n'
LYRICS_2 = '[Verse]\nHold the morning light\nStep into the dawn\n'


def _install_fake_singing(monkeypatch: pytest.MonkeyPatch, calls: list[dict[str, Any]]) -> None:
    def fake_render_singing(brief: dict[str, Any], run_lyrics: str, workdir: str | Path, **kwargs: Any) -> dict[str, Any]:
        workdir = Path(workdir)
        workdir.mkdir(parents=True, exist_ok=True)
        wav = workdir / 'sing.wav'
        sample_val = 1 if not calls else 2
        with wave.open(str(wav), 'wb') as audio:
            audio.setnchannels(2)
            audio.setsampwidth(2)
            audio.setframerate(48000)
            audio.writeframes((sample_val.to_bytes(2, 'little', signed=True)) * 2 * 48000 * 25)
        wav_sha = hashlib.sha256(wav.read_bytes()).hexdigest()
        seed = kwargs.get('seed', 20261202)
        req = singing_engine.build_singing_request(brief, run_lyrics, seed=seed)
        (workdir / 'request.json').write_text(json.dumps(req, indent=2), encoding='utf-8')
        receipt = {
            'status': 'TECHNICAL_PASS_AUDITION_PENDING',
            'route': 'approximate_full_audio_singing',
            'wav': str(wav),
            'lyrics': run_lyrics,
            'request': str(workdir / 'request.json'),
            'audition_approved': False,
            'exact_note_alignment': False,
            'lyric_fidelity': 'ASR_MATCH_REQUIRES_LISTENING',
            'asr': {
                'reference_lyrics_given_to_recognizer': False,
                'word_edit_distance': 0,
                'transcript': 'hold the morning light',
            },
            'audio': {
                'duration': 25.0,
                'sample_rate': 48000,
                'channels': 2,
                'codec': 'pcm_s16le',
                'decoded': True,
                'sha256': wav_sha,
                'bytes': wav.stat().st_size,
            },
            'request_params': {
                'bpm': req['bpm'],
                'keyscale': req['keyscale'],
                'timesignature': req['timesignature'],
                'inference_steps': req['inference_steps'],
                'guidance_scale': req['guidance_scale'],
                'shift': req['shift'],
                'seed': req['seed'],
            },
        }
        if 'retake_authorization' in kwargs:
            receipt['vocal_retake_authorization'] = kwargs['retake_authorization']
        (workdir / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
        calls.append({'lyrics': run_lyrics, 'workdir': str(workdir), 'kwargs': dict(kwargs), 'wav_sha': wav_sha})
        return receipt

    monkeypatch.setattr(singing_engine, 'render_singing', fake_render_singing)


def test_sung_and_mixed_freetext_genres_work_while_instrumental_stays_strict(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated: Any) -> None:
    calls: list[dict[str, Any]] = []
    _install_fake_singing(monkeypatch, calls)
    monkeypatch.setattr(c, 'export_piece', isolated[1])

    sung_run = c.new_run(SUNG_V2_BRIEF, tmp_path / 'runs', lyrics=LYRICS_1)
    assert sung_run['state'] == 'AUDITION_PENDING'
    assert sung_run['brief']['genre_or_tradition'] == 'pop ballad'
    research_packet = json.loads(sung_run['evidence']['research_context']['content'])
    assert research_packet['style'] == 'general'
    assert len(calls) == 1

    known_sung = {**SUNG_V2_BRIEF, 'genre_or_tradition': 'folk'}
    known_run = c.new_run(known_sung, tmp_path / 'runs', stop_after='plan', lyrics=LYRICS_1)
    assert json.loads(known_run['evidence']['research_context']['content'])['style'] == 'folk'

    mixed_brief = {**SUNG_V2_BRIEF, 'instrumental_vs_sung': 'mixed', 'genre_or_tradition': 'indie dream pop'}
    mixed_run = c.new_run(mixed_brief, tmp_path / 'runs', stop_after='plan', lyrics=LYRICS_1)
    assert mixed_run['state'] == 'PLAN'
    assert json.loads(mixed_run['evidence']['research_context']['content'])['style'] == 'general'

    bad_inst = {
        **SUNG_V2_BRIEF,
        'genre_or_tradition': 'pop ballad',
        'instrumental_vs_sung': 'instrumental',
        'vocal_type': 'not_applicable',
        'lyrics_language': None,
    }
    with pytest.raises(ValueError, match='Tradition is not qualified'):
        c.new_run(bad_inst, tmp_path / 'runs-inst', stop_after='plan')

    # Direct RESEARCH gate on instrumental still rejects unknown style in build_context.
    from music_pipeline.contracts import RunState, create_run, transition
    inst_root = tmp_path / 'runs-inst-research'
    inst_root.mkdir()
    inst_path = create_run(inst_root, validate_brief(bad_inst))
    inst_run = load_run(inst_path)
    inst_run = transition(inst_run, RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK, {})
    transition(inst_run, RunState.CAPABILITY_CHECK, RunState.RESEARCH, {})
    with pytest.raises(ValueError, match='Unsupported tradition or stage'):
        c.resume(inst_path, stop_after='plan')


def test_sung_retake_requires_explicit_bounded_operator_authorization_and_records_receipts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated: Any) -> None:
    calls: list[dict[str, Any]] = []
    _install_fake_singing(monkeypatch, calls)
    monkeypatch.setattr(c, 'export_piece', isolated[1])

    run = c.new_run(SUNG_V2_BRIEF, tmp_path / 'runs', lyrics=LYRICS_1)
    path = Path(run['_path'])
    take1_sha = run['evidence']['preview_files']['music.wav']
    before = snapshot(path)

    # Default fail-closed: revising a rendered sung run without operator authorization is refused.
    with pytest.raises(ValueError, match='Vocal budget cannot be renewed by revision'):
        c.revise_run(path, reason='silent retry', lyrics=LYRICS_2)
    assert snapshot(path) == before

    base_auth = {
        'authorized': True,
        'approved_by': 'operator-jestin',
        'run': str(path),
        'take_index': 1,
        'audio_sha256': take1_sha,
        'granted_attempts': 1,
    }
    # Fail-closed malformed/overbudget/stale authorizations.
    for bad_auth in (
        {**base_auth, 'authorized': False},
        {**base_auth, 'granted_attempts': 2},
        {**base_auth, 'granted_attempts': 0},
        {**base_auth, 'granted_attempts': True},
        {**base_auth, 'approved_by': '   '},
        {**base_auth, 'take_index': 2},
        {**base_auth, 'audio_sha256': '0' * 64},
        {**base_auth, 'run': str(tmp_path / 'other')},
        {k: v for k, v in base_auth.items() if k != 'granted_attempts'},
    ):
        with pytest.raises(ValueError):
            c.revise_run(path, reason='bad auth', lyrics=LYRICS_2, vocal_authorization=bad_auth)
    assert snapshot(path) == before

    # Approved bounded retake within the same run.
    revised = c.revise_run(
        path,
        reason='Take 1 had phrasing drift; authorize one retake',
        lyrics=LYRICS_2,
        vocal_authorization=base_auth,
        seed=20261299,
    )
    assert revised['state'] == 'ARRANGE'
    assert revised['evidence']['take_index'] == 2
    assert revised['evidence']['vocal_retake_authorization']['consumed'] is False
    assert revised['evidence']['vocal_retake_authorization']['granted_attempts'] == 1
    assert len(revised['evidence']['prior_takes']) == 1

    take2 = c.resume(path)
    assert take2['state'] == 'AUDITION_PENDING'
    assert take2['evidence']['take_index'] == 2
    assert take2['evidence']['vocal_retake_authorization']['consumed'] is True
    assert len(calls) == 2
    assert calls[1]['kwargs']['seed'] == 20261299
    assert (path / 'preview-r2' / 'music.wav').is_file()

    receipt_data = json.loads(Path(take2['evidence']['engine_receipt']).read_text(encoding='utf-8'))
    assert receipt_data['vocal_retake_authorization']['approved_by'] == 'operator-jestin'
    assert receipt_data['vocal_retake_authorization']['take_index'] == 2
    assert receipt_data['vocal_retake_authorization']['granted_attempts'] == 1

    prod_data = json.loads((path / 'preview-r2' / 'production.json').read_text(encoding='utf-8'))
    assert prod_data['provenance']['vocal_retake_authorization']['approved_by'] == 'operator-jestin'

    # Stale take-1 authorization cannot authorize take 3, and default revise still refuses.
    with pytest.raises(ValueError, match='Vocal budget cannot be renewed by revision'):
        c.revise_run(path, reason='another retry', lyrics=LYRICS_1)
    with pytest.raises(ValueError, match='stale'):
        c.revise_run(path, reason='replay take 1 auth', lyrics=LYRICS_1, vocal_authorization=base_auth)


def test_sung_retake_mid_render_failure_and_tampered_active_job_stay_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated: Any) -> None:
    calls: list[dict[str, Any]] = []
    _install_fake_singing(monkeypatch, calls)
    monkeypatch.setattr(c, 'export_piece', isolated[1])

    run = c.new_run(SUNG_V2_BRIEF, tmp_path / 'runs', lyrics=LYRICS_1)
    path = Path(run['_path'])
    auth = {
        'authorized': True,
        'approved_by': 'operator-jestin',
        'run': str(path),
        'take_index': 1,
        'audio_sha256': run['evidence']['preview_files']['music.wav'],
        'granted_attempts': 1,
    }
    c.revise_run(path, reason='retake 2', vocal_authorization=auth)

    def fail_render(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise RuntimeError('synthetic render interruption')

    monkeypatch.setattr(singing_engine, 'render_singing', fail_render)
    with pytest.raises(RuntimeError, match='synthetic render interruption'):
        c.resume(path)

    # Budget was consumed atomically before render_singing; resume must fail closed.
    loaded = load_run(path)
    assert loaded['evidence']['vocal_retake_authorization']['consumed'] is True
    with pytest.raises(ValueError, match='interrupted'):
        c.resume(path)

    # Even if active_job is manually cleared, consumed grant blocks any silent reroll.
    loaded = load_run(path)
    loaded['evidence'].pop('active_job', None)
    save_run(loaded)
    with pytest.raises(ValueError, match='budget exhausted'):
        c.resume(path)


def test_validate_brief_omits_optional_acestep_params_by_default_and_preserves_when_supplied() -> None:
    baseline = validate_brief(SUNG_V2_BRIEF)
    for key in ('keyscale', 'timesignature', 'inference_steps', 'guidance_scale'):
        assert key not in baseline

    enriched = validate_brief({
        **SUNG_V2_BRIEF,
        'keyscale': '  F#   minor ',
        'timesignature': '6/8',
        'inference_steps': 16,
        'guidance_scale': 3,
    })
    assert enriched['keyscale'] == 'F# minor'
    assert enriched['timesignature'] == '6/8'
    assert enriched['inference_steps'] == 16
    assert enriched['guidance_scale'] == 3.0
    assert type(enriched['guidance_scale']) is float


def test_cli_revise_accepts_vocal_authorization_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated: Any, capsys: pytest.CaptureFixture[str]) -> None:
    from music_pipeline import cli
    calls: list[dict[str, Any]] = []
    _install_fake_singing(monkeypatch, calls)
    monkeypatch.setattr(c, 'export_piece', isolated[1])

    run = c.new_run(SUNG_V2_BRIEF, tmp_path / 'runs', lyrics=LYRICS_1)
    path = Path(run['_path'])
    auth_file = tmp_path / 'auth.json'
    auth_file.write_text(json.dumps({
        'authorized': True,
        'approved_by': 'operator-jestin',
        'run': str(path),
        'take_index': 1,
        'audio_sha256': run['evidence']['preview_files']['music.wav'],
        'granted_attempts': 1,
    }), encoding='utf-8')
    auth_file.chmod(0o600)

    exit_code = cli.main([
        'revise',
        '--run', str(path),
        '--reason', 'CLI authorized sung retake',
        '--vocal-authorization', str(auth_file),
        '--seed', '20261288',
    ])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload['state'] == 'ARRANGE'
    assert payload['evidence']['take_index'] == 2
    assert payload['evidence']['vocal_retake_authorization']['seed'] == 20261288
