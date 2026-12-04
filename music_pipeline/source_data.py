"""Strict bounded local data reads; text never grants path authority."""
import hashlib
import json
import math
import re


def stable_read(path, limit):
    from .owned_records import read_record
    return read_record(path,limit)[0]


def identifier(value):
    if type(value) is not str or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',value):
        raise ValueError('Invalid source identifier')
    return value


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def relative_material(value):
    if type(value) is not str or not re.fullmatch(r'knowledge/sources/[a-z0-9_-]+/[a-z0-9_-]+\.musicxml',value):
        raise ValueError('Material requires a canonical registered relative path')
    return value


def validate_tree(value, *, depth=0, counter=None):
    if counter is None:counter=[0]
    counter[0] += 1
    if depth>16 or counter[0]>50000:
        raise ValueError('Source data nesting/count budget exceeded')
    if type(value) is str:
        if len(value.encode('utf-8'))>16384 or '\x00' in value:
            raise ValueError('Source string exceeds UTF8 budget')
    elif type(value) is list:
        if len(value)>4096:raise ValueError('Source array budget exceeded')
        for v in value:validate_tree(v,depth=depth+1,counter=counter)
    elif type(value) is dict:
        if len(value)>128:raise ValueError('Source object budget exceeded')
        for k,v in value.items():
            if type(k) is not str:raise ValueError('String keys required')
            validate_tree(k,depth=depth+1,counter=counter)
            validate_tree(v,depth=depth+1,counter=counter)
    elif value is not None and type(value) not in (int,float,bool):
        raise ValueError('JSON source data required')
    elif type(value) in (int,float) and (not math.isfinite(value) or abs(value)>1e12):
        raise ValueError('Bounded finite numbers required')


def decode(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            if k in result:raise ValueError('Duplicate source data key')
            result[k]=v
        return result
    try:
        value=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs)
        validate_tree(value)
        return value
    except (UnicodeError,RecursionError,OverflowError) as exc:
        raise ValueError('Invalid bounded UTF8 source JSON') from exc


def read_json(path, limit=65536):
    return decode(stable_read(path,limit))


def json_bytes(value):
    validate_tree(value)
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
