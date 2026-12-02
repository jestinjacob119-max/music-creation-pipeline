"""Real HTTP fixtures exercise the adapter, not model or musical quality."""
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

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
            self.wfile.write(json.dumps(body).encode())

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
