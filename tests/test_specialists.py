"""Synthetic HTTP protocol proof only: no native model, audio, or approval."""
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from test_cli import BRIEF, CHOICE
from test_local_model_reliability import current_brief, local_http_fixture, response
from test_plan_stage import PLAN
from test_specialist_contracts import DECISIONS
from music_pipeline.engines import local_llm

ROOT = Path(__file__).resolve().parents[1]
STAGES = tuple(DECISIONS)


@pytest.fixture(autouse=True)
def no_real_model_connection(monkeypatch):
    import http.client
    original = http.client.HTTPConnection.connect

    def connect(connection):
        assert connection.host == '127.0.0.1' and connection.port != 1234
        return original(connection)

    monkeypatch.setattr(http.client.HTTPConnection, 'connect', connect)


def api():
    from music_pipeline.engines.specialists import request_specialist
    return request_specialist


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def retained(directory, report):
    assert json.loads((directory / 'model-receipt.json').read_text()) == report
    for index, attempt in enumerate(report['attempts'], 1):
        assert json.loads((directory / f'attempt-{index}.json').read_text()) == attempt


@pytest.mark.parametrize('stage', STAGES)
@pytest.mark.parametrize('assisted', [False, True])
def test_four_stage_http_success_schema_and_actual_consumption(tmp_path, stage, assisted):
    prior = {key: copy.deepcopy(DECISIONS[key]) for key in STAGES[:STAGES.index(stage)]}
    facts = {'peak_db': -3.5, 'clipped': False, 'sections': [1, 2, 3, 4], 'note': None}
    brief = current_brief('S')
    frozen = copy.deepcopy((brief, CHOICE, PLAN, prior, facts))
    directory = tmp_path / 'job'
    with local_http_fixture([response(json.dumps(DECISIONS[stage]))]) as (endpoint, sent):
        report = api()(stage, brief, CHOICE, PLAN, directory, endpoint=endpoint,
                       assisted=assisted, prior=prior, observations=facts)
    assert report['status'] == 'VALIDATED_BOUNDED_SPECIALIST'
    assert report['stage'] == stage and report['decision'] == DECISIONS[stage]
    assert report['assisted'] is assisted and report['endpoint'] == endpoint
    assert report['model'] == 'music-pipeline-completion-9b'
    assert report['seed'] == 20261203 and report['max_repairs'] == 2
    for name, value in zip(('brief', 'choice', 'plan', 'prior', 'observations'), frozen):
        assert report[name + '_sha256'] == digest(value)
    assert (brief, CHOICE, PLAN, prior, facts) == frozen
    assert len(sent) == len(report['attempts']) == 1
    assert report['attempts'][0]['request'] == sent[0]
    wire = json.loads(sent[0]['messages'][1]['content'])
    assert wire['observations'] == facts
    assert wire['prior_specialists'] == prior
    schema = sent[0]['response_format']['json_schema']['schema']
    assert set(schema['required']) == set(schema['properties']) == set(DECISIONS[stage])
    assert schema['additionalProperties'] is False
    source_schema = schema['properties']['source_ids']
    sources = report['source_ids_supplied']
    assert source_schema['uniqueItems'] is True
    if sources:
        assert source_schema['items']['enum'] == sources
    else:
        assert source_schema['maxItems'] == 0
    if assisted:
        assert wire['stage_instruction'] == (ROOT / f'instructions/stages/{stage}.md').read_text()
        example = json.loads((ROOT / f'instructions/examples/{stage}.bounded.json').read_text())
        assert wire['worked_example'] == example
        assert set(example) == set(DECISIONS[stage]) and example['source_ids'] == []
        assert wire['reference_data']['stage'] == stage
        assert wire['reference_data']['style'] == brief['genre_or_tradition']
        assert report['packet']['source_ids'] == sources
        assert report['packet']['consumed_sources']
        for row in report['packet']['consumed_sources']:
            assert hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256']
        assert len(report['instruction_sources']) == 3
    else:
        assert 'stage_instruction' not in wire and 'worked_example' not in wire
        assert 'reference_data' not in wire
        assert report['packet'] is None and sources == []
        assert [row['path'] for row in report['instruction_sources']] == [f'instructions/stages/{stage}.bounded.schema.json']
        assert 'knowledge/' not in json.dumps(sent)
    for row in report['instruction_sources']:
        assert hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256']
    retained(directory, report)


