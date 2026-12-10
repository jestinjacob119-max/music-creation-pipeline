"""Bounded PLAN behavior; HTTP fixtures are not real model/listening evidence."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from test_cli import BRIEF, CHOICE
from test_local_model_reliability import current_brief, local_http_fixture, response

PLAN = {'section_weights': [1, 2, 3, 1], 'high_point': 'contrast',
        'ending': 'taper', 'reason': 'A short opening, a questioning high point and a quieter return.',
        'source_ids': []}
ROOT = Path(__file__).resolve().parents[1]


def plan_api():
    from music_pipeline.engines import local_llm
    assert callable(getattr(local_llm, 'request_plan', None)), 'Live bounded PLAN adapter is missing'
    from music_pipeline import planning
    return local_llm.request_plan, planning.validate_plan


def test_plan_changes_actual_section_boundaries_dynamics_and_ending():
    from music_pipeline.engines.instrumental import compile_score
    from music_pipeline.engines import local_llm
    assert callable(getattr(local_llm, 'request_plan', None)), 'Live bounded PLAN adapter is missing'
    before = copy.deepcopy(BRIEF)
    plain = compile_score(BRIEF, CHOICE)
    planned = compile_score(BRIEF, CHOICE, plan=PLAN)
    assert planned['clock'] == plain['clock']
    assert sum(row['bars'] for row in planned['sections']) == planned['clock']['bars']
    assert planned['sections'] != plain['sections']
    assert planned['plan']['high_point']['section'] == PLAN['high_point']
    assert planned['tracks'][0]['performance'] != plain['tracks'][0]['performance']
    other = compile_score(BRIEF, CHOICE, plan={**PLAN, 'ending': 'held_release'})
    assert planned['tracks'][0]['performance'] != other['tracks'][0]['performance']
    assert BRIEF == before


@pytest.mark.parametrize('change', [
    {'section_weights': [True, 2, 3, 1]}, {'section_weights': [0, 2, 3, 1]},
    {'section_weights': [1, 2, 3]}, {'section_weights': [1, 2, 3, 5]},
    {'high_point': 'invented'}, {'ending': 'download a plugin'},
    {'reason': 'x' * 241}, {'command': 'never execute'},
    {'source_ids': ['invented']}, {'source_ids': ['a', 'a']},
])
def test_plan_rejects_invalid_or_unattributed_control_data(change):
    _, validate = plan_api()
    with pytest.raises(ValueError):
        validate({**PLAN, **change}, allowed_source_ids=[])


def test_plan_adapter_consumes_real_manual_example_and_stage_cards(tmp_path):
    request, _ = plan_api()
    with local_http_fixture([response(json.dumps(PLAN))]) as (endpoint, sent):
        report = request(BRIEF, CHOICE, tmp_path / 'plan', endpoint=endpoint, max_repairs=0)
    assert report['status'] == 'VALIDATED_BOUNDED_PLAN'
    assert report['plan'] == PLAN
    wire = json.loads(sent[0]['messages'][1]['content'])
    assert wire['prior_choice'] == CHOICE
    assert wire['stage_instruction'] == (ROOT / 'instructions/stages/plan.md').read_text()
    assert wire['worked_example']['example_kind'] == 'AUTHORED_WORKED_EXAMPLE_NOT_MODEL_OUTPUT'
    assert set(wire['worked_example']['bounded_plan']) == set(PLAN)
    assert 'example_kind' not in report['plan']
    assert wire['reference_data']['stage'] == 'plan'
    for row in report['instruction_sources']:
        assert hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256']
    assert json.loads((tmp_path / 'plan/model-receipt.json').read_text()) == report


def test_maximum_multibyte_brief_is_immutable_and_repairs_are_bounded(tmp_path):
    request, _ = plan_api()
    brief = current_brief('\U0001fab6')
    invalid = {**PLAN, 'reason': 'oversized' * 1000}
    with local_http_fixture([response(json.dumps(invalid)), response(json.dumps(PLAN))]) as (endpoint, sent):
        report = request(brief, CHOICE, tmp_path / 'plan', endpoint=endpoint, max_repairs=1)
    assert len(sent) == len(report['attempts']) == 2
    for attempt, payload in zip(report['attempts'], sent, strict=True):
        assert attempt['request'] == payload
        assert attempt['prompt_utf8_bytes'] <= 12000
        locked = json.loads(payload['messages'][1]['content'])['locked_brief']
        for key, value in brief.items():
            if key != 'subject_emotional_journey':
                assert locked[key] == value
    assert report['attempts'][0]['response']['fixture_not_model_evidence'] is True


def test_unknown_sources_and_duplicate_fields_are_not_accepted_from_a_model(tmp_path):
    request, _ = plan_api()
    duplicate = json.dumps(PLAN)[:-1] + ',"ending":"held_release"}'
    from music_pipeline.engines.local_llm import ModelDecisionError
    with local_http_fixture([response(duplicate)]) as (endpoint, sent):
        with pytest.raises(ModelDecisionError):
            request(BRIEF, CHOICE, tmp_path / 'plan', endpoint=endpoint, max_repairs=0)
    receipt = json.loads((tmp_path / 'plan/model-receipt.json').read_text())
    assert receipt['status'] == 'FAILED'
    assert len(sent) == 1
    assert 'error' in receipt['attempts'][0]

def test_ordinary_coordinator_uses_plan_and_resume_does_not_repeat_inference():
    import tempfile
    from music_pipeline.coordinator import new_run, resume
    from test_specialist_contracts import DECISIONS
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        with local_http_fixture([response(json.dumps(v)) for v in (CHOICE, PLAN, *list(DECISIONS.values())[:3])]) as (endpoint, sent):
            run = new_run(BRIEF, Path(tmp) / 'runs', stop_after='render', endpoint=endpoint)
            assert run['state'] == 'RENDER'
            assert run['evidence']['bounded_plan'] == PLAN
            assert len(sent) == 5
            again = resume(Path(run['_path']), stop_after='render', endpoint=endpoint)
            assert again['revision'] == run['revision']
            assert len(sent) == 5
            assert again['brief'] == BRIEF
            job = Path(run['_path']) / run['evidence']['plan_job']
            receipt = json.loads((job / 'model-receipt.json').read_text())
            assert receipt['stage'] == 'plan'
            assert receipt['attempts'][0]['request'] == sent[1]
            (job / 'model-receipt.json').write_text('{}')
            with pytest.raises(ValueError, match='PLAN receipt'):
                resume(Path(run['_path']), stop_after='render', endpoint=endpoint)


def test_failed_plan_cannot_silently_renew_its_budget_on_resume():
    import tempfile
    from music_pipeline.coordinator import new_run, resume
    from music_pipeline.engines.local_llm import ModelDecisionError
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        root = Path(tmp) / 'runs'
        bad = response(json.dumps({**PLAN, 'high_point': 'unsupported'}))
        with local_http_fixture([response(json.dumps(CHOICE)), bad]) as (endpoint, sent):
            with pytest.raises(ModelDecisionError):
                new_run(BRIEF, root, stop_after='render', endpoint=endpoint)
            assert len(sent) == 4
            path = next(root.glob('request-*/run-*'))
            with pytest.raises(ValueError, match='PLAN budget'):
                resume(path, stop_after='render', endpoint=endpoint)
            assert len(sent) == 4


def test_legacy_run_and_supplied_choice_do_not_claim_new_plan_inference():
    import tempfile
    from music_pipeline.contracts import create_run
    from music_pipeline.coordinator import new_run, resume
    with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as tmp:
        root = Path(tmp)
        with local_http_fixture([response(json.dumps(PLAN))]) as (endpoint, sent):
            old = create_run(root, BRIEF)
            run = resume(old, choices=CHOICE, stop_after='render', endpoint=endpoint)
            assert run['state'] == 'RENDER'
            assert 'bounded_plan' not in run['evidence']
            fresh = new_run(BRIEF, root / 'fresh', choices=CHOICE, stop_after='render', endpoint=endpoint)
            assert 'bounded_plan' not in fresh['evidence']
            assert sent == []
