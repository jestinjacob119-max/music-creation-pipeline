"""Regression tests for remediation findings (non-isolated-fixture suite)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import wave

import pytest

from music_pipeline import cleanup, coordinator as c, delivery, run_policy
from music_pipeline.contracts import create_run, validate_brief
from music_pipeline.engines.instrumental import compile_score
from music_pipeline.engines.local_llm import ModelDecisionError, request_choice
from music_pipeline.owned_records import data_digest
from music_pipeline.specialist_controls import apply_controls
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture
from test_specialist_integration import controls, synthetic_engine


def _write_wav(path: Path) -> None:
    with wave.open(str(path), 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b'\x00\x00' * 8000)

PROJECT = Path(__file__).resolve().parents[1]


def _make_operator_config(tmp_path: Path) -> tuple[Path, Path]:
    out = tmp_path / 'out'
    out.mkdir(mode=0o700, exist_ok=True)
    renderer = tmp_path / 'renderer.json'
    ffmpeg_bin = shutil.which('ffmpeg')
    if ffmpeg_bin is None:
        pytest.skip('ffmpeg is required for synthetic render verification')
    renderer.write_text(json.dumps({'ffmpeg': {'path': ffmpeg_bin}}))
    renderer.chmod(0o600)
    cfg = tmp_path / 'operator.json'
    cfg.write_text(json.dumps({
        'schema_version': 1,
        'output_root': str(out),
        'runtime_python': sys.executable,
        'studio_script': str(tmp_path / 'absent-studio.py'),
        'renderer_config': str(renderer),
    }))
    cfg.chmod(0o600)
    return cfg, out


def _cli_env(config_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env['MUSIC_PIPELINE_CONFIG'] = str(config_path)
    return env


def test_run_policy_validation_and_tamper_detection(tmp_path, monkeypatch):
    monkeypatch.setattr(c, 'OUTPUT_ROOT', tmp_path)
    run_root = tmp_path / 'runs'
    run_root.mkdir(mode=0o700)
    path = create_run(run_root, validate_brief(BRIEF))
    run = load_run(path)
    run_policy.initialize(run, preferences=True)
    save_run(run)
    loaded = load_run(path)
    run_policy.validate(loaded)

    policy_file = path / 'lifecycle-policy.json'
    original_bytes = policy_file.read_bytes()
    policy_data = json.loads(original_bytes)

    # Owner mismatch in lifecycle-policy.json
    tampered = dict(policy_data, owner=str(tmp_path / 'other'))
    policy_file.write_bytes(json.dumps(tampered).encode('utf-8'))
    with pytest.raises(ValueError, match='lifecycle policy'):
        run_policy.validate(load_run(path))

    # Missing file when marked
    policy_file.unlink()
    with pytest.raises(ValueError, match='Missing run lifecycle policy'):
        run_policy.validate(load_run(path))

    # brief_sha256 mismatch via brief tamper in run dict
    policy_file.write_bytes(original_bytes)
    bad_brief_run = copy.deepcopy(loaded)
    bad_brief_run['brief']['genre_or_tradition'] = 'jazz'
    with pytest.raises(ValueError, match='lifecycle policy'):
        run_policy.validate(bad_brief_run)

    # Invalid cleanup_lifecycle_version / cleanup_inventory
    bad_ver = copy.deepcopy(loaded)
    bad_ver['evidence']['cleanup_lifecycle_version'] = True
    with pytest.raises(ValueError, match='lifecycle policy'):
        run_policy.validate(bad_ver)

    bad_inv = copy.deepcopy(loaded)
    bad_inv['evidence']['cleanup_inventory'] = {}
    with pytest.raises(ValueError, match='lifecycle policy'):
        run_policy.validate(bad_inv)

    # Invalid preference_snapshot_version on a fresh sung run whose policy has preference_snapshot_version=1
    sung_brief = {
        **BRIEF,
        'instrumental_vs_sung': 'sung',
        'vocal_type': 'female',
        'lyrics_language': 'English',
    }
    sung_path = create_run(run_root, validate_brief(sung_brief))
    sung_run = load_run(sung_path)
    run_policy.initialize(sung_run, preferences=True)
    save_run(sung_run)
    with pytest.raises(ValueError, match='Invalid preference snapshot'):
        run_policy.validate(load_run(sung_path))


@pytest.mark.parametrize('bad_genre', ['folk\nrock', 'jazz\rblues', 'pop\x00test', 'ctrl\x7f'])
def test_validate_brief_rejects_control_characters_in_genre(bad_genre):
    brief = {**BRIEF, 'genre_or_tradition': bad_genre}
    with pytest.raises(ValueError, match='control characters'):
        validate_brief(brief)


@pytest.mark.parametrize('genre', [
    'contemporary classical chamber tradition with modal polyphony',
    'research',
    'instrumental',
    'sung',
    'local generation',
    'audition pending',
    'approval recorded',
    'royalty-free',
])
@pytest.mark.parametrize('mode', ['instrumental', 'sung'])
def test_multiword_and_reserved_tag_genre_metadata_and_export(tmp_path, genre, mode):
    brief = {
        **BRIEF,
        'genre_or_tradition': genre,
        'instrumental_vs_sung': mode,
        'vocal_type': 'female' if mode == 'sung' else 'not_applicable',
        'lyrics_language': 'English' if mode == 'sung' else None,
    }
    receipt = {'audio': {'duration': 26.0, 'sample_rate': 48000}}
    description, tags = c.metadata_for(brief, receipt)
    assert 170 <= len(description.split()) <= 182
    assert len(tags) == len({t.casefold() for t in tags})

    approved_desc = description.replace(
        'This package is a review copy, not a claim of finished artistic quality.',
        'This package preserves the reviewed take and its attributable approval without claiming universal artistic quality.',
    ).replace(
        'No human approval has been recorded for coherence, memorability, emotional impact, genre authenticity or the ending.',
        'Listening approval for this exact take and brief is recorded in the receipt. This scoped judgment is not a universal quality guarantee.',
    )
    assert 170 <= len(approved_desc.split()) <= 190
    approved_tags = ['approval recorded' if tag == 'audition pending' else tag for tag in tags]
    assert len(approved_tags) == len({t.casefold() for t in approved_tags})

    wav = tmp_path / 'source.wav'
    _write_wav(wav)
    provenance = {'tag_vocabulary': approved_tags, 'audition_status': 'EXPLICIT_HUMAN_APPROVAL_RECORDED'}
    dest = tmp_path / f'pkg-{mode}'
    delivery.export_piece(
        wav, dest, approved_desc, approved_tags, provenance,
        output_root=tmp_path, audition_status='EXPLICIT_HUMAN_APPROVAL_RECORDED',
    )
    assert (dest / 'Description.md').is_file()
    assert (dest / 'Tags.md').is_file()


def test_capability_check_v2_non_96_bpm_interval_and_plan_stop_with_choices(tmp_path, monkeypatch):
    monkeypatch.setattr(c, 'OUTPUT_ROOT', tmp_path)
    # [10, 11.5] has no whole-bar (>=4 bars) multiple at 96 BPM (4 bars = 12.0s > 11.5s),
    # but succeeds at 120 BPM (4 bars = 10.0s).
    interval_brief = {
        **BRIEF,
        'duration': 10.75,
        'duration_range': [10.0, 11.5],
    }
    run = c.new_run(interval_brief, tmp_path / 'runs', stop_after='plan')
    assert run['state'] == 'PLAN'

    with pytest.raises(ValueError, match='Choices cannot be supplied'):
        c.new_run(BRIEF, tmp_path / 'runs-2', choices=CHOICE, stop_after='plan')


def test_oversized_http_utf8_truncation_in_local_llm(tmp_path):
    # Multi-byte UTF-8 character straddling the 1,048,576-byte read cap (1_048_577 bytes read)
    prefix = b'{"model":"m","choices":[{"message":{"content":"' + (b'a' * (1_048_577 - 48))
    assert len(prefix) == 1_048_576
    body = prefix + 'é'.encode('utf-8') + b'"}}]}'
    with local_http_fixture([body]) as (endpoint, _sent):
        with pytest.raises(ModelDecisionError) as caught:
            request_choice(BRIEF, tmp_path / 'job', assisted=False, endpoint=endpoint, max_repairs=0)
    attempt = caught.value.report['attempts'][0]
    assert 'response_raw_base64' not in attempt
    assert 'response_raw_utf8' in attempt
    assert 'HTTP 200' in attempt['error']


def test_specialist_controls_full_texture_respects_final_release_bar():
    long_brief = {
        **BRIEF,
        'genre_or_tradition': 'orchestral',
        'duration': 150.0,
        'duration_range': [120.0, 180.0],
    }
    score = compile_score(long_brief, CHOICE, orchestration=True)
    bars = score['clock']['bars']
    performance_end = bars * 4 - 4
    ctrl = controls(arrangement={'section_texture': ['balanced', 'balanced', 'balanced', 'full']})
    shaped = apply_controls(score, ctrl)
    for track in shaped['tracks']:
        for note in track['notes']:
            if note['phrase'] == 'ending':
                assert note['on'] + note['duration'] <= performance_end


def test_cli_help_and_invalid_json_and_lifecycle_subcommands(tmp_path, monkeypatch):
    cfg, out = _make_operator_config(tmp_path)
    bad_cfg = tmp_path / 'missing-operator.json'

    # --help succeeds even with an invalid MUSIC_PIPELINE_CONFIG
    help_res = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', '--help'],
        cwd=PROJECT, env=_cli_env(bad_cfg), capture_output=True, text=True,
    )
    assert help_res.returncode == 0, help_res.stderr
    assert 'Offline music research pipeline' in help_res.stdout

    # Command execution with invalid MUSIC_PIPELINE_CONFIG returns JSON error exit 2
    bad_status = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', 'status', '--run', str(out / 'missing')],
        cwd=PROJECT, env=_cli_env(bad_cfg), capture_output=True, text=True,
    )
    assert bad_status.returncode == 2
    assert json.loads(bad_status.stderr)['status'] == 'FAILED'

    # Invalid JSON inputs (duplicate key / NaN) rejected with exit 2
    dup_brief = tmp_path / 'dup.json'
    dup_brief.write_text('{"a":1,"a":2}')
    nan_brief = tmp_path / 'nan.json'
    nan_brief.write_text('{"duration":NaN}')
    for bad_path in (dup_brief, nan_brief):
        res = subprocess.run(
            [sys.executable, '-m', 'music_pipeline', 'new', '--brief', str(bad_path),
             '--root', str(out / 'runs'), '--stop-after', 'plan'],
            cwd=PROJECT, env=_cli_env(cfg), capture_output=True, text=True,
        )
        assert res.returncode == 2
        assert json.loads(res.stderr)['status'] == 'FAILED'

    # Build a synthetic AUDITION_PENDING run inside `out` for CLI adjudicate, approve, cleanup
    monkeypatch.setenv('MUSIC_PIPELINE_CONFIG', str(cfg))
    monkeypatch.setattr('music_pipeline.runtime._selected', None)
    synthetic_engine(monkeypatch)
    run = c.new_run(BRIEF, out / 'runs', choices=CHOICE)
    run_path = Path(run['_path'])
    cleanup.create_disposable(run_path, 'tmp/owned.tmp', b'disposable cli fixture', producer='cli-test')

    # adjudicate
    review_pack = out / 'review-pack'
    lp_res = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', 'listening-pack',
         '--run', str(run_path), '--output', str(review_pack)],
        cwd=PROJECT, env=_cli_env(cfg), capture_output=True, text=True,
    )
    assert lp_res.returncode == 0, lp_res.stderr
    review_event = json.loads((review_pack / 'review-template.json').read_text())
    review_event.update(source='human', reviewer='CLI subprocess fixture, not a listener')
    review_file = tmp_path / 'review-event.json'
    review_file.write_text(json.dumps(review_event))
    adj_res = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', 'adjudicate',
         '--run', str(run_path), '--event', str(review_file)],
        cwd=PROJECT, env=_cli_env(cfg), capture_output=True, text=True,
    )
    assert adj_res.returncode == 0, adj_res.stderr
    assert json.loads(adj_res.stdout)['status'] == 'REVIEW_INCOMPLETE'

    # approve (auto-runs finish_delivery -> CLEANED)
    reloaded = load_run(run_path)
    approval = {
        'audition_approved': True,
        'approval_source': 'human',
        'approved_by': 'CLI subprocess fixture, not a listener',
        'brief_adherence_pass': True,
        'rights_status': 'RESEARCH_ALLOWED',
        'run': str(run_path),
        'take_index': reloaded['evidence'].get('take_index', 1),
        'audio_sha256': reloaded['evidence']['preview_files']['music.wav'],
    }
    approval_file = tmp_path / 'approval.json'
    approval_file.write_text(json.dumps(approval))
    app_res = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', 'approve',
         '--run', str(run_path), '--evidence', str(approval_file)],
        cwd=PROJECT, env=_cli_env(cfg), capture_output=True, text=True,
    )
    assert app_res.returncode == 0, app_res.stderr
    app_data = json.loads(app_res.stdout)
    assert app_data['state'] == 'CLEANED'
    assert not (run_path / 'tmp/owned.tmp').exists()

    # Re-verify CLI cleanup dry-run and --apply on a DELIVERED run with a pending disposable
    manual_run = c.new_run(BRIEF, out / 'runs', choices=CHOICE)
    manual_path = Path(manual_run['_path'])
    cleanup.create_disposable(manual_path, 'tmp/manual.tmp', b'manual cleanup fixture', producer='cli-test')
    manual_reloaded = load_run(manual_path)
    manual_approval = {
        'audition_approved': True,
        'approval_source': 'human',
        'approved_by': 'CLI subprocess fixture, not a listener',
        'brief_adherence_pass': True,
        'rights_status': 'RESEARCH_ALLOWED',
        'run': str(manual_path),
        'take_index': manual_reloaded['evidence'].get('take_index', 1),
        'audio_sha256': manual_reloaded['evidence']['preview_files']['music.wav'],
    }
    def _pause_auto_apply(*_args, **_kwargs):
        raise ValueError('pause before auto-apply')

    monkeypatch.setattr(cleanup, 'apply_cleanup', _pause_auto_apply)
    delivered_manual = c.approve_run(manual_path, manual_approval)
    assert delivered_manual['state'] == 'DELIVERED'
    assert (manual_path / 'cleanup-manifest.json').is_file()
    assert (manual_path / 'tmp/manual.tmp').is_file()

    assert data_digest({'a': 1}) == hashlib.sha256(b'{"a":1}').hexdigest()
    dry_res = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', 'cleanup', '--run', str(manual_path)],
        cwd=PROJECT, env=_cli_env(cfg), capture_output=True, text=True,
    )
    assert dry_res.returncode == 0, dry_res.stderr
    dry_data = json.loads(dry_res.stdout)
    assert dry_data['status'] == 'DRY_RUN'
    assert [row['path'] for row in dry_data['eligible']] == ['tmp/manual.tmp']
    assert (manual_path / 'tmp/manual.tmp').is_file()

    apply_res = subprocess.run(
        [sys.executable, '-m', 'music_pipeline', 'cleanup', '--run', str(manual_path), '--apply'],
        cwd=PROJECT, env=_cli_env(cfg), capture_output=True, text=True,
    )
    assert apply_res.returncode == 0, apply_res.stderr
    apply_data = json.loads(apply_res.stdout)
    assert apply_data['status'] == 'REMOVED_MANIFEST_OWNED_DISPOSABLES'
    assert apply_data['removed'] == ['tmp/manual.tmp']
    assert not (manual_path / 'tmp/manual.tmp').exists()
