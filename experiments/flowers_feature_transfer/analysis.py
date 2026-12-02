"""Strict paired validation analysis; generated tests do not constitute native results."""
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import hashlib
import json
import math


CONDITIONS = ('B', 'C', 'F', 'F_shuffle')
SEEDS = (17, 29, 43)
ENDPOINTS = ('selected', 'last')
REFERENCES = ('C', 'B', 'F_shuffle')
REPLICATES = 20_000
BOOTSTRAP_SEED = 20261027
NLL_FLOOR = 1e-12


class AnalysisError(ValueError):
    """Missing, conflicting or malformed paired evidence; never silently drop it."""


def _require(value, message='Incomplete or incompatible paired validation evidence.'):
    if not value:
        raise AnalysisError(message)


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass(frozen=True)
class PredictionRow:
    condition: str
    seed: int
    endpoint: str
    image_id: int
    label: int
    probabilities: tuple[float, ...]

    def __post_init__(self):
        _require(type(self.condition) is str and self.condition in CONDITIONS
                 and type(self.seed) is int and self.seed in SEEDS
                 and type(self.endpoint) is str and self.endpoint in ENDPOINTS
                 and type(self.image_id) is int and 1 <= self.image_id <= 8189
                 and type(self.label) is int and 0 <= self.label < 102)
        _require(type(self.probabilities) in (tuple, list) and len(self.probabilities) == 102
                 and all(_number(p) and 0 <= p <= 1 for p in self.probabilities)
                 and abs(math.fsum(self.probabilities) - 1) <= 1e-6,
                 'Expected finite probabilities in the exact ordered 102-class vocabulary.')
        object.__setattr__(self, 'probabilities', tuple(float(p) for p in self.probabilities))

    @property
    def predicted_label(self):
        return self.probabilities.index(max(self.probabilities))


def promotion_decision(seed_deltas: Sequence[float], interval: Sequence[float], *,
                       native_export_parity: bool) -> dict:
    _require(type(seed_deltas) in (tuple, list) and len(seed_deltas) == 3
             and all(_number(value) for value in seed_deltas)
             and type(interval) in (tuple, list) and len(interval) == 2
             and all(_number(value) for value in interval) and interval[0] <= interval[1]
             and type(native_export_parity) is bool)
    mean = math.fsum(seed_deltas) / 3
    mean_gate, seeds_gate, interval_gate = mean >= .5, all(value >= 0 for value in seed_deltas), interval[0] > 0
    statistical = mean_gate and seeds_gate and interval_gate
    return dict(mean_difference_pp=mean, mean_at_least_0_5_pp=mean_gate,
                all_seed_nonnegative=seeds_gate, interval_lower_positive=interval_gate,
                statistical_gates_passed=statistical, native_export_parity_reported=native_export_parity,
                promote=statistical and native_export_parity,
                scope='Selected F-C validation only; native parity evidence must be authenticated by the runner.')


def _labels(validation_labels):
    _require(isinstance(validation_labels, Mapping))
    labels = dict(validation_labels)
    _require(len(labels) == 1020 and all(type(i) is int and 1 <= i <= 8189
                                       and type(label) is int and 0 <= label < 102
                                       for i, label in labels.items()))
    _require(Counter(labels.values()) == Counter({label: 10 for label in range(102)}),
             'Expected the frozen 1020-image validation population: 10 photographs per class.')
    return dict(sorted(labels.items()))


def _grouping(labels, duplicate_groups):
    _require(duplicate_groups is None or isinstance(duplicate_groups, Mapping))
    declared = {} if duplicate_groups is None else dict(duplicate_groups)
    _require(all(type(i) is int and i in labels and type(group) is str and 0 < len(group) <= 200
                 and not any(ord(char) < 32 for char in group) for i, group in declared.items()))
    seen, groups = {}, {label: {} for label in range(102)}
    assignments = []
    for image_id, label in labels.items():
        if image_id in declared:
            group = declared[image_id]
            _require(group not in seen or seen[group] == label, 'Adjudicated group crosses class strata.')
            seen[group] = label
            key = ('adjudicated', group)
        else:
            key = ('photograph', str(image_id))
        groups[label].setdefault(key, []).append(image_id)
        assignments.append((image_id, key))
    strata = [sorted(groups[label].values(), key=lambda ids: ids[0]) for label in range(102)]
    digest = hashlib.sha256(json.dumps(assignments, separators=(',', ':')).encode()).hexdigest()
    return strata, dict(rule='adjudicated_duplicate_groups_else_photograph', units=sum(map(len, strata)),
                        adjudicated_photographs=len(declared), biological_grouping_unknown=True,
                        assignments_sha256=digest,
                        caveat='Duplicate groups are caller-supplied adjudications, not independently verified biological subjects.')


