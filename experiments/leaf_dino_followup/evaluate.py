"""Descriptive paired three-seed source and separate exposed-cohort reports.

Metadata arithmetic only. Authentication of new producer/checkpoint receipts is
the executor's responsibility; historical bytes use protocol.load_historical.
"""
from collections import Counter, defaultdict
import copy
from fractions import Fraction
import random
import statistics

from experiments.leaf_adaptation import evaluate as original
from experiments.leaf_reference.evaluate import evaluate as comparison_metrics
from experiments.leaf_refinement.assets import digest, valid_sha
from . import protocol

BOOTSTRAP_SEED = 20260925
BOOTSTRAP_REPLICATES = 10000
STREAM_KEYS = tuple(f'{arm}-{seed}' for arm in protocol.ARMS for seed in protocol.BASE_SEEDS)


def _complete(streams):
    if type(streams) is not dict or set(streams) != set(STREAM_KEYS):
        raise ValueError('exact complete B/R by three-seed streams required')


def _seed_summary(seeds, metrics):
    result = dict(seeds=seeds)
    for metric in metrics:
        values = [seeds[str(seed)][metric] for seed in protocol.BASE_SEEDS]
        result[metric+'_mean'] = statistics.mean(values)
        result[metric+'_sample_sd'] = statistics.stdev(values)
    return result


def _bootstrap(checked):
    # One group selection applies to both arms and ALL three trained seeds.
    # Resampling seeds independently would break pairing and inflate N.
    first = checked[STREAM_KEYS[0]]
    grouped = defaultdict(list)
    for key in sorted(first):
        row = first[key]
        grouped[(row['dataset_id'],row['label_id'],row['fold'],row['group_id'])].append(key)
    strata = defaultdict(list)
    sizes = Counter()
    for (source,label,fold,group), keys in sorted(grouped.items()):
        vector = []
        e = Fraction()
        for seed in protocol.BASE_SEEDS:
            before = [checked[f'B-{seed}'][key] for key in keys]
            after = [checked[f'R-{seed}'][key] for key in keys]
            e += Fraction(sum(original._correct(r) for r in after)-sum(original._correct(r) for r in before),len(keys))
            vector.append((original._confusion(before),original._confusion(after)))
        strata[(source,label,fold)].append((float(e/3),vector))
        sizes[(source,label)] += 1
    rng = random.Random(BOOTSTRAP_SEED)
    e_values, f_values = [], []
    for _ in range(BOOTSTRAP_REPLICATES):
        e = 0.
        before = [[0]*12 for _ in protocol.BASE_SEEDS]
        after = [[0]*12 for _ in protocol.BASE_SEEDS]
        for stratum, groups in sorted(strata.items()):
            multiplicities = Counter(rng.randrange(len(groups)) for _ in groups)
            for index, count in multiplicities.items():
                delta, vector = groups[index]
                e += count*delta/(6*sizes[stratum[:2]])
                for seed_index,(b,r) in enumerate(vector):
                    for cell in range(12):
                        before[seed_index][cell] += count*b[cell]
                        after[seed_index][cell] += count*r[cell]
        e_values.append(e)
        f_values.append(statistics.mean(original._f1(r)-original._f1(b) for b,r in zip(before,after)))
    e_values.sort(); f_values.sort()
    return dict(seed=BOOTSTRAP_SEED,replicates=BOOTSTRAP_REPLICATES,
        group_count=len(grouped),strata_count=len(strata),
        E_delta_ci95=[original._percentile(e_values,q) for q in (.025,.975)],
        pooled_macro_f1_delta_ci95=[original._percentile(f_values,q) for q in (.025,.975)],
        percentile_method='linear type-7, 2.5% and 97.5%',
        pairing='Entire B/R by three-seed vector and all images retained within sampled group',
        strata='dataset_id/label_id/fold, retaining original stratum group counts',
        limitation='Conditional on fitted models; not retraining, adaptive-selection or population uncertainty')


def evaluate_source(authority, streams, *, historical_lineage):
    """Six complete OOF streams; 580 real images, not 1,740 independent rows."""
    _complete(streams)
    mapping = protocol.validate_authority(authority)
    checked = {}
    for arm in protocol.ARMS:
        for seed in protocol.BASE_SEEDS:
            key = f'{arm}-{seed}'
            checked[key] = protocol.validate_source_rows(streams[key],authority,arm=arm,base_seed=seed)
    protocol.validate_historical_lineage(authority,streams,historical_lineage)
    metric_rows = {key:original._metrics([rows[k] for k in sorted(rows)]) for key,rows in checked.items()}
    metrics = {arm:_seed_summary({str(seed):metric_rows[f'{arm}-{seed}'] for seed in protocol.BASE_SEEDS},
        ('E','accuracy','pooled_macro_f1','mean_fold_macro_f1')) for arm in protocol.ARMS}
    differences = {str(seed):original._difference(checked[f'B-{seed}'],checked[f'R-{seed}'],
        metric_rows[f'B-{seed}'],metric_rows[f'R-{seed}']) for seed in protocol.BASE_SEEDS}
    primary = dict(by_seed=differences)
    for metric in ('E_delta','accuracy_delta','pooled_macro_f1_delta'):
        values = [differences[str(seed)][metric] for seed in protocol.BASE_SEEDS]
        primary[metric] = statistics.mean(values)
        primary[metric+'_sample_sd'] = statistics.stdev(values)
    exact = sum((Fraction(
        differences[str(seed)]['E_delta_fraction']['numerator'],
        differences[str(seed)]['E_delta_fraction']['denominator']) for seed in protocol.BASE_SEEDS),Fraction())/3
    primary['E_delta'] = float(exact)
    primary['E_delta_fraction'] = dict(numerator=exact.numerator,denominator=exact.denominator)
    primary['bootstrap'] = _bootstrap(checked)
    return dict(schema_version=1,method_id='leaf_dino_followup_source_v1',complete=True,
        synthetic=authority['synthetic'],n_images=len(mapping),
        n_groups=len({r['group_id'] for r in mapping.values()}),n_seeds=3,
        base_seeds=list(protocol.BASE_SEEDS),source_manifest_sha256=authority['source_manifest_sha256'],
        fold_map_sha256=authority['fold_map_sha256'],authority_sha256=digest(authority),
        predictions_sha256={key:digest([rows[k] for k in sorted(rows)]) for key,rows in checked.items()},
        historical_lineage=copy.deepcopy(historical_lineage),historical_outcome='uncertain',
        automatic_promotion=False,outcome='descriptive_manual_review',metrics=metrics,primary=primary,
        definitions=dict(primary='Mean across seeds of R minus B group/cell E; equal six source/class cells',
            macro_f1='Mean of per-seed pooled fixed-three-label F1, not pooled 1,740 rows',
            invalid='Explicit invalids remain in accuracy and false-negative denominators',
            seed_variation='Sample SD across three optimization seeds; not a confidence interval'),
        limitations=['Reused development folds; no independent confirmation or automatic promotion.',
            'Three repeated observations do not create independent images.',
            'Original one-seed uncertain outcome remains unchanged.'])


