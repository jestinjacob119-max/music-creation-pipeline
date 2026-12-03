"""Real HTTP fixtures exercise the adapter, not model or musical quality."""
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

import pytest

from test_instrumental import CHOICE
from music_pipeline.contracts import require_current_brief
from music_pipeline.engines.local_llm import request_choice


MODEL = 'music-pipeline-completion-9b'


def current_brief(symbol='S'):
    return require_current_brief({
        'schema_version': 2, 'genre_or_tradition': 'orchestral',
        'subject': symbol * 600, 'emotion': symbol * 600,
        'vocal_type': 'not_applicable', 'duration': 26,
        'duration_range': [24, 30], 'instrumental_vs_sung': 'instrumental',
        'lyrics_language': None, 'use': 'research',
        '_user_locked_tempo': 80, '_user_locked_tuning': '12TET',
        '_user_locked_meter': [4, 4]})


def response(content):
    return {'model': MODEL, 'fixture_not_model_evidence': True,
            'choices': [{'message': {'content': content}}]}


@contextmanager
def local_http_fixture(responses):
    sent = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            sent.append(payload)
            body = responses[min(len(sent) - 1, len(responses) - 1)]
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/v1', sent
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


@pytest.mark.parametrize('symbol', ['S', '\U0001fab6'])
def test_maximum_current_intake_reaches_inference_without_changing_user_fields(tmp_path, symbol):
    brief = current_brief(symbol)
    with local_http_fixture([response(json.dumps(CHOICE))]) as (endpoint, sent):
        report = request_choice(brief, tmp_path / 'job', endpoint=endpoint, max_repairs=0)
    assert report['status'] == 'VALIDATED_BOUNDED_CHOICES'
    assert len(sent) == 1
    assert report['attempts'][0]['prompt_utf8_bytes'] <= 7000
    actual = json.loads(sent[0]['messages'][1]['content'])['locked_brief']
    for key, value in brief.items():
        if key != 'subject_emotional_journey':
            assert actual[key] == value
    assert brief['subject_emotional_journey'] == symbol * 600 + '; intended emotion: ' + symbol * 600


def test_large_invalid_output_does_not_consume_the_next_prompt_budget(tmp_path):
    brief = current_brief()
    invalid = {**CHOICE, 'title': 'invalid title' * 700}
    first = response(json.dumps(invalid))
    with local_http_fixture([first, response(json.dumps(CHOICE))]) as (endpoint, sent):
        report = request_choice(brief, tmp_path / 'job', endpoint=endpoint, max_repairs=1)
    assert len(sent) == 2
    assert report['status'] == 'VALIDATED_BOUNDED_CHOICES'
    assert report['attempts'][0]['response'] == first
    for attempt, wire in zip(report['attempts'], sent, strict=True):
        assert attempt['prompt_utf8_bytes'] <= 7000
        assert attempt['request'] == wire
        locked = json.loads(wire['messages'][1]['content'])['locked_brief']
        assert locked['subject'] == brief['subject']
        assert locked['emotion'] == brief['emotion']
    assert 'Repair only' in sent[1]['messages'][-1]['content']


@pytest.mark.parametrize('malformed', [[], {'model': MODEL, 'choices': [None]},
    {'model': MODEL, 'choices': None},
    {'model': MODEL, 'choices': [{'message': None}]}])
def test_malformed_server_json_retains_a_bounded_failure_receipt(tmp_path, malformed):
    from music_pipeline.engines.local_llm import ModelDecisionError
    directory = tmp_path / 'job'
    with local_http_fixture([malformed]) as (endpoint, sent):
        with pytest.raises(ModelDecisionError) as caught:
            request_choice(current_brief(), directory, endpoint=endpoint, max_repairs=0)
    receipt = json.loads((directory / 'model-receipt.json').read_text())
    assert receipt == caught.value.report
    assert receipt['status'] == 'FAILED'
    assert len(sent) == len(receipt['attempts']) == 1
    assert receipt['attempts'][0]['response'] == malformed
    assert receipt['attempts'][0]['error']


def _boundary_decision(caller: str) -> dict[str, Any]:
    from test_plan_stage import PLAN
    from test_specialist_contracts import DECISIONS
    choices: dict[str, dict[str, Any]] = {'motif': CHOICE, 'plan': PLAN, 'specialist': DECISIONS['harmony']}
    return dict(choices[caller])