@pytest.mark.parametrize('bad', [
    {'source_ids': ['invented']}, {'extra': 'not-stripped'},
    {'stage': 'harmony', 'choices': {}}, {'chords': [['C']] * 4},
])
def test_invalid_decision_exhausts_exactly_three_calls(tmp_path, bad):
    value = {**DECISIONS['harmony'], **bad}
    with local_http_fixture([response(json.dumps(value))]) as (endpoint, sent):
        with pytest.raises(local_llm.ModelDecisionError) as caught:
            api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
    assert len(sent) == len(caught.value.report['attempts']) == 3
    assert caught.value.report['status'] == 'FAILED'
    retained(tmp_path / 'job', caught.value.report)
    assert sent[1]['messages'][:2] == sent[2]['messages'][:2] == sent[0]['messages']


@pytest.mark.parametrize('stage', STAGES)
def test_maximum_unicode_locks_and_full_failed_response_in_bounded_repairs(tmp_path, stage):
    brief = current_brief('\U0001fab6')
    brief['_user_locked_extra'] = {'articulation': 'retain exactly'}
    invalid = response(json.dumps({**DECISIONS[stage], 'reason': 'bad' * 4000}))
    duplicate = json.dumps(DECISIONS[stage])[:-1] + ',"reason":"duplicate"}'
    with local_http_fixture([invalid, response(duplicate), response(json.dumps(DECISIONS[stage]))]) as (endpoint, sent):
        report = api()(stage, brief, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
    assert len(sent) == len(report['attempts']) == 3
    assert report['attempts'][0]['response'] == invalid
    assert report['attempts'][1]['response'] == response(duplicate)
    assert report['attempts'][0]['repair_context']['previous_response_included'] is False
    for payload, attempt in zip(sent, report['attempts'], strict=True):
        assert attempt['prompt_utf8_bytes'] <= report['prompt_utf8_limit'] == 12000
        locked = json.loads(payload['messages'][1]['content'])['locked_brief']
        assert 'subject_emotional_journey' not in locked
        for key, value in brief.items():
            if key != 'subject_emotional_journey':
                assert locked[key] == value
    retained(tmp_path / 'job', report)


@pytest.mark.parametrize('malformed', [[], {'model': 'wrong', 'choices': []},
    {'model': 'music-pipeline-completion-9b', 'choices': [None]},
    {'model': 'music-pipeline-completion-9b', 'choices': [{'message': None}]},
    response('not json'), response('[]'), response('{"reason":NaN}')])
def test_bad_server_or_model_json_is_failure_not_evidence(tmp_path, malformed):
    with local_http_fixture([malformed]) as (endpoint, sent):
        with pytest.raises(local_llm.ModelDecisionError) as caught:
            api()('review', BRIEF, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint, max_repairs=0)
    assert len(sent) == 1
    assert caught.value.report['attempts'][0]['response'] == malformed
    retained(tmp_path / 'job', caught.value.report)


@pytest.mark.parametrize('settings', [
    {'assisted': 1}, {'assisted': None}, {'seed': True}, {'seed': 2.0}, {'seed': float('nan')},
    {'max_repairs': True}, {'max_repairs': -1}, {'max_repairs': 3}, {'max_repairs': 1.0},
    {'model': ''}, {'model': ' '}, {'model': 'x' * 129}, {'model': 'bad\nmodel'},
    {'model': False}, {'endpoint': 'http://example.org/v1'},
    {'endpoint': 'http://user:secret@127.0.0.1/v1'},
])
def test_invalid_settings_before_network_or_directory(tmp_path, settings):
    with local_http_fixture([]) as (endpoint, sent):
        with pytest.raises(ValueError):
            api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'job',
                  **{'endpoint': endpoint, **settings})
        assert sent == []
    assert not (tmp_path / 'job').exists()


