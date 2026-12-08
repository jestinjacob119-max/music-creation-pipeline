"""Exact-take lyric adjudication. ASR and declared review never authenticate a listener."""
import copy
import hashlib
import re
from typing import Any

def validate_review(packet, event):
    """Validate a declared listener's exact-take report, never self-certify release."""
    required = {'source','reviewer','audio_sha256','lyrics_sha256','take_index',
                'heard_full_audio','phrasing_pass','ending_pass','vocal_type_match','judgments'}
    if not isinstance(event, dict) or set(event) != required:
        raise ValueError('Explicit bounded listening-declaration fields are required')
    if (event['source'] != 'human' or not isinstance(event['reviewer'], str)
            or not 1 <= len(event['reviewer'].strip()) <= 200):
        raise ValueError('An attributable human declaration is required, never a model/test judgment')
    if (type(event['take_index']) is not int
            or any(event[key] != packet[key] for key in ('audio_sha256','lyrics_sha256','take_index'))):
        raise ValueError('Listening declaration is stale or belongs to another exact take')
    for key in ('heard_full_audio','phrasing_pass','ending_pass','vocal_type_match'):
        if type(event[key]) is not bool:
            raise ValueError('Listening checks must be explicit booleans')
    rows = event['judgments']
    expected = {row['line_id']: row['expected'] for row in packet['lines']}
    if not isinstance(rows, list) or len(rows) > len(expected):
        raise ValueError('Judgments must be a bounded list of actual lyric lines')
    seen = set()
    problems = False
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'line_id','heard_text','verdict'}:
            raise ValueError('A line judgment requires line_id, heard_text and verdict')
        identifier = row['line_id']
        if type(identifier) is not int or identifier not in expected or identifier in seen:
            raise ValueError('Unknown or repeated lyric line')
        seen.add(identifier)
        heard = row['heard_text']
        if not isinstance(heard, str) or len(heard) > 2000:
            raise ValueError('Heard words must be bounded text')
        if not isinstance(row['verdict'],str) or row['verdict'] not in {'match','asr_error','singing_error','uncertain'}:
            raise ValueError('Unknown listening verdict')
        if row['verdict'] in {'match','asr_error'}:
            heard_words = re.findall(r"\w+(?:'\w+)?", heard.casefold().replace('’', "'"))
            reference_words = re.findall(r"\w+(?:'\w+)?", expected[identifier].casefold().replace('’', "'"))
            if heard_words != reference_words:
                raise ValueError('A match/ASR-error declaration must contain all expected words')
        else:
            problems = True
    complete = bool(expected) and seen == set(expected) and event['heard_full_audio']
    status = ('REVIEW_INCOMPLETE' if not complete else
              'LYRIC_PROBLEMS_REPORTED' if problems else 'LYRICS_CONFIRMED_BY_DECLARED_LISTENER')
    result = copy.deepcopy(packet)
    result.update(status=status, reviewer=event['reviewer'].strip(), reviewed_lines=len(seen),
                  listener_identity_authenticated=False, declaration=copy.deepcopy(event),
                  lyrics_confirmed=complete and not problems,
                  pilot_listening_pass=(complete and not problems
                      and packet.get('requested_vocal_type') in {'male','female'}
                      and all(event[key] for key in ('phrasing_pass','ending_pass','vocal_type_match'))))
    return result

from pathlib import Path
import json
import os
import uuid


def require_lyric_review(run,*,allow_delivered=False):
    """Recheck saved listening evidence for a new sung release, not its status label."""
    from .versions import _read
    pointer = run['evidence'].get('listening_review')
    if not isinstance(pointer, dict) or set(pointer) != {'path','sha256'}:
        raise ValueError('New sung release requires exact-take lyric listening evidence')
    if not isinstance(pointer['path'],str):
        raise ValueError('Invalid lyric listening evidence path')
    target = Path(pointer['path'])
    root = Path(run['_path'])
    if target.parent != root/'evidence' or not re.fullmatch(r'listening-[0-9a-f]{32}\.json',target.name):
        raise ValueError('Lyric listening evidence must be canonical and run-owned')
    raw = _read(target)
    if hashlib.sha256(raw).hexdigest() != pointer['sha256']:
        raise ValueError('Lyric listening evidence changed')
    saved = json.loads(raw)
    _, packet = _verified_packet(root,allow_delivered=allow_delivered)
    result = validate_review(packet,saved.get('declaration'))
    if result['status'] != 'LYRICS_CONFIRMED_BY_DECLARED_LISTENER' or not result['pilot_listening_pass']:
        raise ValueError('Full lyric, voice, phrasing and ending listening checks remain unresolved')
    return True


def _verified_packet(path,*,allow_delivered=False):
    from .state import load_run
    from .coordinator import _verify_preview, _load_receipt, verify_render, _validate_runtime
    run = load_run(path)
    _validate_runtime(run)
    if run['evidence'].get('specialist_workflow_version')==1:
        from .specialist_workflow import validate_existing
        validate_existing(run)
    if run['state'] != 'AUDITION_PENDING' and not (allow_delivered is True and run['state'] in {'DELIVERED','CLEANED'}):
        raise ValueError('Listening review requires the exact audition-pending take')
    packet_run = run
    expected = run['evidence'].get('preview_files')
    if not expected:
        if run['brief'].get('schema_version',1) != 1:
            raise ValueError('Current take has no retained package-integrity evidence')
        from .versions import _read
        manifest_path = Path(__file__).resolve().parents[1]/'docs/final-manifest.json'
        manifest = json.loads(_read(manifest_path))
        matches = [row for row in manifest.get('packages',[])
                   if row.get('package') == str(path/'preview')]
        if len(matches) != 1 or not isinstance(matches[0].get('files'),dict):
            raise ValueError('Legacy listening needs exact retained qualification hashes')
        expected = matches[0]['files']
        packet_run = copy.deepcopy(run)
        packet_run['evidence']['preview_files'] = expected
    _verify_preview(path,expected,take_index=run['evidence'].get('take_index',1))
    receipt = _load_receipt(path, run)
    verified_audio = verify_render(receipt, run['brief'], path)
    if expected.get('music.wav') != verified_audio['sha256']:
        raise ValueError('Listening preview audio differs from the verified engine take')
    packet = _packet(packet_run,receipt)
    packet['integrity_basis'] = ('CURRENT_RUN_PACKAGE_HASHES' if 'preview_files' in run['evidence']
                                 else 'RETAINED_QUALIFICATION_MANIFEST')
    return run, packet


