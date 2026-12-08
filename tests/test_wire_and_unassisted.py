"""Loopback protocol evidence only, never model or musical qualification."""
import base64
import json
from pathlib import Path

import pytest

from music_pipeline.engines.local_llm import ModelDecisionError, request_choice, request_plan
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture, response
from test_plan_stage import PLAN


def test_non_utf8_wire_is_failed_and_original_bytes_retained(tmp_path):
    raw = json.dumps(response(json.dumps(CHOICE))).encode('utf-16')
    with local_http_fixture([raw]) as (endpoint, sent):
        with pytest.raises(ModelDecisionError):
            request_choice(BRIEF, tmp_path / 'job', endpoint=endpoint, max_repairs=0)
    report = json.loads((tmp_path / 'job' / 'model-receipt.json').read_bytes())
    assert report['status'] == 'FAILED' and len(sent) == 1
    assert base64.b64decode(report['attempts'][0]['response_raw_base64']) == raw


@pytest.mark.parametrize('assisted', [False, True])
def test_unassisted_plan_does_not_read_teaching_files(tmp_path, monkeypatch, assisted):
    original = Path.read_bytes
    blocked = {'plan.md', 'plan.bounded.json'}

    def read(path):
        if path.name in blocked and 'instructions' in path.parts:
            raise PermissionError('synthetic teaching files unavailable')
        return original(path)

    monkeypatch.setattr(Path, 'read_bytes', read)
    with local_http_fixture([response(json.dumps(PLAN))]) as (endpoint, sent):
        if assisted:
            with pytest.raises(PermissionError):
                request_plan(BRIEF, CHOICE, tmp_path / 'plan', assisted=True, endpoint=endpoint, max_repairs=0)
            assert not sent
        else:
            report = request_plan(BRIEF, CHOICE, tmp_path / 'plan', assisted=False, endpoint=endpoint, max_repairs=0)
            assert report['status'] == 'VALIDATED_BOUNDED_PLAN' and len(sent) == 1
            assert [r['path'] for r in report['instruction_sources']] == ['instructions/stages/plan.bounded.schema.json']
            wire = json.loads(sent[0]['messages'][1]['content'])
            assert wire['stage_instruction'] is None and wire['worked_example'] is None