def _boundary_request(caller, brief, directory, endpoint, max_repairs):
    from music_pipeline.engines.local_llm import request_plan
    from music_pipeline.engines.specialists import request_specialist
    from test_plan_stage import PLAN
    settings = {'endpoint': endpoint, 'assisted': False, 'max_repairs': max_repairs}
    if caller == 'motif':
        return request_choice(brief, directory, **settings)
    if caller == 'plan':
        return request_plan(brief, CHOICE, directory, **settings)
    return request_specialist('harmony', brief, CHOICE, PLAN, directory, **settings)


def _boundary_body(case, caller):
    """Exact last-wins envelopes and escaped-surrogate classes from I1/I2."""
    decision = _boundary_decision(caller)
    content = json.dumps(decision)
    choices = json.dumps([{'message': {'content': content}}])
    model_field = '"model":' + json.dumps(MODEL)
    if case == 'duplicate-model':
        body = '{"model":"wrong-model",' + model_field + ',"choices":' + choices + '}'
    elif case == 'duplicate-choices':
        body = '{' + model_field + ',"choices":[],"choices":' + choices + '}'
    elif case == 'duplicate-message':
        body = '{' + model_field + ',"choices":[{"message":{},"message":{"content":' + json.dumps(content) + '}}]}'
    elif case == 'duplicate-content':
        body = '{' + model_field + ',"choices":[{"message":{"content":"invalid","content":' + json.dumps(content) + '}}]}'
    else:
        surrogate = chr(0xD800 if 'high' in case else 0xDC00)
        if 'reason' in case:
            decision['title' if caller == 'motif' else 'reason'] = 'An escaped surrogate: ' + surrogate
            content = json.dumps(decision)
        else:
            content = surrogate
        body = json.dumps(response(content))
    return body.encode('utf-8')


@pytest.mark.parametrize('caller', ['motif', 'plan', 'specialist'])
@pytest.mark.parametrize('case', ['duplicate-model', 'duplicate-choices', 'duplicate-message',
                                 'duplicate-content', 'surrogate-high-reason', 'surrogate-high-content',
                                 'surrogate-low-reason', 'surrogate-low-content'])
@pytest.mark.parametrize('mode', ['one-failure', 'exhaust', 'recover'])
def test_shared_boundary_http_rejects_and_retains_i1_i2(tmp_path, monkeypatch, caller, case, mode):
    import http.client
    from urllib.parse import urlsplit
    from music_pipeline.engines.local_llm import ModelDecisionError
    bad = _boundary_body(case, caller)
    valid = response(json.dumps(_boundary_decision(caller)))
    responses = [bad, bad, valid] if mode == 'recover' else [bad]
    directory = tmp_path / 'job'
    brief = current_brief('\U0001fab6')
    if caller != 'plan':
        brief['_user_locked_extra'] = {'exact_unicode': '羽𝄞\\literal'}
    original_connect = http.client.HTTPConnection.connect
    with local_http_fixture(responses) as (endpoint, sent):
        owned_port = urlsplit(endpoint).port

        def guarded_connect(connection):
            assert connection.host == '127.0.0.1' and connection.port == owned_port and owned_port != 1234
            return original_connect(connection)

        monkeypatch.setattr(http.client.HTTPConnection, 'connect', guarded_connect)
        repairs = 0 if mode == 'one-failure' else 2
        if mode == 'recover':
            report = _boundary_request(caller, brief, directory, endpoint, repairs)
            key = {'motif': 'choice', 'plan': 'plan', 'specialist': 'decision'}[caller]
            assert report[key] == _boundary_decision(caller)
            assert report['status'] == {'motif': 'VALIDATED_BOUNDED_CHOICES',
                                       'plan': 'VALIDATED_BOUNDED_PLAN',
                                       'specialist': 'VALIDATED_BOUNDED_SPECIALIST'}[caller]
        else:
            with pytest.raises(ModelDecisionError) as caught:
                _boundary_request(caller, brief, directory, endpoint, repairs)
            report = caught.value.report
            assert report['status'] == 'FAILED'
            assert not any(key in report for key in ('choice', 'plan', 'decision'))
    assert json.loads((directory / 'model-receipt.json').read_text()) == report
    expected_calls = 1 if mode == 'one-failure' else 3
    assert len(sent) == len(report['attempts']) == expected_calls
    failures = report['attempts'][:2] if mode == 'recover' else report['attempts']
    for index, attempt in enumerate(report['attempts'], 1):
        assert json.loads((directory / f'attempt-{index}.json').read_text()) == attempt
        assert attempt['request'] == sent[index - 1]
        assert sent[index - 1]['messages'][:2] == sent[0]['messages'][:2]
        assert attempt['prompt_utf8_bytes'] <= (7000 if caller == 'motif' else 12000)
        locked = json.loads(sent[index - 1]['messages'][1]['content'])['locked_brief']
        for field, value in brief.items():
            if field != 'subject_emotional_journey':
                assert locked[field] == value
    for attempt in failures:
        assert attempt['error']
        assert attempt['response_raw_utf8'] == bad.decode('utf-8')
        if case.startswith('duplicate'):
            assert 'Duplicate JSON field' in attempt['error']
        else:
            assert 'Unicode' in attempt['error']
            if 'reason' in case:
                assert attempt['response'] == json.loads(bad)
        if 'content' in case and case.startswith('surrogate'):
            assert attempt['repair_context']['previous_response_included'] is False
    if mode == 'recover':
        assert 'Repair only' in sent[-1]['messages'][-1]['content']