@pytest.mark.parametrize('changes', [
    {'stage': []}, {'stage': False}, {'brief': {}}, {'choice': {}}, {'plan': {}},
    {'prior': []}, {'prior': {'arrangement': DECISIONS['arrangement']}},
    {'prior': {'review': DECISIONS['review']}}, {'prior': {'unknown': {}}},
    {'prior': {42: {}}}, {'prior': {'arrangement': {}}},
    {'observations': []}, {'observations': {'x': float('inf')}},
    {'observations': {'x': object()}}, {'observations': {1: 'bad'}},
    {'observations': {'x': ['s'] * 33}}, {'observations': {'x': 's' * 257}},
    {'observations': {'x': {str(i): 'x' * 256 for i in range(20)}}},
    {'observations': {'x': [[[[[1]]]]]}}, {'observations': {'path': '/etc/passwd'}},
])
def test_invalid_inputs_before_network_or_directory(tmp_path, changes):
    values: dict[str, Any] = {'stage': 'arrangement', 'brief': BRIEF, 'choice': CHOICE, 'plan': PLAN}
    values.update(changes)
    with local_http_fixture([]) as (endpoint, sent):
        with pytest.raises(ValueError):
            api()(**values, workdir=tmp_path / 'job', endpoint=endpoint)
        assert sent == []
    assert not (tmp_path / 'job').exists()


def test_none_hashes_and_unknown_citation_constraint(tmp_path):
    with local_http_fixture([response(json.dumps(DECISIONS['harmony']))]) as (endpoint, sent):
        report = api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
    assert report['prior_sha256'] == report['observations_sha256'] == digest(None)
    ids = report['source_ids_supplied']
    assert ids
    value = {**DECISIONS['harmony'], 'source_ids': [ids[0]]}
    with local_http_fixture([response(json.dumps(value))]) as (endpoint, sent):
        report2 = api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'cited', endpoint=endpoint)
    assert report2['decision'] == value


def test_oversized_locked_base_fails_receipt_without_network(tmp_path):
    brief = current_brief()
    brief['_user_locked_large'] = '\U0001fab6' * 4000
    with local_http_fixture([]) as (endpoint, sent):
        with pytest.raises(local_llm.ModelDecisionError) as caught:
            api()('review', brief, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
        assert sent == []
    assert caught.value.report['status'] == 'FAILED' and caught.value.report['attempts'] == []
    assert caught.value.report['brief_sha256'] == digest(brief)
    retained(tmp_path / 'job', caught.value.report)


@pytest.mark.parametrize('kind', ['parent', 'target', 'existing'])
def test_no_follow_and_exclusive_workdir_before_network(tmp_path, kind):
    outside = tmp_path / 'outside'
    outside.mkdir()
    directory = tmp_path / 'job'
    if kind == 'parent':
        (tmp_path / 'link').symlink_to(outside, target_is_directory=True)
        directory = tmp_path / 'link/job'
    elif kind == 'target':
        directory.symlink_to(outside, target_is_directory=True)
    else:
        directory.mkdir()
        (directory / 'model-receipt.json').write_text('original')
    with local_http_fixture([]) as (endpoint, sent):
        with pytest.raises(OSError):
            api()('harmony', BRIEF, CHOICE, PLAN, directory, endpoint=endpoint)
        assert sent == []
    assert list(outside.iterdir()) == []
    if kind == 'existing':
        assert (directory / 'model-receipt.json').read_text() == 'original'


def snapshot(tmp_path, monkeypatch):
    from music_pipeline.engines import specialists
    root = tmp_path / 'snapshot'
    for stage in STAGES:
        for name in (f'instructions/stages/{stage}.md',
                     f'instructions/stages/{stage}.bounded.schema.json',
                     f'instructions/examples/{stage}.bounded.json'):
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / name).read_bytes())
    monkeypatch.setattr(specialists, 'ROOT', root)
    return root


