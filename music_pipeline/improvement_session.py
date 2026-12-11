"""Wire the pure self-improvement engine to real rendered takes (ffmpeg measurement).

``self_improvement.decide`` consumes a plan of already-measured candidates and never
invents a number. This module produces that plan from a REAL take: it proposes bounded
mix-parameter candidates, measures the baseline and every candidate through an injected
``measure`` callable (whose real implementation is ``analysis.measure_mix`` over
``analysis.apply_mix``), and lets the engine accept only a strict improvement.
"""
from __future__ import annotations

import random

from .analysis import MIX_CRITERIA, MIX_PARAM_BOUNDS, MIX_PARAM_KEYS, _normalise_mix_params
from .self_improvement import build_plan, decide

_STEP_FRACTION = 0.25


def _baseline(value):
    values = _normalise_mix_params(value)
    if set(values) != set(MIX_PARAM_KEYS):
        raise ValueError('baseline must declare every realizable mix parameter')
    return values


def propose_mix_candidates(baseline, *, budget, exploration_fraction, seed):
    """Deterministic, bounded candidate parameter sets for the 'mix' stage.

    Structured probes shift one parameter by +/- a fixed fraction of its range; the
    exploration share samples seeded points inside the bounds so originality is preserved
    (this is the floor the engine's bounded trend-following relies on).
    """
    if type(budget) is not int or isinstance(budget, bool) or budget < 1:
        raise ValueError('budget must be a positive integer')
    if type(seed) is not int or isinstance(seed, bool):
        raise ValueError('seed must be an integer')
    try:
        exploration = float(exploration_fraction)
    except (TypeError, ValueError) as exc:
        raise ValueError('exploration_fraction must be a number') from exc
    if not 0.0 <= exploration <= 1.0:
        raise ValueError('exploration_fraction must be in [0, 1]')
    values = _baseline(baseline)
    rng = random.Random(seed)
    explore_slots = max(0, min(budget, int(round(exploration * budget))))
    names = list(MIX_PARAM_KEYS)
    candidates: list[dict] = []
    seen: set[tuple] = set()

    def add(candidate):
        key = tuple(sorted(candidate.items()))
        if candidate and key not in seen and len(candidates) < budget:
            seen.add(key)
            candidates.append(candidate)

    index = 0
    limit = 10 * budget + len(names)
    while len(candidates) < budget - explore_slots and index <= limit:
        name = names[index % len(names)]
        low, high = MIX_PARAM_BOUNDS[name]
        direction = 1.0 if (index // len(names)) % 2 == 0 else -1.0
        step = direction * (high - low) * _STEP_FRACTION
        add({name: max(low, min(high, values[name] + step))})
        index += 1
    while len(candidates) < budget:
        picks = rng.sample(names, k=rng.randint(1, min(2, len(names))))
        add({name: rng.uniform(*MIX_PARAM_BOUNDS[name]) for name in picks})
    return candidates


def _measure_full(measure, params):
    measured = measure(dict(params))
    if not isinstance(measured, dict):
        raise ValueError('measure must return a mapping of criterion -> number')
    return dict(measured)


def run_mix_session(baseline, *, measure, budget, candidates=None, seed=0,
                    exploration_fraction=0.15, objective=None, criteria=None,
                    constraints=None, mapping=None, trend_prior=None, trend_influence=0.0,
                    trend_ids=()):
    """Measure a baseline and its candidates, then let the engine accept a strict win.

    Returns the engine's decision (``improved``/``accepted_parameters``/``receipt``) plus
    the measured ``candidates`` for provenance.
    """
    values = _baseline(baseline)
    if not callable(measure):
        raise ValueError('measure must be callable')
    if type(budget) is not int or isinstance(budget, bool) or budget < 1:
        raise ValueError('budget must be a positive integer')
    criteria = list(MIX_CRITERIA) if criteria is None else list(criteria)
    objective = criteria[0] if objective is None else objective
    if candidates is None:
        candidates = propose_mix_candidates(values, budget=budget,
                                            exploration_fraction=exploration_fraction, seed=seed)
    if not isinstance(candidates, (list, tuple)) or len(candidates) > budget:
        raise ValueError('candidates must be a list no longer than the budget')
    baseline_measures = _measure_full(measure, values)
    records = []
    for override in candidates:
        merged = {**values, **override}
        records.append({'parameters': dict(override), 'measures': _measure_full(measure, merged)})
    plan = build_plan(
        'mix',
        parameters=list(MIX_PARAM_KEYS),
        criteria=criteria,
        baseline=values,
        baseline_measures=baseline_measures,
        candidates=records,
        budget=budget,
        objective=objective,
        constraints=constraints,
        exploration_fraction=exploration_fraction,
        mapping=mapping,
        trend_prior=trend_prior,
        trend_influence=trend_influence,
        trend_ids=trend_ids,
    )
    result = decide(plan)
    result['candidates'] = records
    return result
