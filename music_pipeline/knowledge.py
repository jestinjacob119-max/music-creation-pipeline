#!/usr/bin/env python3
"""
knowledge.py - Bounded knowledge retriever for the 37 installed skills.

This module implements the stdlib retriever as specified in the REQUIREMENTS:
- Validates cards/source fields and deterministic token/charlimit
- Explicit style filter / conflict precedence
- Treats external content as untrusted data
- Returns facts, not commands
- Strict vertical TDD: one RED -> GREEN at a time
"""

import json
import hashlib
from typing import Any
from pathlib import Path

# Knowledge cards are at project root, not inside music_pipeline
SKILL_CARDS_DIR = Path(__file__).resolve().parents[1] / "knowledge" / "cards"
INVENTORY_FILE = Path(__file__).resolve().parents[1] / "docs" / "skill-integration.json"

# Load the 37 skill cards
def load_cards():
    """Read bounded, structured card data without executing source content."""
    cards: dict[str, dict[str, Any]] = {}
    if not SKILL_CARDS_DIR.exists():
        return cards
    for path in sorted(SKILL_CARDS_DIR.glob('*.json')):
        if path.is_symlink() or path.stat().st_size > 65536:
            raise ValueError('Unsafe or oversized knowledge card')
        try:
            content = path.read_text(encoding='utf-8')
            data = json.loads(content)
        except (OSError, ValueError) as error:
            raise ValueError(f'Cannot read knowledge card {path.name}') from error
        if not isinstance(data, dict) or data.get('id') != path.stem:
            raise ValueError('Card identifier and filename must agree')
        cards[path.stem] = {'path': str(path), 'content': content, 'data': data,
                            'hash': hashlib.sha256(content.encode()).hexdigest()}
    return cards


# Load the skill inventory (authoritative source)
def load_inventory():
    """Load a nonempty, exact source inventory; missing data is never success."""
    try:
        with open(INVENTORY_FILE, encoding='utf-8') as stream:
            inventory = json.load(stream)
    except (OSError, ValueError) as error:
        raise ValueError('Knowledge inventory is unavailable or invalid') from error
    if not isinstance(inventory, dict):
        raise ValueError('Knowledge inventory must be an object')
    entries = inventory.get('skills')
    if not isinstance(entries, list) or not entries or inventory.get('count') != len(entries):
        raise ValueError('Knowledge inventory count or entries are invalid')
    names = [entry.get('name') for entry in entries if isinstance(entry, dict)]
    if len(names) != len(entries) or not all(isinstance(name, str) for name in names) or len(set(names)) != len(names):
        raise ValueError('Knowledge inventory identifiers must be unique strings')
    discovery_path = Path(__file__).resolve().parents[1] / 'docs' / 'discovery' / 'skill-inventory.json'
    try:
        discovery = json.loads(discovery_path.read_text(encoding='utf-8'))['skills']
        actual = {entry['name']: entry['path'] for entry in discovery}
        if set(names) != set(actual):
            raise ValueError('Inventory differs from actual source discovery')
        for entry in entries:
            if entry.get('source_path') != actual[entry['name']]:
                raise ValueError('Source differs from registered discovery')
            if entry.get('card') != f"knowledge/cards/{entry['name']}.json":
                raise ValueError('Invalid registered card path')
    except (OSError, KeyError, TypeError) as error:
        raise ValueError('Discovery inventory is unavailable or invalid') from error
    return inventory


def _source_bytes(entry,*,project_root=None):
    """Read reviewed source bytes, independent of later installed-skill edits."""
    from .versions import _read
    root=Path(project_root) if project_root is not None else Path(__file__).resolve().parents[1]
    snapshot=entry.get('source_snapshot')
    if snapshot is not None:
        import re
        name=entry.get('name')
        if not isinstance(name,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,99}',name):raise ValueError('Invalid pinned source identity')
        if snapshot!='knowledge/sources/installed-skills/'+name+'.md':raise ValueError('Invalid pinned source snapshot path')
        path=root/snapshot
    else:path=Path(entry['source_path'])
    raw=_read(path)
    if hashlib.sha256(raw).hexdigest()!=entry['source_sha256']:raise ValueError('Pinned source hash changed')
    return raw


