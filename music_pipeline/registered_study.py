"""Recomputed finite registered studies, with separate digital-edition rights."""
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
import re
import xml.etree.ElementTree as ET

from .source_data import decode, digest, identifier, json_bytes, read_json, relative_material, stable_read
from .study import finite_observation, read_musicxml

REVISION = '2614b0b2958dd1ce3f52e172a43e5f4d0e29570f'
PINS = {
    'sq7577795': ('1cbb69fc40e09df35012065ae07c28dc010486893f3ca4518aac3b64baaab317',
                  'f5fdc8cb223cdefe4df6e3a1adb4e41a59408bf3e71133eafb6f41d5258bd37f'),
    'sq7648382': ('385c2488d0b64b7688f32940cc892ef97c9ea811576d5b52da037535d0106414',
                  '488f8496b57e70f43ba4357e4c2e04f7a2d9e7a119b0b8807230c559e1c2b2d7'),
}
DERIVATION_PINS = {
    'sq7577795': ('ce0392c13ff2fa677ab529e22f7e0d5449cf439801c208794e284b961d7c5e93',
                  'a4e8edad48520614dcf8c63cd86b67a77d84ef2b0590a2e4755fb5109fe174cc'),
    'sq7648382': ('e67a0c22eafa86787aecb3d88bee4fc4227c62da3ebed39f782f1163948b68f4',
                  '66960c4681de725575156ee2892ec3accaa1deb9e00d57e90c1590c40ec254d3'),
}
NOTICE_PINS = {'README.md':'34943a749e2db72928e3982a7667f4ba1401a600f879759aedcc9a4f0954cb17',
               'LICENSE.txt':'a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499'}


def registry_cards(directory, registry):
    """Exact bounded inventory: absent/extra/changed study cards are errors."""
    import os
    from .delivery import _open_directory
    value=read_json(registry)
    if (type(value) is not dict or set(value)!={'schema_version','studies'} or
            type(value['schema_version']) is not int or value['schema_version']!=1 or
            type(value['studies']) is not list or len(value['studies'])>128):
        raise ValueError('Invalid finite study registry')
    expected={}
    for row in value['studies']:
        if type(row) is not dict or set(row)!={'id','sha256'}:raise ValueError('Invalid study registry entry')
        ident=identifier(row['id'])
        if ident+'.json' in expected or type(row['sha256']) is not str or not re.fullmatch('[a-f0-9]{64}',row['sha256']):
            raise ValueError('Duplicate/invalid study registry identity')
        expected[ident+'.json']=row['sha256']
    fd=_open_directory(Path(directory).absolute())
    try:names={name for name in os.listdir(fd) if name.endswith('.json')}
    finally:os.close(fd)
    if names!=set(expected):raise ValueError('Missing or extra registered study card')
    cards={}
    for name,checksum in expected.items():
        raw=stable_read(Path(directory)/name,65536)
        if digest(raw)!=checksum:raise ValueError('Registered study card hash changed')
        cards[Path(name).stem]=raw
    return cards


def study_facts(observation):
    return [f"Opening {observation['measures_per_part']} measures per part; pitched document-order events: " +
            ', '.join(str(n) for n in observation['pitched_events_per_part']) + '.',
            'Pitch spans by part: '+', '.join(str(p['pitch_span']) for p in observation['parts'])+'.']


