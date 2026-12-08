"""Fix-round regressions on wholly synthetic owned runs, never listener evidence."""
import copy
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

import pytest

from music_pipeline import coordinator as c, specialist_workflow as wf
_ORIGINAL_APPROVE_RUN = c.approve_run
from music_pipeline.engines import instrumental, singing
from music_pipeline.listening import prepare_review
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture, response
from test_plan_stage import PLAN
from test_specialist_integration import controls, notes, replies, synthetic_engine


_GLOBAL_PORTS: set[int] = set()

def forbidden(*args, **kwargs):
    raise AssertionError('FIX1_GUARD: undeclared engine/network/approval/export boundary')


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Before every test, refuse native seams and all undeclared publication/calls."""
    for name, value in {'MUSIC_REAL_AUDIO': '0', 'MUSIC_REAL_MODEL': '0', 'MUSIC_REAL_SINGING': '0',
                        'PYTHONDONTWRITEBYTECODE': '1'}.items():
        assert os.environ.get(name) == value
    monkeypatch.setattr(c, 'OUTPUT_ROOT', tmp_path)
    for module, name in ((c, 'render_choices'), (instrumental, 'render_choices'),
                         (singing, 'render_singing')):
        monkeypatch.setattr(module, name, forbidden)
    from music_pipeline import delivery as _delivery_mod
    original_export = _delivery_mod.export_piece
    original_approval = _ORIGINAL_APPROVE_RUN
    monkeypatch.setattr(c, 'export_piece', forbidden)
    monkeypatch.setattr(c, 'approve_run', forbidden)
    import http.client
    original_connect = http.client.HTTPConnection.connect
    ports: set[int] = _GLOBAL_PORTS
    _GLOBAL_PORTS.clear()

    def connect(connection):
        assert connection.host == '127.0.0.1' and connection.port in ports
        assert connection.port != 1234
        return original_connect(connection)

    monkeypatch.setattr(http.client.HTTPConnection, 'connect', connect)
    original_run = subprocess.run

    def decode_only(command, *args, **kwargs):
        assert type(command) is list and Path(command[0]).name in {'ffprobe', 'ffmpeg'}
        assert not kwargs.get('shell') and 'env' not in kwargs
        if Path(command[0]).name == 'ffmpeg':
            assert command[-3:] == ['-f', 'null', '-']
        return original_run(command, *args, **kwargs)

    monkeypatch.setattr(subprocess, 'run', decode_only)
    return ports, original_export, original_approval


@contextmanager
def fixture_http(isolated, values=None):
    with local_http_fixture(replies() if values is None else values) as (endpoint, sent):
        port = urlsplit(endpoint).port
        assert port is not None and port != 1234
        isolated[0].add(port)
        yield endpoint, sent


def allow_fixture_export(tmp_path, monkeypatch, isolated):
    calls = []

    def export(wav, destination, description, tags, provenance, **kwargs):
        wav, destination = Path(wav), Path(destination)
        assert wav.is_relative_to(tmp_path) and destination.is_relative_to(tmp_path)
        assert wav.name == 'synthetic-silence.wav'
        assert destination.name == 'preview' or destination.name.startswith('delivery-')
        assert kwargs['output_root'] == tmp_path
        calls.append(copy.deepcopy(provenance))
        return isolated[1](wav, destination, description, tags, provenance, **kwargs)

    monkeypatch.setattr(c, 'export_piece', export)
    return calls


def fixture_approval(path, monkeypatch, isolated):
    """Exercise the real contract only on a registered synthetic-silence run."""
    path = Path(path)
    run = load_run(path)
    assert c._load_receipt(path, run)['fixture_not_native_audio'] is True

    def approve(target, event):
        assert Path(target) == path
        assert event['approved_by'] == 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'
        return isolated[2](target, event)

    monkeypatch.setattr(c, 'approve_run', approve)
    return {'audition_approved': True, 'approval_source': 'human',
            'approved_by': 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER',
            'brief_adherence_pass': True, 'rights_status': 'RESEARCH_ALLOWED',
            'run': str(path),
            'take_index': run['evidence'].get('take_index', 1),
            'audio_sha256': run['evidence']['preview_files']['music.wav']}


def snapshot(path):
    return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in path.rglob('*') if p.is_file()}


@pytest.mark.parametrize('stage', wf.ORDER)
@pytest.mark.parametrize('corruption', ['schema', 'name', 'strict', 'source_enum'])
def test_receipt_only_effective_response_format_corruption_stays_spent(
        tmp_path, monkeypatch, isolated, stage, corruption):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    original = wf.invoke

    def interrupt(current, run, target, settings, inputs):
        report = original(current, run, target, settings, inputs)
        if current == stage:
            attempt = report['attempts'][-1]
            fmt = attempt['request']['response_format']['json_schema']
            if corruption == 'schema':
                fmt['schema'] = {'type': 'string'}
            elif corruption == 'name':
                fmt['name'] = 'wrong_stage'
            elif corruption == 'strict':
                fmt['strict'] = 1  # Python equality is not exact JSON bool identity.
            else:
                fmt['schema']['properties']['source_ids']['items'] = {'type': 'string', 'enum': ['invented']}
            (target.parent / f"attempt-{attempt['attempt']}.json").write_text(json.dumps(attempt))
            target.write_text(json.dumps(report))
            raise KeyboardInterrupt('synthetic receipt-only schema corruption')
        return report

    monkeypatch.setattr(wf, 'invoke', interrupt)
    with fixture_http(isolated) as (endpoint, sent):
        with pytest.raises(KeyboardInterrupt):
            c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = next((tmp_path / 'runs').glob('request-*/run-*'))
        job = copy.deepcopy(load_run(path)['evidence']['specialist_jobs'][stage])
        assert 'receipt_sha256' not in job
        count = len(sent)
        before = snapshot(path)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        monkeypatch.setattr(c, 'render_choices', forbidden)
        monkeypatch.setattr(c, 'export_piece', forbidden)
        for _ in range(2):
            with pytest.raises(ValueError, match='response format'):
                c.resume(path)
            assert len(sent) == count
            assert load_run(path)['evidence']['specialist_jobs'][stage] == job
            assert snapshot(path) == before


@pytest.mark.parametrize('stage', ['motif', 'plan', 'harmony', 'arrangement', 'performance', 'review'])
def test_nonfinal_repaired_attempt_schema_is_also_validated(tmp_path, monkeypatch, isolated, stage):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    original = wf.invoke
    index = wf.ORDER.index(stage)
    values = replies()
    values.insert(index, response('{}'))

    def interrupt(current, run, target, settings, inputs):
        report = original(current, run, target, settings, inputs)
        if current == stage:
            assert len(report['attempts']) == 2
            attempt = report['attempts'][0]
            attempt['request']['response_format']['json_schema']['strict'] = False
            (target.parent / 'attempt-1.json').write_text(json.dumps(attempt))
            target.write_text(json.dumps(report))
            raise KeyboardInterrupt('synthetic nonfinal request corruption')
        return report

    monkeypatch.setattr(wf, 'invoke', interrupt)
    with fixture_http(isolated, values) as (endpoint, sent):
        with pytest.raises(KeyboardInterrupt):
            c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = next((tmp_path / 'runs').glob('request-*/run-*'))
        before, count = snapshot(path), len(sent)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        with pytest.raises(ValueError, match='response format'):
            c.resume(path)
        assert len(sent) == count and snapshot(path) == before


@pytest.mark.parametrize('stage,genre,field', [('motif', 'folk', 'chords'),
    ('harmony', 'folk', 'chords'), ('arrangement', 'folk', 'lead_handoff'),
    ('arrangement', 'orchestral', 'lead_handoff')])
def test_effective_schema_retains_compiler_chord_and_genre_authority(
        tmp_path, monkeypatch, isolated, stage, genre, field):
    original = wf.invoke
    def interrupt(current, run, target, settings, inputs):
        report = original(current, run, target, settings, inputs)
        if current == stage:
            attempt = report['attempts'][0]
            prop = attempt['request']['response_format']['json_schema']['schema']['properties'][field]
            if field == 'chords':
                prop['items']['enum'] = ['C']
            else:
                prop['enum'] = ['none', 'flute_contrast']
            (target.parent / 'attempt-1.json').write_text(json.dumps(attempt))
            target.write_text(json.dumps(report))
            raise KeyboardInterrupt('synthetic effective schema restriction corruption')
        return report
    monkeypatch.setattr(wf, 'invoke', interrupt)
    with fixture_http(isolated) as (endpoint, sent):
        with pytest.raises(KeyboardInterrupt):
            c.new_run({**BRIEF, 'genre_or_tradition': genre}, tmp_path / 'runs', endpoint=endpoint, stop_after='render')
        path = next((tmp_path / 'runs').glob('request-*/run-*'))
        before, count = snapshot(path), len(sent)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        with pytest.raises(ValueError, match='response format'):
            c.resume(path, stop_after='render')
        assert len(sent) == count and snapshot(path) == before


@pytest.mark.parametrize('field,value', [('duration', 123.456), ('sample_rate', 12345),
    ('channels', 9), ('codec', 'not-pcm'), ('bytes', 1)])
def test_interrupted_render_complete_receipt_metadata_mismatch_stops_adoption(
        tmp_path, monkeypatch, isolated, field, value):
    synthetic_engine(monkeypatch)
    original = c.render_choices
    def interrupt(*args, **kwargs):
        receipt = original(*args, **kwargs)
        receipt['audio'][field] = value
        (Path(args[2]) / 'receipt.json').write_text(json.dumps(receipt))
        raise KeyboardInterrupt('synthetic complete engine receipt interruption')
    monkeypatch.setattr(c, 'render_choices', interrupt)
    with fixture_http(isolated) as (endpoint, sent):
        with pytest.raises(KeyboardInterrupt):
            c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = next((tmp_path / 'runs').glob('request-*/run-*'))
        reserved = load_run(path)
        assert reserved['state'] == 'RENDER' and len(sent) == 5
        owner = reserved['evidence']['active_job']
        before = snapshot(path / owner)
        monkeypatch.setattr(c, 'render_choices', forbidden)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        for _ in range(2):
            with pytest.raises(ValueError, match='metadata'):
                c.resume(path)
            saved = load_run(path)
            assert saved['state'] == 'RENDER' and saved['evidence']['active_job'] == owner
            assert 'review' not in saved['evidence']['specialist_jobs']
            assert 'engine_receipt_sha256' not in saved['evidence']
            assert len(sent) == 5 and snapshot(path / owner) == before


def test_fresh_engine_claims_are_not_consumed_as_verified_review_or_description_facts(
        tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    original = c.render_choices
    def inconsistent(*args, **kwargs):
        receipt = original(*args, **kwargs)
        receipt['audio'].update(duration=123.456, sample_rate=12345, channels=9)
        (Path(args[2]) / 'receipt.json').write_text(json.dumps(receipt))
        return receipt
    monkeypatch.setattr(c, 'render_choices', inconsistent)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    with fixture_http(isolated) as (endpoint, sent):
        run = c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = Path(run['_path'])
        assert len(sent) == 6 and run['state'] == 'AUDITION_PENDING'
        wire = json.loads(sent[-1]['messages'][1]['content'])['observations']
        receipt = c._load_receipt(path, run)
        verified = c.verify_render(receipt, BRIEF, path)
        assert (wire['sample_rate'], wire['channels'], wire['duration_seconds']) == (48000, 2, verified['duration'])
        assert verified['sha256'] == run['evidence']['preview_files']['music.wav']
        assert receipt['audio']['sample_rate'] == 12345  # Evidence is retained, not repaired.
        description = (Path(run['evidence']['preview']) / 'Description.md').read_text()
        assert '48000' in description and '12345' not in description and '123.456' not in description


@pytest.mark.parametrize('mutation', ['whitespace', 'control', 'note'])
def test_actual_score_byte_or_control_tampering_rejected_without_new_calls(
        tmp_path, monkeypatch, isolated, mutation):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    with fixture_http(isolated) as (endpoint, sent):
        run = c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = Path(run['_path'])
        score = Path(c._load_receipt(path, run)['score'])
        if mutation == 'whitespace':
            score.write_bytes(score.read_bytes() + b'\n')
        else:
            value = json.loads(score.read_bytes())
            if mutation == 'control':
                value['specialist_controls']['harmony']['voicing'] = 'open'
            else:
                value['tracks'][0]['notes'][0]['pitch'] += 1
            score.write_text(json.dumps(value))
        before = snapshot(path)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        monkeypatch.setattr(c, 'render_choices', forbidden)
        monkeypatch.setattr(c, 'export_piece', forbidden)
        with pytest.raises(ValueError):
            prepare_review(path, tmp_path / 'listening')
        assert len(sent) == 6 and snapshot(path) == before


@pytest.mark.parametrize('mutation', ['missing_checklist', 'checklist', 'decision', 'receipt',
    'attempt', 'score', 'marker', 'incomplete', 'missing_attempt_identity'])
def test_approval_rejects_tampered_marked_evidence_before_export(
        tmp_path, monkeypatch, isolated, mutation):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    with fixture_http(isolated) as (endpoint, sent):
        run = c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = Path(run['_path'])
        approval = fixture_approval(path, monkeypatch, isolated)
        if mutation == 'missing_checklist':
            del run['evidence']['machine_checklist']
        elif mutation == 'checklist':
            run['evidence']['machine_checklist'][0]['status'] = 'APPROVED'
        elif mutation == 'decision':
            run['evidence']['specialist_controls']['harmony']['voicing'] = 'open'
        elif mutation in ('receipt', 'attempt'):
            owner = run['evidence']['specialist_jobs']['review']['owner']
            target = path / owner / ('model-receipt.json' if mutation == 'receipt' else 'attempt-1.json')
            target.write_bytes(target.read_bytes() + b'\n')
        elif mutation == 'score':
            target = Path(c._load_receipt(path, run)['score'])
            target.write_bytes(target.read_bytes() + b'\n')
        elif mutation == 'marker':
            del run['evidence']['specialist_workflow_version']
        elif mutation == 'missing_attempt_identity':
            del run['evidence']['specialist_jobs']['review']['attempt_sha256']
        else:
            job = run['evidence']['specialist_jobs']['review']
            for key in ('receipt_sha256', 'decision_sha256', 'attempt_sha256'):
                del job[key]
        save_run(run)
        before = snapshot(path)
        monkeypatch.setattr(c, 'export_piece', forbidden)
        monkeypatch.setattr(c, 'render_choices', forbidden)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        with pytest.raises(ValueError):
            c.approve_run(path, approval)
        assert len(sent) == 6 and snapshot(path) == before
        assert not list(path.glob('delivery-*'))


def test_synthetic_final_package_retains_verified_review_and_source_linkage(tmp_path, monkeypatch, isolated):
    synthetic_engine(monkeypatch)
    exports = allow_fixture_export(tmp_path, monkeypatch, isolated)
    with fixture_http(isolated) as (endpoint, sent):
        run = c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = Path(run['_path'])
        approval = fixture_approval(path, monkeypatch, isolated)
        before = snapshot(path)
        monkeypatch.setattr(c, 'render_choices', forbidden)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        result = c.approve_run(path, approval)
        final = Path(result['evidence']['final_package'])
        provenance = exports[-1]
        assert provenance['specialist_evidence'] == exports[0]['specialist_evidence']
        evidence = provenance['specialist_evidence']
        assert evidence['machine_checklist'] == run['evidence']['machine_checklist']
        assert evidence['jobs'] == run['evidence']['specialist_jobs']
        for job in evidence['jobs'].values():
            assert job['receipt_sha256'] == hashlib.sha256((path / job['owner'] / 'model-receipt.json').read_bytes()).hexdigest()
            assert job['reservation']['source_identity_sha256']
        assert 'review' in evidence['jobs']
        assert set(p.name for p in final.iterdir()) == {'music.wav', 'Description.md', 'Tags.md', 'production.json'}
        production = json.loads((final / 'production.json').read_bytes())
        assert production['provenance']['specialist_evidence'] == evidence
        assert 170 <= len((final / 'Description.md').read_text().split()) <= 190
        assert ',' in (final / 'Tags.md').read_text()
        assert len(sent) == 6
        assert all((p.read_bytes(), p.stat().st_mtime_ns) == value for p, value in before.items() if p.name != 'state.json')
        assert result['evidence']['approved_by'] == 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'


@pytest.mark.parametrize('field,value', [('chords', ['Dm', 'G7', 'Cmaj7', 'Am']),
    ('change_every_bars', 1), ('voicing', 'open')])
def test_isolated_harmony_control_changes_only_attributed_compiler_events(field, value):
    base = instrumental.compile_score(BRIEF, CHOICE, plan=PLAN, controls=controls())
    changed = instrumental.compile_score(BRIEF, CHOICE, plan=PLAN, controls=controls(harmony={field: value}))
    assert base['clock'] == changed['clock'] and notes(base, 'lead') == notes(changed, 'lead')
    assert notes(base, 'harmony') != notes(changed, 'harmony')
    if field == 'voicing':
        assert base['harmony'] == changed['harmony']
        assert notes(base, 'bass') == notes(changed, 'bass')
    else:
        assert base['harmony'] != changed['harmony']
        assert notes(base, 'bass') != notes(changed, 'bass')


@pytest.mark.parametrize('route', ['legacy', 'supplied_offline'])
def test_synthetic_legacy_and_offline_final_consumers_keep_no_call_behavior(tmp_path, monkeypatch, isolated, route):
    from music_pipeline.contracts import create_run
    from music_pipeline.engines import local_llm, specialists
    synthetic_engine(monkeypatch)
    exports = allow_fixture_export(tmp_path, monkeypatch, isolated)
    for module, name in ((wf, 'invoke'), (c, 'request_choice'), (local_llm, 'request_plan'),
                         (specialists, 'request_specialist')):
        monkeypatch.setattr(module, name, forbidden)
    if route == 'legacy':
        root = tmp_path / 'legacy'; root.mkdir()
        run = c.resume(create_run(root, BRIEF), choices=CHOICE)
    else:
        run = c.new_run(BRIEF, tmp_path / 'runs', choices=CHOICE)
    assert run['state'] == 'AUDITION_PENDING' and not run['evidence'].get('specialist_jobs')
    path = Path(run['_path'])
    approval = fixture_approval(path, monkeypatch, isolated)
    monkeypatch.setattr(c, 'render_choices', forbidden)
    result = c.approve_run(path, approval)
    # Task3 opt-in lifecycle verifies even an empty ownership inventory; historical stays delivered.
    assert result['state'] == ('DELIVERED' if route == 'legacy' else 'CLEANED')
    if route != 'legacy':
        assert result['evidence']['cleanup_result']['removed'] == []
    assert 'specialist_evidence' not in exports[-1]
    assert not result['evidence'].get('specialist_jobs')
    assert not list((path / 'evidence').glob('*-reservation.json'))


@pytest.mark.parametrize('field,value', [('audition_approved', False), ('brief_adherence_pass', False),
    ('approval_source', 'model'), ('rights_status', 'UNRESOLVED')])
def test_synthetic_marked_approval_retains_existing_explicit_gates(tmp_path, monkeypatch, isolated, field, value):
    synthetic_engine(monkeypatch)
    allow_fixture_export(tmp_path, monkeypatch, isolated)
    with fixture_http(isolated) as (endpoint, sent):
        run = c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint)
        path = Path(run['_path'])
        approval = fixture_approval(path, monkeypatch, isolated)
        approval[field] = value
        before = snapshot(path)
        monkeypatch.setattr(c, 'render_choices', forbidden)
        monkeypatch.setattr(c, 'export_piece', forbidden)
        monkeypatch.setattr(wf, 'invoke', forbidden)
        with pytest.raises(ValueError):
            c.approve_run(path, approval)
        assert len(sent) == 6 and snapshot(path) == before