@pytest.mark.parametrize('source', ['manual', 'schema', 'example'])
def test_consumed_byte_mutations_change_receipt_identity(tmp_path, monkeypatch, source):
    root = snapshot(tmp_path, monkeypatch)
    names = {'manual': 'instructions/stages/harmony.md',
             'schema': 'instructions/stages/harmony.bounded.schema.json',
             'example': 'instructions/examples/harmony.bounded.json'}
    with local_http_fixture([response(json.dumps(DECISIONS['harmony']))]) as (endpoint, sent):
        first = api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'first', endpoint=endpoint)
        path = root / names[source]
        path.write_bytes(path.read_bytes() + b'\n')
        second = api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'second', endpoint=endpoint)
    one = {row['path']: row['sha256'] for row in first['instruction_sources']}
    two = {row['path']: row['sha256'] for row in second['instruction_sources']}
    assert one[names[source]] != two[names[source]]
    assert len(sent) == 2


@pytest.mark.parametrize('kind', ['invalid_example', 'symlink_file', 'symlink_parent'])
def test_invalid_or_symlink_instruction_sources_refused(tmp_path, monkeypatch, kind):
    root = snapshot(tmp_path, monkeypatch)
    path = root / 'instructions/examples/harmony.bounded.json'
    if kind == 'invalid_example':
        path.write_text(json.dumps({**DECISIONS['harmony'], 'command': 'not allowed'}))
    elif kind == 'symlink_file':
        path.unlink()
        path.symlink_to(ROOT / 'instructions/examples/harmony.bounded.json')
    else:
        stages = root / 'instructions/stages'
        stages.rename(root / 'instructions/moved-stages')
        stages.symlink_to(root / 'instructions/moved-stages', target_is_directory=True)
    with local_http_fixture([]) as (endpoint, sent):
        with pytest.raises((ValueError, OSError)):
            api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
        assert sent == []


@pytest.mark.parametrize('name', ['attempt-1.json', 'model-receipt.json'])
def test_shared_transport_refuses_existing_or_symlink_receipt(tmp_path, name):
    outside = tmp_path / 'outside.json'
    outside.write_text('unchanged')
    directory = tmp_path / 'job'
    directory.mkdir()
    (directory / name).symlink_to(outside)
    with local_http_fixture([response(json.dumps(CHOICE))]) as (endpoint, sent):
        with pytest.raises(FileExistsError):
            local_llm._request_json(directory, endpoint=endpoint, model='music-pipeline-completion-9b',
                seed=1, max_repairs=0, messages=[{'role': 'user', 'content': 'fixture'}], schema={},
                schema_name='fixture', parse_value=local_llm._parse_object, result_key='choice',
                success_status='VALID', report={'status': 'FAILED'})
    assert len(sent) == 1 and outside.read_text() == 'unchanged'


def test_shared_transport_replaced_symlink_parent_cannot_receive_writes(tmp_path, monkeypatch):
    import http.client
    directory = tmp_path / 'parent/job'
    directory.mkdir(parents=True)
    outside = tmp_path / 'outside'
    (outside / 'job').mkdir(parents=True)
    original = http.client.HTTPConnection.getresponse

    def replace_parent(connection):
        result = original(connection)
        directory.parent.rename(tmp_path / 'original-parent')
        directory.parent.symlink_to(outside, target_is_directory=True)
        return result

    monkeypatch.setattr(http.client.HTTPConnection, 'getresponse', replace_parent)
    with local_http_fixture([response(json.dumps(CHOICE))]) as (endpoint, sent):
        with pytest.raises(OSError):
            local_llm._request_json(directory, endpoint=endpoint, model='music-pipeline-completion-9b',
                seed=1, max_repairs=0, messages=[{'role': 'user', 'content': 'fixture'}], schema={},
                schema_name='fixture', parse_value=local_llm._parse_object, result_key='choice',
                success_status='VALID', report={'status': 'FAILED'})
    assert len(sent) == 1 and list((outside / 'job').iterdir()) == []