def verify_study(data, study_id, root, *, inventory=None):
    from .knowledge import STAGES, load_inventory
    identifier(study_id)
    if type(data) is not dict or data.get('id')!=study_id or type(data.get('schema_version')) is not int or data['schema_version'] not in (1,2):
        raise ValueError('Invalid study identity/version')
    fields={'schema_version','id','stage','styles','source','rights','evidence_kind','observation','facts',
            'mechanism','uncertainty','original_exercise','context_exceptions','confidence','trusted_instructions'}
    if set(data)!=fields or data['trusted_instructions'] is not False or data['evidence_kind']!='SCORE_DERIVED_NOT_AUDIO':
        raise ValueError('Invalid study shape/trust boundary')
    if inventory is None:
        inventory = load_inventory()
    for key, choices in [('stage',STAGES),('styles',set(inventory['styles']))]:
        values=data[key]
        if type(values) is not list or not values or any(type(v) is not str or v not in choices for v in values) or len(set(values))!=len(values):
            raise ValueError('Invalid registered study applicability')
    for key in ('facts','context_exceptions'):
        if type(data[key]) is not list or not 1<=len(data[key])<=16 or any(type(v) is not str or not v.strip() for v in data[key]):
            raise ValueError('Invalid study text list')
    for key in ('mechanism','uncertainty','original_exercise','confidence'):
        if type(data[key]) is not str or not data[key].strip():raise ValueError('Invalid study text')
    rights=data['rights']
    if type(rights) is not dict or set(rights)!={'digital_edition','composition','performance','recording','attribution','modifications'} or any(type(v) is not str or not v.strip() for v in rights.values()):
        raise ValueError('Invalid layered study rights')
    source=data['source']
    expected={'title','composer','url','revision','local_path','sha256','passage'}
    if data['schema_version']==2:expected.add('lineage_sha256')
    if type(source) is not dict or set(source)!=expected or any(type(v) is not str or not v for v in source.values()):
        raise ValueError('Invalid source metadata shape')
    rel=relative_material(source['local_path'])
    if source['revision']!=REVISION or not source['url'].startswith('https://raw.githubusercontent.com/OpenScore/StringQuartets/'+REVISION+'/scores/'):
        raise ValueError('Invalid exact upstream revision/URL')
    raw=stable_read(Path(root)/rel,10_000_000)
    if digest(raw)!=source['sha256']:raise ValueError('Study material hash changed')
    if data['schema_version']==2:
        lineage_path=(Path(root)/rel).with_suffix('.json')
        lineage_raw=stable_read(lineage_path,65536)
        if digest(lineage_raw)!=source['lineage_sha256']:raise ValueError('Source lineage hash changed')
        lineage=decode(lineage_raw)
        if type(lineage) is not dict or set(lineage)!={'source','raw_musicxml_sha256','normalized_sha256','excerpt_sha256','measures_per_part','transformation','notices'}:
            raise ValueError('Invalid source lineage')
        record=lineage['source']
        record_fields={'file','bytes','sha256','upstream_path','git_blob_sha1','url','xml_root','format_version'}
        if type(record) is not dict or set(record)!=record_fields or type(record['file']) is not str:
            raise ValueError('Invalid source acquisition identity')
        key=Path(record['file']).stem
        if (key not in PINS or record['file']!=key+'.mscx' or record['sha256']!=PINS[key][0] or
                lineage['normalized_sha256']!=PINS[key][1] or lineage['excerpt_sha256']!=digest(raw) or
                lineage['raw_musicxml_sha256']!=DERIVATION_PINS[key][0] or digest(raw)!=DERIVATION_PINS[key][1]):
            raise ValueError('Contradictory acquired source pins')
        if (type(record['bytes']) is not int or not 1<=record['bytes']<=10_000_000 or
                type(record['git_blob_sha1']) is not str or not re.fullmatch('[a-f0-9]{40}',record['git_blob_sha1']) or
                record['xml_root']!='museScore' or record['format_version']!='3.02'):
            raise ValueError('Invalid acquisition metadata')
        if record['url']!=source['url'] or unquote(source['url'].split('/'+REVISION+'/',1)[1])!=record['upstream_path']:
            raise ValueError('Contradictory upstream source identity')
        if type(lineage['measures_per_part']) is not int or lineage['measures_per_part']!=16 or type(lineage['transformation']) is not str or not lineage['transformation']:
            raise ValueError('Invalid finite scope/transformation')
        if type(lineage['notices']) is not list or len(lineage['notices'])!=2:
            raise ValueError('Incomplete source notices')
        for notice in lineage['notices']:
            if type(notice) is not dict or set(notice)!={'file','sha256'} or type(notice['file']) is not str or notice['file'] not in NOTICE_PINS:
                raise ValueError('Invalid source notice identity')
            if notice['sha256']!=NOTICE_PINS[notice['file']] or digest(stable_read(lineage_path.parent/notice['file'],16384))!=notice['sha256']:
                raise ValueError('Source notice changed')
        if len({r['file'] for r in lineage['notices']})!=2:raise ValueError('Duplicate source notices')
        observation=finite_observation(raw,measures=16)
        if source['title']!=observation['title'] or source['composer']!='; '.join(observation['composers']):
            raise ValueError('Source work identity contradicts exact material')
        expected_rights={'digital_edition':'OpenScore CC0 declaration; complete README.md/LICENSE.txt beside material.',
            'composition':'Historical composition; no worldwide composition/arrangement clearance.',
            'performance':'None acquired.','recording':'None acquired.',
            'attribution':'OpenScore String Quartets; '+'; '.join(n.text or '' for n in ET.fromstring(raw).findall('identification/creator')),
            'modifications':'DOCTYPE normalization then 16-measure/part excerpt; full hash lineage in adjacent JSON.'}
        if rights!=expected_rights:raise ValueError('Rights/attribution contradict exact registered material')
        if json_bytes(data['observation'])!=json_bytes(observation) or data['facts']!=study_facts(observation):
            raise ValueError('Derived study observations/facts changed')
    else:
        observation=read_musicxml(raw,measures=8)
        notes=[n for n in observation['parts'][0]['notes'] if n['voice']=='1']
        intervals=[b['pitch']-a['pitch'] for a,b in zip(notes,notes[1:])]
        repeated=Counter(tuple(intervals[i:i+3]) for i in range(len(intervals)-2)).most_common(5)
        expected_observation={'title':observation['title'],'composers':observation['composers'],
            'measure_scope':[p['measures'] for p in observation['parts']], 'parts':len(observation['parts']),
            'pitched_events_per_part':[len(p['notes']) for p in observation['parts']],
            'first_part_voice1_events':len(notes),
            'repeated_three_interval_patterns':[{'intervals':list(v),'count':n} for v,n in repeated],
            'source_normalized_sha256':digest(raw),
            'limitations':observation['limitations']+['Intervals are successive notated pitched notes, not verified perceptual motifs; rests are not represented in this interval statistic.']}
        if json_bytes(data['observation'])!=json_bytes(expected_observation):raise ValueError('Legacy study observation changed')
    return data