def _metrics(index, labels):
    metrics, correctness = [], {}
    for endpoint in ENDPOINTS:
        for condition in CONDITIONS:
            for seed in SEEDS:
                correct, nll, by_class = {}, [], [0] * 102
                for image_id, label in labels.items():
                    row = index[endpoint, condition, seed, image_id]
                    matched = row.predicted_label == label
                    correct[image_id] = int(matched)
                    by_class[label] += matched
                    nll.append(-math.log(max(row.probabilities[label], NLL_FLOOR)))
                correctness[endpoint, condition, seed] = correct
                per_class = [dict(class_id=label, support=10, correct=by_class[label], recall=by_class[label] / 10)
                             for label in range(102)]
                total = sum(by_class)
                # Frozen support is exactly ten per class: macro recall and
                # accuracy share one integer numerator, without class-sum drift.
                metrics.append(dict(condition=condition, seed=seed, endpoint=endpoint, images=1020,
                                    correct=total, accuracy=total / 1020,
                                    macro_recall=total / 1020,
                                    nll=math.fsum(nll) / 1020, per_class=per_class))
    return metrics, correctness


def _paired_counts(candidate, reference, labels, seed):
    per_class = []
    for label in range(102):
        ids = [i for i in labels if labels[i] == label]
        corrected = sum(candidate[i] == 1 and reference[i] == 0 for i in ids)
        regressed = sum(candidate[i] == 0 and reference[i] == 1 for i in ids)
        per_class.append(dict(class_id=label, support=10, corrections=corrected, regressions=regressed,
                              both_correct=sum(candidate[i] == reference[i] == 1 for i in ids),
                              both_wrong=sum(candidate[i] == reference[i] == 0 for i in ids)))
    return dict(seed=seed, images=1020, corrections=sum(row['corrections'] for row in per_class),
                regressions=sum(row['regressions'] for row in per_class), per_class=per_class)


def _bootstrap(correctness, labels, strata, points):
    try:
        import numpy as np
    except ImportError as error:
        raise AnalysisError('The already-provisioned numeric runtime is required; no automatic installation.') from error
    keys = [(endpoint, reference) for endpoint in ENDPOINTS for reference in REFERENCES]
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws = np.zeros((REPLICATES, len(keys)), dtype=np.float64)
    for groups in strata:
        # Every group carries all three seeds and every contrast/endpoint. Only
        # after keeping that vector together do we take its equal-seed mean.
        vectors = np.empty((len(groups), len(keys), 3), dtype=np.float64)
        for group_index, ids in enumerate(groups):
            for key_index, (endpoint, reference) in enumerate(keys):
                for seed_index, seed in enumerate(SEEDS):
                    candidate = correctness[endpoint, 'F', seed]
                    control = correctness[endpoint, reference, seed]
                    vectors[group_index, key_index, seed_index] = sum(candidate[i] - control[i] for i in ids)
        sizes = np.asarray([len(ids) for ids in groups], dtype=np.float64)
        # One count draw resamples whole groups with replacement, within this
        # true-label stratum. Unequal duplicate groups retain all their photos.
        counts = rng.multinomial(len(groups), np.full(len(groups), 1 / len(groups)), size=REPLICATES)
        denominators = counts @ sizes
        draws += (counts @ vectors.mean(axis=2)) / denominators[:, None] / 102 * 100
    intervals = {}
    for column, key in enumerate(keys):
        low, high = np.quantile(draws[:, column], [.025, .975], method='linear')
        intervals[key] = [float(2 * points[key] - high), float(2 * points[key] - low)]
    return intervals, dict(replicates=REPLICATES, seed=BOOTSTRAP_SEED, rng='PCG64', numpy_version=np.__version__,
                           method='basic_linear_95', confidence=.95,
                           draw_order='class_major_multinomial_group_count_vectors',
                           unit='within_class_paired_photograph_or_adjudicated_group',
                           seed_vector=list(SEEDS), shared_conditions_and_endpoints=True)


