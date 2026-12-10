"""Receipt-only counterexamples: real loopback fixtures, no model inference."""
import copy
import json

import pytest

from music_pipeline import coordinator as c, specialist_workflow as wf
from music_pipeline.state import load_run
from test_cli import BRIEF
from test_specialist_integration import synthetic_engine
from test_task2_evidence_boundaries import isolated as _isolated, fixture_http, forbidden, snapshot


isolated = _isolated

def retained_plan(tmp_path, monkeypatch, isolated, mutate):
    synthetic_engine(monkeypatch)
    original = wf.invoke

    def interrupted(stage, run, target, settings, inputs):
        report = original(stage, run, target, settings, inputs)
        if stage == 'plan':
            mutate(report, target)
            for attempt in report['attempts']:
                (target.parent / f"attempt-{attempt['attempt']}.json").write_text(json.dumps(attempt))
            target.write_text(json.dumps(report))
            raise KeyboardInterrupt('synthetic receipt-only PLAN checkpoint')
        return report

    monkeypatch.setattr(wf, 'invoke', interrupted)
    with fixture_http(isolated) as (endpoint, sent):
        with pytest.raises(KeyboardInterrupt):
            c.new_run(BRIEF, tmp_path / 'runs', endpoint=endpoint, max_repairs=0)
        assert len(sent) == 2
    path = next((tmp_path / 'runs').glob('request-*/run-*'))
    monkeypatch.setattr(wf, 'invoke', forbidden)
    return path


@pytest.mark.parametrize('mutation', ['clock', 'system', 'extra_message'])
def test_plan_wire_mismatch_rejected_before_first_adoption(tmp_path, monkeypatch, isolated, mutation):
    def corrupt(report, target):
        messages = report['attempts'][0]['request']['messages']
        if mutation == 'clock':
            wire = json.loads(messages[1]['content'])
            wire['tool_computed_clock']['bars'] += 4
            messages[1]['content'] = json.dumps(wire)
        elif mutation == 'system':
            messages[0]['content'] = 'Different instructions, not the reserved PLAN contract'
        else:
            messages.append({'role':'user', 'content':'Additional unreserved directive'})
    path = retained_plan(tmp_path, monkeypatch, isolated, corrupt)
    before = snapshot(path)
    with pytest.raises(ValueError, match='wire|request|PLAN'):
        wf.ensure(load_run(path), 'plan')
    assert snapshot(path) == before


def test_unchanged_plan_receipt_is_adopted_without_inference(tmp_path, monkeypatch, isolated):
    path = retained_plan(tmp_path, monkeypatch, isolated, lambda report, target: None)
    report = wf.ensure(load_run(path), 'plan')
    assert report['status'] == 'VALIDATED_BOUNDED_PLAN'
    assert 'receipt_sha256' in load_run(path)['evidence']['specialist_jobs']['plan']


def test_raw_decision_bool_cannot_equal_a_validated_integer(tmp_path, monkeypatch, isolated):
    def corrupt(report, target):
        response = report['attempts'][0]['response']
        decision = json.loads(response['choices'][0]['message']['content'])
        decision['section_weights'][0] = True
        report['plan']['section_weights'][0] = 1
        response['choices'][0]['message']['content'] = json.dumps(decision)
        report['attempts'][0]['response_raw_utf8'] = json.dumps(response)
    path = retained_plan(tmp_path, monkeypatch, isolated, corrupt)
    before = snapshot(path)
    with pytest.raises(ValueError):
        wf.ensure(load_run(path), 'plan')
    assert snapshot(path) == before


def test_extra_attempt_is_not_hidden_by_report_list(tmp_path, monkeypatch, isolated):
    def corrupt(report, target):
        extra = copy.deepcopy(report['attempts'][0]); extra['attempt'] = 2
        (target.parent / 'attempt-2.json').write_text(json.dumps(extra))
    path = retained_plan(tmp_path, monkeypatch, isolated, corrupt)
    before = snapshot(path)
    with pytest.raises(ValueError, match='attempt|inventory'):
        wf.ensure(load_run(path), 'plan')
    assert snapshot(path) == before


def test_id_only_card_is_not_source_consumption(tmp_path, monkeypatch, isolated):
    def corrupt(report, target):
        packet = json.loads(report['packet']['content'])
        key = next(k for k in ('references', 'studies') if packet[k])
        packet[key][0] = {'id': packet[key][0]['id']}
        report['packet']['content'] = json.dumps(packet)
        request = report['attempts'][0]['request']
        wire = json.loads(request['messages'][1]['content']); wire['reference_data'] = packet
        request['messages'][1]['content'] = json.dumps(wire)
    path = retained_plan(tmp_path, monkeypatch, isolated, corrupt)
    before = snapshot(path)
    with pytest.raises(ValueError, match='projection|source|Knowledge'):
        wf.ensure(load_run(path), 'plan')
    assert snapshot(path) == before
