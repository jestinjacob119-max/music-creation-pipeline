"""Narrow, executable PLAN choices. Tools, never the model, allocate score time."""
from __future__ import annotations

import copy
from fractions import Fraction
from typing import Any

SECTION_IDS = ('opening', 'contrast', 'return', 'ending')
PLAN_FIELDS = {'section_weights', 'high_point', 'ending', 'reason', 'source_ids'}


def validate_plan(value: Any, *, allowed_source_ids: list[str] | None = None) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != PLAN_FIELDS:
        raise ValueError('PLAN fields must match the exact bounded schema')
    weights = value['section_weights']
    if not isinstance(weights, list) or len(weights) != 4 or any(type(n) is not int or not 1 <= n <= 4 for n in weights):
        raise ValueError('PLAN requires four integer section weights in 1..4')
    if value['high_point'] not in SECTION_IDS or value['ending'] not in ('taper', 'held_release'):
        raise ValueError('Unsupported PLAN high point or ending')
    reason = value['reason']
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 240 or any(ord(c) < 32 for c in reason):
        raise ValueError('PLAN requires a bounded one-line decision reason')
    sources = value['source_ids']
    if (not isinstance(sources, list) or len(sources) > 8 or
            any(not isinstance(s, str) or not s or len(s) > 100 for s in sources) or len(set(sources)) != len(sources)):
        raise ValueError('Invalid PLAN source identifiers')
    if allowed_source_ids is not None and not set(sources) <= set(allowed_source_ids):
        raise ValueError('Unknown PLAN source identifiers')
    return copy.deepcopy(value)


def section_lengths(bars: int, plan: dict[str, Any]) -> list[int]:
    """Largest remainder allocation with one minimum phrase per section."""
    plan = validate_plan(plan)
    if type(bars) is not int or not 4 <= bars <= 512:
        raise ValueError('Unsupported tool-computed score clock')
    unit = 4 if bars >= 16 and bars % 4 == 0 else 1
    remaining = bars // unit - len(SECTION_IDS)
    weights = plan['section_weights']
    shares = [Fraction(remaining * weight, sum(weights)) for weight in weights]
    allocated = [int(share) for share in shares]
    order = sorted(range(4), key=lambda i: (-(shares[i] - allocated[i]), i))
    for index in order[:remaining - sum(allocated)]:
        allocated[index] += 1
    return [(n + 1) * unit for n in allocated]