def _clean(rows):
    return [dict(image_id=r['image_id'],status=r['status'],predicted_label=r['predicted_label']) for r in rows]


def _comparators(comparison, comparators):
    if comparators is None:
        return {}
    if type(comparators) is not dict:
        raise ValueError('explicit comparator mapping required')
    result = {}
    for name, item in sorted(comparators.items()):
        if type(name) is not str or not name or type(item) is not dict or set(item) != {'rows','lineage'}:
            raise ValueError('named comparator rows/lineage required')
        lineage = item['lineage']
        rows = item['rows']
        if (type(lineage) is not dict or lineage.get('labels') != list(protocol.LABELS)
                or lineage.get('items_sha256') != digest(sorted(comparison['items'],key=lambda r:r['image_id']))
                or not valid_sha(lineage.get('artifact_sha256'))
                or type(lineage.get('condition_id')) is not str or not lineage['condition_id']
                or type(lineage.get('producer_sha256')) is not dict or not lineage['producer_sha256']
                or any(not valid_sha(v) for v in lineage['producer_sha256'].values())
                or type(rows) is not list or lineage.get('predictions_sha256') != digest(rows)):
            raise ValueError('comparator provenance/cohort digest conflict')
        # Normalize only outer new-study identity; retain and publish old lineage.
        normalized = [dict(r,arm='B',base_seed=protocol.BASE_SEEDS[0],
            actual_seed=protocol.BASE_SEEDS[0],fold=None) for r in rows]
        protocol.validate_comparison_rows(normalized,comparison,arm='B',base_seed=protocol.BASE_SEEDS[0])
        result[name] = dict(lineage=copy.deepcopy(lineage),
            sources=comparison_metrics(comparison['items'],_clean(rows))['sources'],
            role='Explicit historical context; no new model run or automatic pooling')
    return result


def evaluate_comparison(comparison, streams, *, comparators=None):
    """Separate 39/842/59 exposed panels. Caller authenticates original raw file."""
    _complete(streams)
    mapping = protocol.validate_comparison(comparison)
    checked = {}
    for arm in protocol.ARMS:
        for seed in protocol.BASE_SEEDS:
            key = f'{arm}-{seed}'
            checked[key] = protocol.validate_comparison_rows(streams[key],comparison,arm=arm,base_seed=seed)
    reports = {}
    for arm in protocol.ARMS:
        for seed in protocol.BASE_SEEDS:
            key = f'{arm}-{seed}'
            reports[key] = comparison_metrics(comparison['items'],_clean(list(checked[key].values())),
                baseline_predictions=_clean(list(checked[f'B-{seed}'].values())) if arm=='R' else None)['sources']
    datasets = {}
    for source,split in protocol.COMPARISON_SPLITS.items():
        datasets[source] = dict(n_images=sum(r['dataset_id']==source for r in mapping.values()),split=split,
            role='same-source diagnostic' if source=='plantseg' else 'exploratory transfer',
            exposure='previously exposed; not an untouched test',
            conditions={arm:_seed_summary({str(seed):reports[f'{arm}-{seed}'][source] for seed in protocol.BASE_SEEDS},
                ('accuracy','macro_f1')) for arm in protocol.ARMS})
    return dict(schema_version=1,method_id='leaf_dino_followup_comparison_v1',complete=True,
        synthetic=comparison['synthetic'],population_count=len(mapping),base_seeds=list(protocol.BASE_SEEDS),
        items_sha256=digest(sorted(comparison['items'],key=lambda r:r['image_id'])),
        source_cohort_sha256=comparison['source_cohort_sha256'],automatic_promotion=False,
        datasets=datasets,comparators=_comparators(comparison,comparators),
        predictions_sha256={key:digest([rows[k] for k in sorted(rows)]) for key,rows in checked.items()},
        claim_scope='Per-source descriptive panels; no pooled field accuracy or checkpoint/seed selection',
        seed_interpretation='Sample SD of three fitted seeds; not sampling uncertainty')
