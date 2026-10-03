"""Pure numeric study metrics. Draft/generated scores never establish human results."""
from dataclasses import dataclass
import hashlib
import json
import math
import platform
import random
import re

from .protocol import AXIS_VALUES, ProtocolError, _exact, _structure, require, validate_pool


@dataclass(frozen=True)
class TaskScore:
    status: str
    pool_identity: tuple
    axes: tuple
    denominator_values: tuple
    covered_values: tuple
    returned_count: int
    relevant_count: int
    partial_count: int
    missing_slots: int
    failed: bool
    missing_judgments: tuple
    precision: float | None
    coverage: float | None
    judgments_sha256: str

    def __post_init__(self):
        require(type(self.status) is str and self.status in ('complete', 'incomplete'), 'Invalid score status.')
        require(type(self.failed) is bool, 'Exact failed bool required.')
        require(type(self.judgments_sha256) is str and re.fullmatch('[0-9a-f]{64}', self.judgments_sha256) is not None, 'Canonical raw-judgment binding required.')
        for n in (self.returned_count, self.relevant_count, self.partial_count, self.missing_slots):
            require(type(n) is int and 0 <= n <= 12, 'Exact bounded counts required.')
        require(self.returned_count+self.missing_slots == 12 and self.relevant_count+self.partial_count <= self.returned_count, 'Requested-slot count equations conflict.')
        require(not self.failed or self.returned_count == 0, 'Failed output cannot contain selected items.')
        require(type(self.pool_identity) is tuple and all(type(x) is tuple and len(x) == 3 for x in self.pool_identity), 'Immutable pool identities required.')
        validate_pool([dict(zip(('item_id', 'group_id', 'image_sha256'), x)) for x in self.pool_identity])
        require(self.returned_count <= len(self.pool_identity), 'Returned count exceeds pool.')
        require(type(self.axes) is tuple and len(self.axes) == 2 and all(type(x) is str and x in AXIS_VALUES for x in self.axes)
                and len(set(self.axes)) == 2, 'Two exact distinct axes required.')
        require(type(self.missing_judgments) is tuple and all(type(x) is str for x in self.missing_judgments), 'Immutable missing-rating IDs required.')
        for values in (self.denominator_values, self.covered_values):
            require(type(values) is tuple and len(values) == 2 and all(type(x) is tuple for x in values), 'Immutable aligned appearance values required.')
            for axis, row in zip(self.axes, values):
                require(all(type(x) is str and x in AXIS_VALUES[axis] and x != 'unclear' for x in row)
                        and tuple(sorted(set(row))) == row, 'Unique ordered visible categories required.')
        require(all(set(c) <= set(d) for c, d in zip(self.covered_values, self.denominator_values)), 'Coverage outside reference denominator.')
        if self.status == 'incomplete':
            require(bool(self.missing_judgments) and self.precision is None and self.coverage is None, 'Missing human evidence is incomplete, not a score.')
            return
        require(not self.missing_judgments, 'Complete score contains missing judgments.')
        require(type(self.precision) is float and math.isfinite(self.precision) and self.precision == self.relevant_count/12, 'Precision/count contradiction.')
        defined = [len(c)/len(d) for c, d in zip(self.covered_values, self.denominator_values) if d]
        expected = sum(defined)/len(defined) if defined else None
        require(self.coverage is None if expected is None else type(self.coverage) is float and math.isfinite(self.coverage) and self.coverage == expected, 'Coverage/reference contradiction.')