def test_only_one_shared_transport_invocation_with_real_http(tmp_path, monkeypatch):
    from music_pipeline.engines import specialists
    original = specialists._request_json
    calls = []

    def shared(*args, **kwargs):
        calls.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(specialists, '_request_json', shared)
    with local_http_fixture([response('invalid'), response(json.dumps(DECISIONS['review']))]) as (endpoint, sent):
        report = api()('review', BRIEF, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
    assert len(calls) == 1 and len(sent) == 2
    assert calls[0]['result_key'] == 'decision'
    assert calls[0]['success_status'] == 'VALIDATED_BOUNDED_SPECIALIST'
    assert calls[0]['prompt_limit'] == 12000
    retained(tmp_path / 'job', report)


def test_redundant_prior_prose_is_only_compacted_when_needed(tmp_path):
    brief = current_brief('\U0001fab6')
    prior = {key: {**copy.deepcopy(DECISIONS[key]), 'reason': '\U0001fab6' * 240,
                  'source_ids': ['\U0001fab6' * 99 + str(i) for i in range(8)]}
             for key in STAGES[:-1]}
    with local_http_fixture([response(json.dumps(DECISIONS['review']))]) as (endpoint, sent):
        report = api()('review', brief, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint, prior=prior)
    assert report['prior_sha256'] == digest(prior)
    assert report['prompt_omissions'] and report['packet']['omitted']
    wire = json.loads(sent[0]['messages'][1]['content'])
    for stage, control in prior.items():
        for key, value in control.items():
            if key not in ('reason', 'source_ids'):
                assert wire['prior_specialists'][stage][key] == value
    assert wire['locked_brief']['subject'] == brief['subject']
    assert report['attempts'][0]['prompt_utf8_bytes'] <= 12000


def test_unassisted_does_not_leak_prior_reference_citations(tmp_path):
    citation = 'previous-assisted-reference-only'
    choice = {**CHOICE, 'source_ids': [citation]}
    plan = {**PLAN, 'source_ids': [citation]}
    prior = {'harmony': {**DECISIONS['harmony'], 'source_ids': [citation]}}
    with local_http_fixture([response(json.dumps(DECISIONS['arrangement']))]) as (endpoint, sent):
        report = api()('arrangement', BRIEF, choice, plan, tmp_path / 'job', endpoint=endpoint,
                       assisted=False, prior=prior)
    assert citation not in json.dumps(sent)
    assert report['prior_sha256'] == digest(prior)
    assert report['choice_sha256'] == digest(choice) and report['plan_sha256'] == digest(plan)


def test_actual_card_whitespace_mutation_changes_raw_hash(tmp_path, monkeypatch):
    from music_pipeline import knowledge
    cards = tmp_path / 'cards'
    cards.mkdir()
    for path in knowledge.SKILL_CARDS_DIR.glob('*.json'):
        (cards / path.name).write_bytes(path.read_bytes())
    monkeypatch.setattr(knowledge, 'SKILL_CARDS_DIR', cards)
    with local_http_fixture([response(json.dumps(DECISIONS['harmony']))]) as (endpoint, sent):
        one = api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'one', endpoint=endpoint)
        row = one['packet']['consumed_sources'][0]
        path = cards / Path(row['path']).name
        path.write_bytes(path.read_bytes() + b'\n')
        two = api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'two', endpoint=endpoint)
    hashes = {item['path']: item['sha256'] for item in two['packet']['consumed_sources']}
    assert hashes[row['path']] != row['sha256']
    assert hashes[row['path']] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(sent) == 2