@pytest.mark.parametrize('caller', ['motif', 'plan', 'specialist'])
def test_shared_boundary_preserves_valid_unicode_and_outer_response_size_cap(tmp_path, caller):
    decision = _boundary_decision(caller)
    decision['title' if caller == 'motif' else 'reason'] = '羽𝄞🪶 attack\\release'
    envelope = response(json.dumps(decision, ensure_ascii=True))
    envelope['fixture_padding'] = 'x' * 20000
    body = json.dumps(envelope, ensure_ascii=False).encode('utf-8')
    assert 16000 < len(body) < 1_048_576
    with local_http_fixture([body]) as (endpoint, sent):
        report = _boundary_request(caller, current_brief(), tmp_path / 'job', endpoint, 0)
    key = {'motif': 'choice', 'plan': 'plan', 'specialist': 'decision'}[caller]
    assert report[key] == decision and len(sent) == 1
    assert report['attempts'][0]['response_raw_utf8'] == body.decode('utf-8')
    assert json.loads((tmp_path / 'job/model-receipt.json').read_text()) == report


@pytest.mark.parametrize('token', ['NaN', 'Infinity', '1e999'])
def test_shared_boundary_rejects_nonfinite_outer_json(tmp_path, token):
    from music_pipeline.engines.local_llm import ModelDecisionError
    valid = json.dumps(response(json.dumps(CHOICE)))
    body = (valid[:-1] + ',"usage":{"invalid_number":' + token + '}}').encode()
    with local_http_fixture([body]) as (endpoint, sent):
        with pytest.raises(ModelDecisionError) as caught:
            _boundary_request('motif', current_brief(), tmp_path / 'job', endpoint, 0)
    assert len(sent) == 1
    assert caught.value.report['attempts'][0]['response_raw_utf8'] == body.decode()
    assert json.loads((tmp_path / 'job/model-receipt.json').read_text()) == caught.value.report


def test_shared_boundary_keeps_existing_one_mib_http_cap(tmp_path):
    from music_pipeline.engines.local_llm import ModelDecisionError
    envelope = response(json.dumps(CHOICE))
    envelope['padding'] = 'x' * 1_048_576
    body = json.dumps(envelope).encode()
    with local_http_fixture([body]) as (endpoint, sent):
        with pytest.raises(ModelDecisionError) as caught:
            _boundary_request('motif', current_brief(), tmp_path / 'job', endpoint, 0)
    assert len(sent) == 1
    attempt = caught.value.report['attempts'][0]
    assert len(attempt['response_raw_utf8'].encode()) == 1_048_577
    assert 'HTTP 200' in attempt['error']
    assert json.loads((tmp_path / 'job/model-receipt.json').read_text()) == caught.value.report