def score_task(pool, selected_ids, ratings, axes, *, failed=False, query_identity=None):
    """One reviewer/task: every common-pool rating required, even on a failed method."""
    identity = validate_pool(pool, query_identity)
    require(type(selected_ids) in (list, tuple) and len(selected_ids) <= 12
            and all(type(x) is str for x in selected_ids) and len(set(selected_ids)) == len(selected_ids), 'At most twelve unique selected IDs required.')
    selected = tuple(selected_ids); ids = [x[0] for x in identity]
    require(set(selected) <= set(ids), 'Selection outside common pool.')
    require(type(failed) is bool and (not failed or not selected), 'Failed method must have an empty selection.')
    require(type(axes) in (list, tuple) and len(axes) == 2 and all(type(x) is str and x in AXIS_VALUES for x in axes) and len(set(axes)) == 2, 'Two declared appearance axes required.')
    axes = tuple(axes)
    require(type(ratings) is dict and set(ratings) <= set(ids), 'Ratings must address the common pool only.')
    missing = []
    for item in ids:
        if item not in ratings:
            missing.append(item); continue
        row = ratings[item]
        require(type(row) is dict and set(row) == {'relevance', 'appearance'}, 'Relevance and appearance, never disease ground truth.')
        relevance = row['relevance']
        require(type(relevance) is int and relevance in (0, 1, 2) or type(relevance) is str and relevance == 'not_judged', 'Exact relevance 0/1/2 or not_judged required.')
        require(type(row['appearance']) is dict, 'Appearance ratings required.')
        require(set(row['appearance']) <= set(AXIS_VALUES), 'Only declared appearance axes are allowed.')
        for axis, value in row['appearance'].items():
            require(type(value) is str and value in AXIS_VALUES[axis]+['not_judged'], 'Invalid recorded appearance category.')
        unavailable = relevance == 'not_judged'
        for axis in axes:
            value = row['appearance'].get(axis, 'not_judged')
            require(type(value) is str and value in AXIS_VALUES[axis]+['not_judged'], 'Unknown appearance category, not a disease label.')
            unavailable |= value == 'not_judged'
        if unavailable: missing.append(item)
    # Bind all raw ratings, including unselected/partial/missing items, not only
    # category denominators. Selection is intentionally excluded from this hash.
    raw_judgments = dict(pool_identity=identity, axes=axes, ratings=ratings)
    judgments_sha = hashlib.sha256(json.dumps(raw_judgments, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()
    if missing:
        return TaskScore('incomplete', identity, axes, ((), ()), ((), ()), len(selected), 0, 0,
                         12-len(selected), failed, tuple(missing), None, None, judgments_sha)
    relevant = {x for x in ids if ratings[x]['relevance'] == 2}
    denominator = tuple(tuple(sorted({ratings[x]['appearance'][axis] for x in relevant
                                     if ratings[x]['appearance'][axis] != 'unclear'})) for axis in axes)
    covered = tuple(tuple(sorted({ratings[x]['appearance'][axis] for x in selected if x in relevant
                                 and ratings[x]['appearance'][axis] != 'unclear'})) for axis in axes)
    defined = [len(c)/len(d) for c, d in zip(covered, denominator) if d]
    count = len(set(selected) & relevant)
    partial = sum(ratings[x]['relevance'] == 1 for x in selected)
    return TaskScore('complete', identity, axes, denominator, covered, len(selected), count, partial,
                     12-len(selected), failed, (), count/12, sum(defined)/len(defined) if defined else None, judgments_sha)


def _pairs(protocol, left, right, split):
    _structure(protocol)
    require(split in ('development', 'evaluation'), 'Unknown task split.')
    require(type(left) is dict and type(right) is dict and set(left) == set(right)
            and len(left) == 2 and all(type(x) is str and x for x in left), 'Same two independent reviewers required.')
    reviewers = sorted(left)
    if protocol['reviewer_ids']:
        require(set(reviewers) == set(protocol['reviewer_ids']), 'Reviewer authority conflict.')
    tasks = [t for t in protocol['tasks'] if t['split'] == split]
    all_ids = {t['task_id'] for t in protocol['tasks']}; needed = {t['task_id'] for t in tasks}
    missing = []
    for rid in reviewers:
        for side in (left, right):
            require(type(side[rid]) is dict and needed <= set(side[rid]) <= all_ids, 'Exact planned task support required.')
        for task in tasks:
            tid = task['task_id']; a, b = left[rid][tid], right[rid][tid]
            require(type(a) is TaskScore and type(b) is TaskScore, 'Validated TaskScore records required.')
            axes = tuple(next(f['axes'] for f in protocol['families'] if f['id'] == task['family_id']))
            require(a.axes == b.axes == axes and a.pool_identity == b.pool_identity, 'Shared pool/declared axes conflict.')
            first_rater = left[reviewers[0]][tid]
            require(type(first_rater) is TaskScore and a.pool_identity == first_rater.pool_identity, 'Both reviewers must judge the same task pool.')
            if a.status != 'complete' or b.status != 'complete':
                missing.append((rid, tid)); continue
            require(a.denominator_values == b.denominator_values, 'Condition-independent reference denominator conflict.')
            require(a.judgments_sha256 == b.judgments_sha256, 'Per-reviewer raw judgments changed across conditions.')
    return reviewers, tasks, missing


def score_selection(feature_pool, selection, ratings, axes, *, query_identity=None):
    """Consume Member A's automatic snapshot metadata, without reading feature values."""
    require(type(feature_pool) is dict and type(selection) is dict, 'Pool and selector snapshot required.')
    needed = {'pool_ids', 'selected_ids', 'automatic_selected_ids', 'requested_count', 'returned_count',
              'shortage', 'user_modified', 'eligible_for_automatic_metrics', 'manual_edits',
              'source_identity', 'index_identity', 'query_id', 'method_id', 'schema_version'}
    require(needed <= set(selection) and {'members', 'ranked_ids', 'source_identity', 'index_identity', 'query_id'} <= set(feature_pool), 'Missing selector provenance metadata.')
    require(selection['user_modified'] is False and selection['eligible_for_automatic_metrics'] is True
            and _exact(selection['manual_edits'], {'locked_ids': [], 'excluded_ids': []}), 'Manual revisions are excluded from automatic-method metrics.')
    require(type(selection['schema_version']) is int and selection['schema_version'] == 1
            and type(selection['method_id']) is str and selection['method_id'] in tuple(f'C{i}' for i in range(8)), 'Primary selector identity required.')
    require(type(selection['requested_count']) is int and selection['requested_count'] == 12, 'Primary study requests exactly twelve slots.')
    require(_exact(selection['pool_ids'], feature_pool['ranked_ids'])
            and _exact(selection['selected_ids'], selection['automatic_selected_ids'])
            and _exact(selection['source_identity'], feature_pool['source_identity'])
            and _exact(selection['index_identity'], feature_pool['index_identity'])
            and _exact(selection['query_id'], feature_pool['query_id']), 'Selection/common-pool provenance conflict.')
    score = score_task(feature_pool['members'], selection['selected_ids'], ratings, axes, query_identity=query_identity)
    require(type(selection['returned_count']) is int and selection['returned_count'] == score.returned_count
            and type(selection['shortage']) is int and selection['shortage'] == score.missing_slots, 'Selector count equations conflict.')
    return score


def _mean(values):
    return sum(values)/len(values) if values else None


def _estimate(reviewers, task_ids, D, left, right, metric):
    included = [tid for tid in task_ids if metric == 'precision' or tid in D]
    if not included: return None
    means = [_mean([getattr(left[r][t], metric)-getattr(right[r][t], metric) for t in included]) for r in reviewers]
    return _mean(means)


def aggregate_comparison(protocol, left, right, *, split='evaluation'):
    reviewers, tasks, missing = _pairs(protocol, left, right, split)
    if missing:
        return dict(status='incomplete', missing_judgments=tuple(missing), precision_delta=None,
                    coverage_delta=None, D=(), coverage_eligible=False)
    tids = [x['task_id'] for x in tasks]
    D = tuple(t for t in tids if all(left[r][t].coverage is not None for r in reviewers))
    families = sorted({x['family_id'] for x in tasks})
    family_support = {f: sum(x['task_id'] in D for x in tasks if x['family_id'] == f) for f in families}
    precision = _estimate(reviewers, tids, D, left, right, 'precision')
    coverage = _estimate(reviewers, tids, D, left, right, 'coverage')
    reviewer_coverage = {r: _mean([left[r][t].coverage-right[r][t].coverage for t in D]) for r in reviewers}
    return dict(status='complete', D=D, D_exclusions=tuple(t for t in tids if t not in D),
        family_support=family_support, precision_delta=precision, coverage_delta=coverage,
        reviewer_coverage_deltas=reviewer_coverage,
        left_precision=_mean([_mean([left[r][t].precision for t in tids]) for r in reviewers]),
        right_precision=_mean([_mean([right[r][t].precision for t in tids]) for r in reviewers]),
        left_coverage=_mean([_mean([left[r][t].coverage for t in D]) for r in reviewers]) if D else None,
        right_coverage=_mean([_mean([right[r][t].coverage for t in D]) for r in reviewers]) if D else None,
        coverage_eligible=split == 'evaluation' and len(D) >= 20 and all(family_support.values()))


def choose_mmr(protocol, baseline, candidates):
    require(type(candidates) is dict and set(candidates) == {0.5, 0.7, 0.9}
            and all(type(x) is float for x in candidates), 'Three declared MMR candidates required.')
    estimates = {x: aggregate_comparison(protocol, candidates[x], baseline, split='development') for x in (0.5, 0.7, 0.9)}
    require(all(v['status'] == 'complete' for v in estimates.values()), 'Missing development judgments block tuning, not fallback.')
    # All candidates must share the same D_dev and same common-pool denominators.
    require(len({v['D'] for v in estimates.values()}) == 1, 'Development D conflict.')
    if all(v['coverage_delta'] is None for v in estimates.values()):
        return {'lambda': 0.9, 'fallback': True, 'reason': 'undefined_development_coverage'}
    eligible = [x for x, v in estimates.items() if v['precision_delta'] >= -0.02-1e-12]
    if not eligible: return {'lambda': 0.9, 'fallback': True, 'reason': 'no_precision_preserving_candidate'}
    priority = {x: i for i, x in enumerate((0.7, 0.9, 0.5))}
    chosen = min(eligible, key=lambda x: (-estimates[x]['left_coverage'], -estimates[x]['left_precision'], priority[x]))
    return {'lambda': chosen, 'fallback': False, 'reason': 'development_quality_rule'}


def _quantile(values, p):
    values = sorted(values); position = (len(values)-1)*p
    lo, hi = math.floor(position), math.ceil(position)
    return values[lo]+(values[hi]-values[lo])*(position-lo)


def family_bootstrap(protocol, left, right):
    """Fixed nine-family paired exploratory intervals, never a rater-population CI."""
    require(platform.python_version_tuple()[:2] == ('3', '11'), 'Frozen bootstrap requires Python3.11 RNG.')
    estimate = aggregate_comparison(protocol, left, right)
    require(estimate['status'] == 'complete', 'Missing human judgments block bootstrap.')
    reviewers, tasks, _ = _pairs(protocol, left, right, 'evaluation')
    families = sorted({t['family_id'] for t in tasks})
    by_family = {f: [t['task_id'] for t in tasks if t['family_id'] == f] for f in families}
    rng = random.Random(20261002); coverage, precision, nulls = [], [], 0
    for _ in range(10000):
        sampled = rng.choices(families, k=9)
        tids = [t for f in sampled for t in by_family[f]]
        p = _estimate(reviewers, tids, estimate['D'], left, right, 'precision')
        c = _estimate(reviewers, tids, estimate['D'], left, right, 'coverage')
        precision.append(p)
        if c is None: nulls += 1
        else: coverage.append(c)
    interval = lambda xs: (_quantile(xs, .025), _quantile(xs, .975))
    return dict(seed=20261002, replicates=10000, rng='Python3.11 random.Random.choices',
        python_version=platform.python_version(), family_ids=tuple(families), quantile='linear_(N-1)*p',
        valid_replicates=len(coverage), null_replicates=nulls,
        coverage_interval=interval(coverage) if not nulls else None, precision_interval=interval(precision),
        adoption_interval_eligible=not nulls and estimate['coverage_eligible'], D=estimate['D'],
        observed_coverage_delta=estimate['coverage_delta'], observed_precision_delta=estimate['precision_delta'],
        interpretation='Conditional fixed-gallery/features/queries/two-reviewer exploratory pointwise interval; not adoption by itself.')