def test_actual_invalid_knowledge_is_not_suppressed(tmp_path, monkeypatch):
    from music_pipeline import knowledge
    cards = tmp_path / 'cards'
    cards.mkdir()
    for path in knowledge.SKILL_CARDS_DIR.glob('*.json'):
        data = json.loads(path.read_bytes())
        if data['stage'] == 'harmony':
            data['trusted_instructions'] = True
        (cards / path.name).write_text(json.dumps(data))
    monkeypatch.setattr(knowledge, 'SKILL_CARDS_DIR', cards)
    with local_http_fixture([]) as (endpoint, sent):
        with pytest.raises(ValueError, match='knowledge'):
            api()('harmony', BRIEF, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
        assert sent == []


@pytest.mark.parametrize('stage', STAGES)
def test_authored_schema_bounds_and_examples_match_pure_contract(stage):
    import re
    from music_pipeline.engines.instrumental import CHORDS
    from music_pipeline.specialists import validate_specialist
    schema = json.loads((ROOT / f'instructions/stages/{stage}.bounded.schema.json').read_bytes())
    example = json.loads((ROOT / f'instructions/examples/{stage}.bounded.json').read_bytes())
    assert validate_specialist(stage, example, genre='orchestral', allowed_source_ids=[]) == example
    assert set(schema['required']) == set(schema['properties']) == set(example)
    reason = schema['properties']['reason']
    assert reason['minLength'] == 1 and reason['maxLength'] == 240
    for text in ('', ' ', '\x7f', '\x00', 'bad\n', 'bad\r'):
        assert re.fullmatch(reason['pattern'], text) is None
    assert re.fullmatch(reason['pattern'], r' attack\release ')
    sources = schema['properties']['source_ids']
    assert sources['maxItems'] == 8 and sources['uniqueItems'] is True
    assert sources['items']['maxLength'] == 100
    if stage == 'harmony':
        assert set(schema['properties']['chords']['items']['enum']) == set(CHORDS)
        assert schema['properties']['chords']['minItems'] == 4
        assert schema['properties']['chords']['maxItems'] == 8
        assert schema['properties']['change_every_bars']['enum'] == [1, 2, 4]
    elif stage == 'arrangement':
        assert schema['properties']['section_texture']['minItems'] == schema['properties']['section_texture']['maxItems'] == 4
    elif stage == 'performance':
        offsets = schema['properties']['section_velocity']
        assert offsets['minItems'] == offsets['maxItems'] == 4
        assert offsets['items'] == {'type': 'integer', 'minimum': -12, 'maximum': 12}
    else:
        assert schema['properties']['focus']['uniqueItems'] is True
        assert schema['properties']['focus']['minItems'] == 1
        assert schema['properties']['focus']['maxItems'] == 4


def test_raw_malformed_http_json_retained_before_successful_repair(tmp_path):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    raw_failure = b'{malformed server json: full fixture body}'
    sent = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            sent.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            body = raw_failure if len(sent) == 1 else json.dumps(response(json.dumps(DECISIONS['review']))).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        report = api()('review', BRIEF, CHOICE, PLAN, tmp_path / 'job',
                       endpoint=f'http://127.0.0.1:{server.server_port}/v1')
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
    assert len(sent) == len(report['attempts']) == 2
    assert report['attempts'][0]['response_raw_utf8'] == raw_failure.decode()
    assert report['attempts'][0]['error']
    retained(tmp_path / 'job', report)


def test_base_without_room_for_repairs_fails_before_network(tmp_path):
    brief = current_brief('S')
    with local_http_fixture([response(json.dumps(DECISIONS['harmony']))]) as (endpoint, sent):
        baseline = api()('harmony', brief, CHOICE, PLAN, tmp_path / 'baseline', endpoint=endpoint, assisted=False)
    base_bytes = baseline['attempts'][0]['prompt_utf8_bytes']
    brief['_user_locked_pad'] = 'x' * (11990 - base_bytes - len(',"_user_locked_pad":""'))
    with local_http_fixture([response(json.dumps(DECISIONS['harmony']))]) as (endpoint, sent):
        with pytest.raises(local_llm.ModelDecisionError) as caught:
            api()('harmony', brief, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint, assisted=False)
        assert sent == []
    assert caught.value.report['attempts'] == [] and caught.value.report['status'] == 'FAILED'
    assert 'repair' in caught.value.report['failure']
    retained(tmp_path / 'job', caught.value.report)


@pytest.mark.parametrize('genre', ['folk', 'orchestral', 'jazz', 'electronic'])
def test_style_qualified_arrangement_schema_constrains_handoff(tmp_path, genre):
    brief = {**current_brief('S'), 'genre_or_tradition': genre}
    with local_http_fixture([response(json.dumps(DECISIONS['arrangement']))]) as (endpoint, sent):
        report = api()('arrangement', brief, CHOICE, PLAN, tmp_path / 'job', endpoint=endpoint)
    handoffs = sent[0]['response_format']['json_schema']['schema']['properties']['lead_handoff']['enum']
    assert handoffs == (['none', 'flute_contrast', 'viola_return'] if genre == 'orchestral' else ['none'])
    assert json.loads(report['packet']['content'])['style'] == genre
