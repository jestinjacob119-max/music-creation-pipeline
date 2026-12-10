"""Version-one durable specialist workflow. No transport or automatic repair budget reset.

Reservation and completion are separate: adapters exclusively own their job directories;
run-owned reservation files exist before the first adapter/network operation.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import uuid

from .delivery import _open_directory, _write_at
from .owned_records import data_digest as digest
from .state import save_run
from .versions import _read
from .engines.local_llm import _load_json, validate_endpoint

ROOT = Path(__file__).resolve().parents[1]
ORDER = ('motif', 'plan', 'harmony', 'arrangement', 'performance', 'review')
DEFAULTS = {'assisted': True, 'endpoint': 'http://127.0.0.1:1234/v1',
            'model': 'music-pipeline-completion-9b', 'seed': None, 'max_repairs': 2}


def settings_for(run, **provided):
    evidence = run['evidence']
    recorded = evidence.get('workflow_settings', DEFAULTS)
    result = {key: recorded[key] if provided.get(key) is None else provided[key] for key in DEFAULTS}
    result['endpoint'] = validate_endpoint(result['endpoint'])
    if (type(result['assisted']) is not bool or type(result['model']) is not str or
            not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}', result['model']) or
            (result['seed'] is not None and type(result['seed']) is not int) or
            type(result['max_repairs']) is not int or not 0 <= result['max_repairs'] <= 2):
        raise ValueError('Explicit bounded workflow settings required')
    if evidence.get('specialist_jobs') and result != recorded:
        raise ValueError('Frozen workflow settings changed; no implicit inference or budget')
    if evidence.get('workflow_settings') != result:
        evidence['workflow_settings'] = result
        save_run(run)
    return result


def stage_settings(run, stage):
    result = dict(run['evidence']['workflow_settings'])
    if result['seed'] is None:
        result['seed'] = 20261202 if stage == 'motif' else 20261203
    return result


def source_identity(stage, assisted):
    """Conservative source revision: any reference registry edit requires review.

    All registry/snapshot bytes are frozen, not a claim all were sent to the model.
    Actual consumed subsets remain in adapter receipts and are independently checked.
    """
    paths = []
    if stage != 'motif':
        paths.append(ROOT / f'instructions/stages/{stage}.bounded.schema.json')
        if assisted:
            paths.extend([ROOT / f'instructions/stages/{stage}.md', ROOT / f'instructions/examples/{stage}.bounded.json'])
    if assisted:
        paths.extend(
            p for p in (ROOT / 'knowledge').rglob('*')
            if p.is_file() and not any(part.startswith('.') for part in p.relative_to(ROOT / 'knowledge').parts)
        )
        paths.extend([ROOT/'docs/skill-integration.json', ROOT/'docs/discovery/skill-inventory.json'])
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(_read(p)).hexdigest() for p in sorted(paths)}


def inputs_for(run, stage):
    e = run['evidence']
    if stage == 'motif':
        return {'brief':run['brief']}
    inputs = {'brief':run['brief'], 'choice':e['choice']}
    if stage != 'plan':
        inputs.update(plan=e['bounded_plan'], prior={k:e['specialist_controls'][k] for k in ORDER[2:ORDER.index(stage)]},
                      observations=observations(run) if stage == 'review' else None)
    return inputs


def dependencies(run, stage, inputs):
    e = run['evidence']
    result = {key+'_sha256':digest(value) for key,value in inputs.items()}
    if e.get('comparison_version')==1:
        from .finite_comparison import validate_snapshot as validate_comparison
        if validate_comparison(run) is None:
            raise ValueError('Frozen comparison inputs required before specialist reservation')
        result['comparison_snapshot_sha256']=e['comparison_snapshot']['sha256']
    if e.get('preference_snapshot_version')==1:
        from .learning import validate_snapshot
        if validate_snapshot(run) is None:
            raise ValueError('Preference snapshot required before specialist reservation')
        result['preference_snapshot_sha256']=e['preference_snapshot']['sha256']
    if stage != 'motif':
        result['choice_origin_sha256'] = digest(e['choice_origin'])
        result['motif_original_sha256'] = digest(e['motif_original_choice'])
    for earlier in ORDER[:ORDER.index(stage)]:
        job = e.get('specialist_jobs', {}).get(earlier)
        if job:
            if 'receipt_sha256' not in job:
                raise ValueError('Incomplete upstream specialist dependency')
            result[earlier+'_receipt_sha256'] = job['receipt_sha256']
    return result


def invoke(stage, run, target, settings, inputs):
    """Single adapter seam; production always uses the reviewed shared transport."""
    if stage == 'motif':
        from .coordinator import request_choice
        return request_choice(inputs['brief'], target.parent, **settings)
    if stage == 'plan':
        from .engines.local_llm import request_plan
        return request_plan(inputs['brief'], inputs['choice'], target.parent, **settings)
    from .engines.specialists import request_specialist
    return request_specialist(stage, inputs['brief'], inputs['choice'], inputs['plan'], target.parent,
                              prior=inputs['prior'], observations=inputs['observations'], **settings)


def _validate_wire(stage, report, settings, inputs, request):
    from .engines.local_llm import choice_schema, plan_schema, response_format
    from .engines.specialists import specialist_schema
    sources = report['source_ids_supplied']
    if stage == 'motif':
        schema, name = choice_schema(sources), 'music_choices'
    else:
        raw_schema = _load_json(_read(ROOT/f'instructions/stages/{stage}.bounded.schema.json'))
        schema = (plan_schema(raw_schema,sources) if stage=='plan' else
                  specialist_schema(stage,inputs['brief']['genre_or_tradition'],raw_schema,sources))
        name = 'music_'+stage
    # Canonical JSON identity distinguishes bool/int and all nested schema fields.
    if digest(request.get('response_format')) != digest(response_format(schema,name)):
        raise ValueError('Specialist actual response format differs from frozen effective schema')
    messages = request.get('messages')
    if type(messages) is not list or len(messages)<2 or messages[0].get('role')!='system' or messages[1].get('role')!='user':
        raise ValueError('Specialist actual wire messages incomplete')
    wire = _load_json(messages[1]['content'])
    if stage=='plan':
        from .engines.local_llm import plan_system
        from .engines.instrumental import compile_score
        if (messages[0].get('content')!=plan_system() or
                digest(wire.get('tool_computed_clock'))!=digest(compile_score(inputs['brief'],inputs['choice'])['clock'])):
            raise ValueError('PLAN actual wire system/computed clock mismatch')
    brief = copy.deepcopy(inputs['brief'])
    if brief.get('schema_version')==2:
        brief.pop('subject_emotional_journey',None)
    if wire.get('locked_brief') != brief:
        raise ValueError('Specialist actual wire locked brief mismatch')
    expected = {}
    if stage != 'motif':expected['prior_choice']=copy.deepcopy(inputs['choice'])
    if stage not in ('motif','plan'):
        expected.update(prior_plan=copy.deepcopy(inputs['plan']),prior_specialists=copy.deepcopy(inputs['prior']),
                        observations=inputs['observations'])
        for omission in report.get('prompt_omissions',[]):
            parts = omission.split('.')
            if parts[-1] not in ('reason','source_ids'):
                raise ValueError('Specialist wire control omission is forbidden')
            if len(parts)==2 and parts[0] in ('prior_choice','prior_plan'):
                expected[parts[0]].pop(parts[-1],None)
            elif len(parts)==3 and parts[0]=='prior_specialists' and parts[1] in expected['prior_specialists']:
                expected['prior_specialists'][parts[1]].pop(parts[-1],None)
            else:
                raise ValueError('Specialist wire omission identity mismatch')
    if any(wire.get(key)!=value for key,value in expected.items()):
        raise ValueError('Specialist actual wire prior inputs mismatch')
    if settings['assisted']:
        if wire.get('reference_data') != _load_json(report['packet']['content']):
            raise ValueError('Specialist wire reference data mismatch')
        if stage != 'motif':
            if (wire.get('stage_instruction') != _read(ROOT/f'instructions/stages/{stage}.md').decode() or
                    wire.get('worked_example') != _load_json(_read(ROOT/f'instructions/examples/{stage}.bounded.json'))):
                raise ValueError('Specialist actual wire teaching bytes mismatch')
    elif any(wire.get(key) is not None for key in ('reference_data','stage_instruction','worked_example')):
        raise ValueError('Unassisted wire contains teaching/reference data')


def _validate_report(stage, report, target, settings, inputs, sources):
    from .engines.instrumental import validate_choice
    from .planning import validate_plan
    from .specialists import validate_specialist
    from .engines.specialists import _packet_sources
    status = {'motif':'VALIDATED_BOUNDED_CHOICES', 'plan':'VALIDATED_BOUNDED_PLAN'}.get(stage,'VALIDATED_BOUNDED_SPECIALIST')
    if type(report) is not dict or report.get('status') != status:
        raise ValueError(stage.upper()+' budget failed/incomplete; retained evidence, no automatic reroll')
    if report.get('stage') != stage or any(report.get(k) != v for k,v in settings.items()):
        raise ValueError(stage.upper()+' receipt stage/settings mismatch')
    if any(report.get(key+'_sha256') != digest(value) for key,value in inputs.items()):
        raise ValueError(stage.upper()+' receipt input identity mismatch')
    instruction = report.get('instruction_sources', [])
    expected = {p:h for p,h in sources.items() if p.startswith('instructions/')}
    if {r['path']:r['sha256'] for r in instruction} != expected:
        raise ValueError('Specialist manual/schema/example identity mismatch')
    packet = report.get('packet')
    ids = []
    if settings['assisted']:
        if type(packet) is not dict:
            raise ValueError('Assisted source packet missing')
        content = _load_json(packet['content'])
        if content['stage'] != stage or content['style'] != inputs['brief']['genre_or_tradition']:
            raise ValueError('Specialist source packet scope mismatch')
        ids = [r['id'] for key in ('studies','references') for r in content[key]]
        consumed = _packet_sources(packet)
        if any(sources.get(row['path']) != row['sha256'] for row in consumed):
            raise ValueError('Consumed specialist source bytes mismatch')
        if stage not in ('motif','plan') and packet.get('consumed_sources') != consumed:
            raise ValueError('Specialist consumed source receipt mismatch')
    elif packet is not None:
        raise ValueError('Unassisted packet provenance mismatch')
    if report.get('source_ids_supplied') != ids or (packet and packet['source_ids'] != ids):
        raise ValueError('Specialist supplied source identity mismatch')
    key = {'motif':'choice', 'plan':'plan'}.get(stage,'decision')
    value = report.get(key)
    if stage == 'motif':
        validator = lambda value: validate_choice(value, allowed_source_ids=ids)
    elif stage == 'plan':
        validator = lambda value: validate_plan(value, allowed_source_ids=ids)
    else:
        validator = lambda value: validate_specialist(stage,value,genre=inputs['brief']['genre_or_tradition'],allowed_source_ids=ids)
    decision = validator(value)
    attempts = report.get('attempts')
    if type(attempts) is not list or not 1 <= len(attempts) <= settings['max_repairs']+1:
        raise ValueError('Incomplete specialist attempt allowance evidence')
    hashes = {}
    expected_attempts={f'attempt-{index}.json' for index in range(1,len(attempts)+1)}
    if {p.name for p in target.parent.glob('attempt-*.json')}!=expected_attempts:
        raise ValueError('Specialist attempt inventory differs from reserved report')
    for index, attempt in enumerate(attempts,1):
        raw = _read(target.parent/f'attempt-{index}.json')
        if _load_json(raw) != attempt or attempt.get('attempt') != index:
            raise ValueError('Specialist attempt evidence changed')
        request = attempt['request']
        if index==1 and len(request.get('messages',[]))!=2:
            raise ValueError('Specialist first request contains unreserved wire messages')
        _validate_wire(stage,report,settings,inputs,request)
        if (request['model'] != settings['model'] or request['seed'] != settings['seed'] or
                request.get('stream') is not False):
            raise ValueError('Specialist actual request settings mismatch')
        hashes[f'attempt-{index}.json'] = hashlib.sha256(raw).hexdigest()
    final = attempts[-1]
    response = _load_json(final['response_raw_utf8'])
    if response != final.get('response') or response.get('model') != settings['model'] or 'error' in final:
        raise ValueError('Specialist actual response evidence mismatch')
    from .engines.local_llm import _parse_object
    actual = validator(_parse_object(response['choices'][0]['message']['content']))
    if digest(actual) != digest(decision):
        raise ValueError('Specialist decision differs from actual response')
    return decision, hashes


def _aliases(run, stage, job, decision, *, completed=False):
    e = run['evidence']
    target = Path(run['_path'])/job['owner']/'model-receipt.json'
    if stage == 'motif':
        expected = {'motif_job':job['owner'], 'motif_settings':job['reservation']['settings'],
                    'motif_receipt_sha256':job['receipt_sha256'], 'motif_original_choice':decision}
    elif stage == 'plan':
        expected = {'plan_job':job['owner'], 'bounded_plan':decision, 'plan_receipt_sha256':job['receipt_sha256'],
                    'plan_origin_choice_sha256':job['reservation']['dependencies']['choice_sha256']}
    elif stage == 'review':
        expected = {'machine_review':decision}
    else:
        current = e.setdefault('specialist_controls',{})
        if completed and stage not in current:
            raise ValueError('Completed specialist decision missing')
        if stage in current and current[stage] != decision:
            raise ValueError('Specialist recorded decision tampering')
        current[stage] = copy.deepcopy(decision)
        expected = {}
    for key,value in expected.items():
        if completed and key not in e:
            raise ValueError('Completed specialist output evidence missing')
        if key in e and e[key] != value:
            raise ValueError(stage.upper()+' recorded output/owner/settings changed')
        e[key] = copy.deepcopy(value)
    return str(target)


def ensure(run, stage, *, completed_only=False):
    """Reserve once, validate/adopt complete receipts, otherwise stay stopped."""
    import os
    if stage not in ORDER:
        raise ValueError('Unknown workflow stage')
    path = Path(run['_path'])
    e = run['evidence']
    completion_fields = {'receipt_sha256','decision_sha256','attempt_sha256'}
    recorded = e.get('specialist_jobs',{}).get(stage,{})
    present = completion_fields.intersection(recorded)
    if present and present!=completion_fields:
        raise ValueError('Completed specialist identity fields missing; no implicit adoption')
    if completed_only and present!=completion_fields:
        raise ValueError('Existing-workflow consumer requires completed jobs; no adoption or inference')
    inputs = inputs_for(run,stage)
    settings = stage_settings(run,stage)
    sources = source_identity(stage,settings['assisted'])
    deps = dependencies(run,stage,inputs)
    jobs = e.setdefault('specialist_jobs',{})
    existing = stage in jobs
    prefix = 'model' if stage=='motif' else 'plan' if stage=='plan' else 'specialist-'+stage
    if not existing:
        owner = prefix+'-'+uuid.uuid4().hex
        reservation = {'schema_version':1, 'stage':stage, 'owner':owner, 'run':str(path),
                       'mode':e['specialist_mode'],
                       'take_index':e.get('take_index',1), 'settings':settings,
                       'attempt_allowance':settings['max_repairs']+1, 'dependencies':deps,
                       'source_identity_sha256':digest(sources)}
        payload = (json.dumps(reservation,sort_keys=True,indent=2)+'\n').encode()
        fd = _open_directory(path/'evidence')
        try:
            _write_at(fd,owner+'-reservation.json',payload)
            os.fsync(fd)
        finally:
            os.close(fd)
        jobs[stage] = {'owner':owner,'reservation':reservation,'reservation_sha256':hashlib.sha256(payload).hexdigest()}
        e.setdefault('specialist_order',[]).append(stage)
        save_run(run)
        e = run['evidence']
        jobs = e['specialist_jobs']
    job = jobs[stage]
    owner = job.get('owner')
    if type(owner) is not str or not re.fullmatch(re.escape(prefix)+r'-[0-9a-f]{32}',owner):
        raise ValueError('Malformed canonical specialist owner')
    reservation = job.get('reservation')
    expected = {'schema_version':1,'stage':stage,'owner':owner,'run':str(path),
                'mode':'native' if stage=='motif' else e['specialist_mode'],
                'take_index':1 if stage=='motif' else e.get('take_index',1), 'settings':settings,
                'attempt_allowance':settings['max_repairs']+1,'dependencies':deps,'source_identity_sha256':digest(sources)}
    raw = _read(path/'evidence'/(owner+'-reservation.json'))
    if (reservation != expected or _load_json(raw) != expected or
            hashlib.sha256(raw).hexdigest() != job.get('reservation_sha256')):
        raise ValueError(stage.upper()+' reservation owner/settings/dependency/source mismatch')
    target = path/owner/'model-receipt.json'
    if not existing:
        try:
            invoke(stage,run,target,settings,inputs)
        except Exception:
            # Retain failed raw bytes as well as the spent reservation. Successful
            # receipt-only interruptions remain eligible for strict adoption.
            if target.is_file():
                raw_failure = _read(target)
                if _load_json(raw_failure).get('status')=='FAILED':
                    job['failure_receipt_sha256']=hashlib.sha256(raw_failure).hexdigest()
                    job['failure_attempt_sha256']={p.name:hashlib.sha256(_read(p)).hexdigest() for p in target.parent.glob('attempt-*.json')}
                    save_run(run)
            raise
    if not target.is_file():
        raise ValueError(stage.upper()+' budget interrupted; no implicit new job or reroll')
    raw = _read(target)
    if 'failure_receipt_sha256' in job:
        if hashlib.sha256(raw).hexdigest()!=job['failure_receipt_sha256']:
            raise ValueError('Failed specialist raw receipt changed; no reroll')
        actual_attempts={p.name:hashlib.sha256(_read(p)).hexdigest() for p in target.parent.glob('attempt-*.json')}
        if actual_attempts!=job['failure_attempt_sha256']:
            raise ValueError('Failed specialist raw attempt inventory changed; no reroll')
        raise ValueError(stage.upper()+' budget exhausted; retained failed receipt, no reroll')
    if 'receipt_sha256' in job and hashlib.sha256(raw).hexdigest() != job['receipt_sha256']:
        raise ValueError(stage.upper()+' receipt changed after validation')
    report = _load_json(raw)
    decision, attempts = _validate_report(stage,report,target,settings,inputs,sources)
    complete = {'receipt_sha256':hashlib.sha256(raw).hexdigest(),'decision_sha256':digest(decision),
                'attempt_sha256':attempts}
    for key,value in complete.items():
        if key in job and job[key] != value:
            raise ValueError('Specialist output/raw attempt hash mismatch')
    already = 'receipt_sha256' in job
    job.update(complete)
    _aliases(run,stage,job,decision,completed=already)
    if not already:
        save_run(run)
    return report


def validate_existing(run, *, require_completed=False):
    e = run['evidence']
    marker = e.get('specialist_workflow_version')
    if marker is None:
        if any(key in e for key in ('specialist_jobs','specialist_mode','workflow_settings')):
            raise ValueError('Specialist workflow marker missing from recorded workflow')
        return  # Historical runs do not acquire specialist validation or inference.
    if (type(marker) is not int or marker!=1 or run['brief']['instrumental_vs_sung']!='instrumental' or
            run['brief']['genre_or_tradition'] not in {'folk','orchestral','jazz','electronic'}):
        raise ValueError('Unsupported specialist workflow version or route')
    if e.get('specialist_mode') not in {'native','native_revision_explicit_choice','supplied_offline_bypass_native_qualification'}:
        raise ValueError('Invalid recorded specialist mode')
    jobs = e.get('specialist_jobs',{})
    if type(jobs) is not dict or any(s not in ORDER for s in jobs):
        raise ValueError('Malformed specialist job inventory')
    if e['specialist_mode']=='supplied_offline_bypass_native_qualification' and jobs:
        raise ValueError('Supplied mode cannot erase reserved model jobs')
    if e.get('specialist_order',[]) != [s for s in ORDER if s in jobs]:
        raise ValueError('Specialist actual stage order changed')
    # An orphaned reservation is spent, never authority to allocate another UUID.
    owners = {job['owner'] for job in jobs.values()}
    for take in e.get('prior_takes',[]):
        owners.update(job['owner'] for job in take.get('specialist_jobs',{}).values())
    actual = {p.name.removesuffix('-reservation.json') for p in (Path(run['_path'])/'evidence').glob('*-reservation.json')}
    if owners != actual:
        raise ValueError('Specialist reservation inventory missing or orphaned')
    for stage in ORDER:
        if stage in jobs:
            ensure(run,stage,completed_only=require_completed)
    e = run['evidence']
    expected_controls = {s for s in ('harmony','arrangement','performance') if s in jobs and 'receipt_sha256' in jobs[s]}
    if set(e.get('specialist_controls',{})) != expected_controls:
        raise ValueError('Specialist effective control inventory changed')
    if e['specialist_mode']!='supplied_offline_bypass_native_qualification':
        if run['state'] in {'RENDER','TECHNICAL_REVIEW','AUDITION_PENDING','DELIVERED','CLEANED'} and not all(s in jobs and 'receipt_sha256' in jobs[s] for s in ORDER[:5]):
            raise ValueError('Required pre-render specialist jobs incomplete')
        if run['state'] in {'AUDITION_PENDING','DELIVERED','CLEANED'} and ('review' not in jobs or 'machine_checklist' not in e):
            raise ValueError('Completed take machine review/checklist missing')
    if 'machine_checklist' in e and e['machine_checklist'] != review_checklist(run):
        raise ValueError('Machine review checklist changed; not approval')


def observations(run):
    """Bounded real verified score/audio facts, no file contents/paths on the wire."""
    from .coordinator import _load_receipt, verify_render
    from .engines.instrumental import compile_score
    path = Path(run['_path'])
    receipt = _load_receipt(path,run)
    verified_audio = verify_render(receipt,run['brief'],path)
    expected_path = path/run['evidence']['active_job']/'score.json'
    if receipt.get('score') != str(expected_path):
        raise ValueError('Review score is not canonical and run-owned')
    raw = _read(expected_path)
    score = _load_json(raw)
    expected = compile_score(run['brief'],run['evidence']['choice'],plan=run['evidence']['bounded_plan'],
                             controls=run['evidence']['specialist_controls'],
                             orchestration=run['evidence'].get('orchestration_version')==1)
    if score != expected:
        raise ValueError('Rendered score differs from validated specialist inputs')
    return {'independently_verified':True,'audio_sha256':verified_audio['sha256'],
            'score_sha256':hashlib.sha256(raw).hexdigest(),'engine_receipt_sha256':run['evidence']['engine_receipt_sha256'],
            'duration_seconds':verified_audio['duration'],'sample_rate':verified_audio['sample_rate'],
            'channels':verified_audio['channels'],'decoded':verified_audio['decoded'],'bars':score['clock']['bars'],
            'tempo':score['clock']['tempo'][0][1], 'sections':[s['id'] for s in score['sections']],
            'track_count':len(score['tracks']),'note_count':sum(len(t['notes']) for t in score['tracks']),
            'human_listening_performed':False}


def review_checklist(run):
    decision = run['evidence']['machine_review']
    return [{'focus':focus, 'status':'REQUIRES_HUMAN_LISTENING', 'recommendation':decision['recommendation']}
            for focus in decision['focus']]