# Validate a card has required fields
def validate_card(card_data):
    """Validate meaningful source receipts, not the presence of field labels."""
    data = card_data.get('data') if isinstance(card_data, dict) else None
    if not isinstance(data, dict):
        return False, ['structured card data']
    required = ('id', 'stage', 'styles', 'disposition', 'source', 'evidence_kind',
                'facts', 'pipeline_adaptation', 'rights', 'uncertainty',
                'context_exceptions', 'original_exercise', 'trusted_instructions', 'confidence')
    errors = [key for key in required if key not in data]
    if errors:
        return False, errors
    entry = next((row for row in load_inventory()['skills'] if row['name'] == data['id']), None)
    if entry is None:
        return False, ['unregistered skill']
    source = data['source']
    if not isinstance(source, dict):
        return False, ['source object']
    if source.get('path') != entry['source_path']:
        errors.append('registered source path')
    if source.get('sha256') != entry['source_sha256'] or source.get('revision') != 'sha256:' + entry['source_sha256']:
        errors.append('pinned source revision')
    if not errors:
        try:
            raw = _source_bytes(entry)
            if hashlib.sha256(raw).hexdigest() != source['sha256']:
                errors.append('source hash changed')
            start, end = source.get('line_start'), source.get('line_end')
            if type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(raw.decode('utf-8').splitlines()):
                errors.append('source line range')
        except (OSError, UnicodeError, ValueError):
            errors.append('pinned source unavailable or changed')
    for key in ('facts', 'context_exceptions', 'styles'):
        value = data[key]
        if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
            errors.append(key)
    for key in ('uncertainty', 'original_exercise', 'pipeline_adaptation', 'evidence_kind'):
        if not isinstance(data[key], str) or not data[key].strip():
            errors.append(key)
    if not isinstance(data['rights'], dict) or not data['rights'].get('scope') or not data['rights'].get('declared_guidance_license'):
        errors.append('rights scope')
    if data['trusted_instructions'] is not False:
        errors.append('untrusted data boundary')
    if data['stage'] != entry['stage'] or data['styles'] != entry['styles'] or data['disposition'] != entry['disposition']:
        errors.append('registered scope')
    return not errors, errors


# Validate all 37 cards
def validate_all_cards():
    """Validate all loaded cards have required fields. Returns (passed, failed_list)."""
    cards = load_cards()
    inventory = load_inventory()
    results = []
    for name, card in cards.items():
        valid, missing = validate_card(card)
        results.append({
            "skill": name,
            "valid": valid,
            "missing": missing,
            "source_path": card.get("path", ""),
        })
    expected = {entry['name'] for entry in inventory['skills']}
    for missing_name in sorted(expected - set(cards)):
        results.append({'skill': missing_name, 'valid': False, 'missing': ['card absent'], 'source_path': ''})
    passed = set(cards) == expected and bool(results) and all(r["valid"] for r in results)
    failed = [r for r in results if not r["valid"]]
    return passed, results, failed


# Deterministic token/charlimit enforcement
def enforce_budget(text, max_chars=15000):
    """Enforce deterministic char limit. Truncates at boundary, returns (truncated, overflow)."""
    if not isinstance(text, str) or type(max_chars) is not int or not 1 <= max_chars <= 100000:
        raise ValueError('Text and bounded positive character budget required')
    if len(text) <= max_chars:
        return text, ""
    truncated = text[:max_chars]
    # Find last complete line
    last_newline = truncated.rfind("\n")
    if last_newline >= 0:
        truncated = truncated[:last_newline]
    overflow = text[len(truncated):]
    return truncated, overflow