def analyze_predictions(rows: Sequence[PredictionRow], *, validation_labels: Mapping[int, int],
                        duplicate_groups: Mapping[int, str] | None = None,
                        native_export_parity: bool = False) -> dict:
    _require(type(native_export_parity) is bool)
    labels = _labels(validation_labels)
    _require(type(rows) in (tuple, list) and len(rows) == 4 * 3 * 2 * 1020)
    index = {}
    for row in rows:
        _require(type(row) is PredictionRow and row.image_id in labels and row.label == labels[row.image_id])
        key = (row.endpoint, row.condition, row.seed, row.image_id)
        _require(key not in index, 'Duplicate condition/endpoint/seed/photograph record.')
        index[key] = row
    expected = {(endpoint, condition, seed, image_id) for endpoint in ENDPOINTS
                for condition in CONDITIONS for seed in SEEDS for image_id in labels}
    _require(set(index) == expected, 'Incomplete paired condition/seed/endpoint keys.')
    strata, grouping = _grouping(labels, duplicate_groups)
    metrics, correctness = _metrics(index, labels)
    lookup = {(r['endpoint'], r['condition'], r['seed']): r for r in metrics}
    comparisons, points = [], {}
    for endpoint in ENDPOINTS:
        for reference in REFERENCES:
            # Subtract exact paired counts before converting to percentage
            # points. Redistribution across classes must not turn a tie negative.
            net_correct = [lookup[endpoint, 'F', seed]['correct'] - lookup[endpoint, reference, seed]['correct']
                           for seed in SEEDS]
            differences = [100 * count / 1020 for count in net_correct]
            point = math.fsum(differences) / 3
            points[endpoint, reference] = point
            nll_differences = [lookup[endpoint, 'F', seed]['nll'] - lookup[endpoint, reference, seed]['nll'] for seed in SEEDS]
            comparisons.append(dict(contrast='F-' + reference, endpoint=endpoint,
                                    role='primary' if (endpoint, reference) == ('selected', 'C') else 'descriptive',
                                    seeds=list(SEEDS), seed_differences_pp=differences, mean_difference_pp=point,
                                    mean_nll_difference=math.fsum(nll_differences) / 3,
                                    seed_nll_differences=nll_differences,
                                    paired_counts=[_paired_counts(correctness[endpoint, 'F', seed],
                                                                 correctness[endpoint, reference, seed], labels, seed)
                                                   for seed in SEEDS]))
    intervals, bootstrap = _bootstrap(correctness, labels, strata, points)
    for comparison in comparisons:
        reference = comparison['contrast'][2:]
        comparison['interval_95_pp'] = intervals[comparison['endpoint'], reference]
    primary = comparisons[0]
    promotion = promotion_decision(primary['seed_differences_pp'], primary['interval_95_pp'],
                                   native_export_parity=native_export_parity)
    digest = hashlib.sha256()
    for key in sorted(index):
        row = index[key]
        digest.update(json.dumps([*key, row.label, row.probabilities], separators=(',', ':'), allow_nan=False).encode() + b'\n')
    return dict(schema='flowers_feature_transfer_analysis_v1', population='exposed_official_validation',
                prediction_rows_sha256=digest.hexdigest(),
                validation_labels_sha256=hashlib.sha256(json.dumps(list(labels.items()), separators=(',', ':')).encode()).hexdigest(),
                metrics=metrics, comparisons=comparisons, primary_promotion=promotion,
                bootstrap=bootstrap, grouping=grouping, nll_definition='mean -ln(max(true_class_probability,1e-12)); nats',
                costs='Measured training/deployment costs must be supplied by the runner; not inferred from predictions.',
                limitations=[
                    'Inference is conditional on three fitted seeds and already exposed validation, not independent final-test confirmation.',
                    'The 0.5 pp gate applies to the observed mean; the lower-bound gate is >0, not proof of a true effect above 0.5 pp.',
                    'Biological grouping is unknown; supplied adjudicated duplicate groups are honored within class.',
                    'Selected F-C is the sole primary endpoint; all last and secondary comparisons remain descriptive.',
                    'Native export parity is caller-reported and must have independently authenticated native evidence; synthetic tests do not provide it.',
                ])