def prepare_review(run_path, output):
    """Publish one exclusive run-bound review packet without altering music."""
    from .coordinator import _owned, _mkdir, _lease
    from .delivery import (_open_directory, _write_at, _publish_exclusive_dir,
                           _DIRECTORY_FLAGS, _assert_bindings)
    path, target = _owned(run_path), _owned(output)
    with _lease(path):
        _, packet = _verified_packet(path)
        template = {key:packet[key] for key in ('audio_sha256','lyrics_sha256','take_index')}
        template.update(source=None,reviewer=None,heard_full_audio=False,
                        phrasing_pass=False,ending_pass=False,vocal_type_match=False,judgments=[])
        payloads = {'packet.json':json.dumps(packet,indent=2,ensure_ascii=False).encode(),
                    'review-template.json':json.dumps(template,indent=2).encode(),
                    'Lyrics.txt':packet['lyrics'].encode('utf-8'),
                    'README.md':('Listening review, not release approval.\n\nAudio: '+packet['audio_path']+
                        '\nCompare every numbered lyric line in packet.json through actual listening. '+
                        'Copy review-template.json to a separate file; declare the real reviewer and only heard judgments. '+
                        'Allowed verdicts: match, asr_error, singing_error, uncertain. '+
                        'Do not fill the template using ASR or model guesses. Raw ASR stays unchanged.\n').encode('utf-8')}
        _mkdir(target.parent)
        parent = _open_directory(target.parent)
        name = '.listening-stage-'+uuid.uuid4().hex
        directory = None
        created, published, files = False, False, []
        try:
            os.mkdir(name,0o700,dir_fd=parent);created=True
            directory=os.open(name,_DIRECTORY_FLAGS,dir_fd=parent)
            for filename,payload in payloads.items():
                files.append(filename);_write_at(directory,filename,payload)
            os.fsync(directory)
            _assert_bindings(target.parent,parent,parent,(target.name,))
            _publish_exclusive_dir(parent,name,parent,target.name)
            published=True;os.fsync(parent)
        finally:
            if directory is not None:
                if not published:
                    for filename in files:
                        try:os.unlink(filename,dir_fd=directory)
                        except FileNotFoundError:pass
                os.close(directory)
            if created and not published:os.rmdir(name,dir_fd=parent)
            os.close(parent)
    return {'status':packet['status'],'packet_path':str(target/'packet.json'),
            'audio_sha256':packet['audio_sha256'],'audition_approved':False}


def record_review(run_path, event):
    """Persist an exact-take operator declaration; this never delivers the piece."""
    from .coordinator import _owned, _lease
    from .delivery import _open_directory, _write_at
    from .state import save_run
    path = _owned(run_path)
    with _lease(path):
        run, packet = _verified_packet(path)
        result = validate_review(packet,event)
        filename = 'listening-'+uuid.uuid4().hex+'.json'
        target = path/'evidence'/filename
        result['record_path'] = str(target)
        payload = (json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8')
        directory = _open_directory(target.parent)
        try:
            _write_at(directory,filename,payload);os.fsync(directory)
        finally:os.close(directory)
        run['evidence']['listening_review'] = {'path':str(target),
            'sha256':hashlib.sha256(payload).hexdigest()}
        save_run(run)
        return result



def _packet(run, receipt):
    """Assemble data only; prepare_review independently verifies the actual files."""
    evidence = run['evidence']
    lyrics = evidence.get('lyrics', receipt.get('lyrics', ''))
    if 'lyrics' in receipt and lyrics != receipt['lyrics']:
        raise ValueError('Expected lyrics differ from the frozen rendered lyrics; request a real revision')
    lines: list[dict[str, Any]] = []
    for line in lyrics.splitlines():
        text = re.sub(r'\[[^\]]*\]', '', line).strip()
        if text:
            lines.append({'line_id': len(lines)+1, 'expected': text, 'status': 'UNREVIEWED'})
    from .coordinator import _preview_name
    return {'schema_version': 1, 'run': run['_path'],
            'take_index': evidence.get('take_index', 1),
            'audio_path': str(Path(run['_path'])/_preview_name(evidence.get('take_index', 1))/'music.wav'),
            'audio_sha256': evidence['preview_files']['music.wav'],
            'lyrics': lyrics, 'lyrics_sha256': hashlib.sha256(lyrics.encode('utf-8')).hexdigest(),
            'requested_vocal_type': run['brief'].get('vocal_type'),
            'raw_asr': copy.deepcopy(receipt.get('asr')),
            'lines': lines, 'status': 'AWAITING_HUMAN_LISTENING',
            'machine_review': copy.deepcopy(evidence.get('machine_review')),
            'machine_checklist': copy.deepcopy(evidence.get('machine_checklist', [])),
            'reviewer': None, 'audition_approved': False,
            'notes': 'Raw transcription errors remain unchanged. Stable omissions are suspicion, not acoustic truth. No listener has approved this packet.'}