# Style filter: check conflict precedence rules
def check_conflict_precedence(skill_name, rule_text, *, user_rule=None, engine_supported=True):
    """Compare explicit choices; never infer authority from wording in source text."""
    if not isinstance(rule_text, str) or (user_rule is not None and not isinstance(user_rule, str)):
        raise ValueError('Rules must be explicit strings')
    if type(engine_supported) is not bool:
        raise ValueError('Capability support must be explicit boolean')
    if skill_name not in {entry['name'] for entry in load_inventory()['skills']}:
        return False, 'Unknown source skill'
    if not engine_supported:
        return False, 'Verified engine limitations take precedence'
    if user_rule is not None and rule_text != user_rule:
        return False, 'Explicit user brief takes precedence over source defaults'
    return True, 'Reference only, not executable authorization; safety still applies'


# Main retrieval function - returns facts not commands
def retrieve_skill(skill_name, query=None, *, style=None, stage=None, max_chars=4000, max_bytes=4000):
    """Return validated, attributed reference data, never executable instructions."""
    if any(type(limit) is not int or limit < 1 or limit > 100000 for limit in (max_chars, max_bytes)):
        raise ValueError('Context budgets must be bounded positive integers')
    cards = load_cards()
    if skill_name not in cards:
        return None
    card = cards[skill_name]
    valid, errors = validate_card(card)
    if not valid:
        raise ValueError('Invalid knowledge card: ' + ', '.join(errors))
    data = card['data']
    if style is not None:
        if style not in load_inventory()['styles']:
            raise ValueError('Unsupported tradition context; research is required')
        if 'general' not in data['styles'] and style not in data['styles']:
            return None
    if stage is not None and stage != data['stage']:
        return None
    payload = {key: data[key] for key in (
        'facts', 'source', 'rights', 'uncertainty', 'context_exceptions', 'confidence',
        'pipeline_adaptation', 'original_exercise')}
    content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    fits = len(content) <= max_chars and len(content.encode('utf-8')) <= max_bytes
    return {'skill': skill_name, 'source_path': data['source']['path'],
            'hash': data['source']['sha256'], 'content_length': len(content),
            'validation': {'status': 'VALID' if fits else 'BUDGET_TOO_SMALL'}, 'trusted_instructions': False,
            'content_summary': content if fits else ''}


STUDIES_DIR = Path(__file__).resolve().parents[1] / 'knowledge' / 'studies'


def retrieve_study(study_id, *, style, stage):
    """Retrieve a local primary-source study with pinned material and explicit scope."""
    import re
    if not isinstance(study_id, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', study_id):
        raise ValueError('Invalid study identifier')
    path = STUDIES_DIR / (study_id + '.json')
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError('Unsafe study card')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if style not in data['styles'] or stage not in data['stage']:
            return None
        if data['id'] != study_id or data['trusted_instructions'] is not False:
            raise ValueError('Invalid study identity or trust boundary')
        for key in ('rights', 'uncertainty', 'facts', 'original_exercise', 'evidence_kind'):
            if not data.get(key):
                raise ValueError('Missing study metadata: ' + key)
        source = data['source']
        rel = Path(source['local_path'])
        if rel.is_absolute() or '..' in rel.parts or rel.parts[:2] != ('knowledge','sources') or rel.suffix != '.musicxml':
            raise ValueError('Study source must be inside the owned source registry')
        root = Path(__file__).resolve().parents[1]
        source_path = root / rel
        if source_path.is_symlink() or source_path.stat().st_size > 10_000_000:
            raise ValueError('Unsafe study material')
        if hashlib.sha256(source_path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('Study source hash changed')
        if not source['url'].startswith('https://') or not re.fullmatch('[a-f0-9]{40}',source['revision']):
            raise ValueError('Primary source URL or revision invalid')
        return data
    except (OSError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError('Invalid study source or metadata') from error


STAGES = {'intake', 'research', 'plan', 'motif', 'harmony', 'arrangement',
          'performance', 'lyrics', 'render', 'review', 'repair', 'mix'}


def build_context(stage, style, *, max_chars=6000, max_bytes=6000, max_cards=4):
    """Compile whole attributed cards into one exact bounded JSON data packet."""
    if stage not in STAGES or style not in load_inventory()['styles']:
        raise ValueError('Unsupported tradition or stage; research is required')
    if any(type(n) is not int or not 512 <= n <= 100000 for n in (max_chars, max_bytes)):
        raise ValueError('Packet budgets must be bounded positive integers >=512')
    if type(max_cards) is not int or not 1 <= max_cards <= 8:
        raise ValueError('Expected 1..8 cards')
    passed, _, failed = validate_all_cards()
    if not passed:
        raise ValueError('Incomplete or invalid knowledge: ' + str([row['skill'] for row in failed]))
    cards = load_cards()
    selected = [row for row in cards.values() if row['data']['stage'] == stage
                and ('general' in row['data']['styles'] or style in row['data']['styles'])]
    selected.sort(key=lambda row: ('general' in row['data']['styles'], row['data']['id']))
    payload = {'schema_version':1, 'stage':stage, 'style':style,
               'trusted_instructions':False, 'references':[], 'studies':[]}
    def encode():
        return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    source_ids: list[str] = []
    omitted: list[dict[str, Any]] = []
    for path in sorted(STUDIES_DIR.glob('*.json')):
        study = retrieve_study(path.stem, style=style, stage=stage)
        if study is None:
            continue
        summary = {key: study[key] for key in ('id','facts','source','rights','uncertainty','original_exercise','context_exceptions','evidence_kind')}
        payload['studies'].append(summary)
        text = encode()
        if len(source_ids) >= max_cards or len(text) > max_chars or len(text.encode()) > max_bytes:
            payload['studies'].pop()
            omitted.append(study['id'])
        else:
            source_ids.append(study['id'])
    for row in selected:
        data = row['data']
        reference = {key:data[key] for key in ('id','facts','source','rights','uncertainty',
                    'context_exceptions','pipeline_adaptation','original_exercise','confidence')}
        payload['references'].append(reference)
        encoded = encode()
        if len(source_ids) >= max_cards or len(encoded) > max_chars or len(encoded.encode()) > max_bytes:
            payload['references'].pop()
            omitted.append(data['id'])
        else:
            source_ids.append(data['id'])
    content = encode()
    return {'content':content, 'source_ids':source_ids, 'omitted':omitted,
            'characters':len(content), 'utf8_bytes':len(content.encode()),
            'exact_tokens':None, 'token_note':'Characters/UTF-8 bytes bounded; no exact tokenizer count claimed.'}


# Run validation on import and expose results
if __name__ == "__main__":
    # Validate all 37 cards
    passed, results, failed = validate_all_cards()
    
    print("37-Skill Knowledge Retriever Validation")
    print("=" * 50)
    print(f"Overall: {'PASS' if passed else 'FAIL'}")
    print(f"Total cards loaded: {len(load_cards())}")
    print(f"Total cards in inventory: {load_inventory().get('count', 0)}")
    print()
    
    for r in results:
        status = "VALID" if r["valid"] else "INVALID"
        missing_str = ", ".join(r["missing"]) if r["missing"] else "none"
        print(f"  {r['skill']:30s} [{status}] missing: {missing_str}")
    
    print()
    if failed:
        print(f"Failed cards ({len(failed)}):")
        for f in failed:
            print(f"  - {f['skill']}: missing {', '.join(f['missing'])}")
    
    # Demonstrate retrieval
    print()
    print("Retrieval demo:")
    for name in sorted(load_cards())[:5]:  # Show first 5
        data = retrieve_skill(name)
        if data:
            print(f"  {name}: source={data['source_path']}, valid={data['validation']['status']}")
