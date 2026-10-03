"""Full-population, source-separated metrics. No model or image imports.

Callers supply the frozen adjudicated eligible population, not only successful
reference selections. Missing, unavailable and rejected outputs remain failures.
No confidence intervals or confirmatory external-source claims are inferred.
"""
from collections import Counter, defaultdict
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import tempfile

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
STATUSES = ('valid', 'unavailable', 'abstained', 'invalid', 'error')


def _text(value):
    return type(value) is str and bool(value.strip())


def _population(items):
    if type(items) is not list or not items:
        raise ValueError('full eligible population must be a nonempty list')
    index, groups = {}, {}
    for item in items:
        if type(item) is not dict or any(not _text(item.get(k)) for k in
                ('image_id', 'dataset_id', 'group_id', 'label_id')):
            raise ValueError('population requires image/source/group/label identities')
        if item.get('eligibility') != 'leaf' or item['label_id'] not in LABELS:
            raise ValueError('only explicitly adjudicated leaf records may be evaluated')
        key = item['image_id']
        if key in index:
            raise ValueError('duplicate population image_id')
        group = (item['dataset_id'], item['group_id'])
        if group in groups and groups[group] != item['label_id']:
            raise ValueError('contradictory labels within an observed source group')
        groups[group] = item['label_id']
        index[key] = item
    return index


def _predictions(rows, population):
    if type(rows) is not list:
        raise ValueError('predictions must be a list')
    result = {}
    for row in rows:
        if type(row) is not dict:
            raise ValueError('prediction must be an object')
        try:
            json.dumps(row, allow_nan=False)
        except (ValueError, TypeError) as exc:
            raise ValueError('prediction must contain finite JSON values') from exc
        image_id = row.get('image_id')
        if not _text(image_id) or image_id not in population or image_id in result:
            raise ValueError('duplicate or unexpected prediction image_id')
        if any(k in row for k in ('label_id', 'true_label', 'true_label_id')):
            raise ValueError('prediction records must not supply evaluation truth')
        for field in ('dataset_id', 'group_id', 'image_sha256'):
            if field in row and row[field] != population[image_id].get(field):
                raise ValueError('prediction identity disagrees with population')
        status, label = row.get('status'), row.get('predicted_label')
        if type(status) is not str or status not in STATUSES:
            raise ValueError('unknown prediction status')
        if (status == 'valid' and label not in LABELS) or (status != 'valid' and label is not None):
            raise ValueError('valid output requires supported label; failures require null')
        result[image_id] = row
    return result


def _measure(items, predictions):
    cm = [[0] * 4 for _ in LABELS]
    counts, correctness = Counter(), {}
    for item in items:
        row = predictions.get(item['image_id'])
        status = row['status'] if row else 'missing'
        label = row['predicted_label'] if row else None
        counts[status] += 1
        truth = LABELS.index(item['label_id'])
        cm[truth][LABELS.index(label) if label is not None else 3] += 1
        correctness[item['image_id']] = label == item['label_id']
    classes = {}
    for i, label in enumerate(LABELS):
        support = sum(cm[i]); tp = cm[i][i]
        fp = sum(row[i] for row in cm) - tp; fn = support - tp
        sizes = Counter(x['group_id'] for x in items if x['label_id'] == label)
        classes[label] = dict(support=support, tp=tp, fp=fp, fn=fn,
            precision=tp / (tp + fp) if tp + fp else 0.0,
            recall=tp / support if support else 0.0,
            f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
            n_groups=len(sizes), min_group_size=min(sizes.values()) if sizes else None,
            median_group_size=statistics.median(sizes.values()) if sizes else None,
            max_group_size=max(sizes.values()) if sizes else None)
    n = len(items); correct = sum(correctness.values()); accepted = counts['valid']
    supported = [label for label in LABELS if classes[label]['support']]
    return dict(n_images=n, n_groups=len({x['group_id'] for x in items}),
        accuracy=correct / n, macro_f1=sum(classes[k]['f1'] for k in LABELS) / 3,
        macro_f1_supported=sum(classes[k]['f1'] for k in supported) / len(supported),
        supported_label_ids=supported, unsupported_label_ids=[k for k in LABELS if k not in supported],
        coverage=accepted / n, accepted_error=(accepted - correct) / accepted if accepted else None,
        correct_count=correct, status_counts=dict(sorted(counts.items())), per_class=classes,
        confusion_columns=[*LABELS, '__unavailable__'], confusion_matrix=cm), correctness


def evaluate(items, predictions, *, baseline_predictions=None):
    """Evaluate one condition and optional paired baseline over identical IDs.

    Missing predictions are counted, not silently dropped. An unknown/duplicated
    prediction ID is an error. ``macro_f1`` always averages all three labels;
    ``macro_f1_supported`` is separately named for incomplete-class diagnostics.
    """
    population = _population(items)
    predicted = _predictions(predictions, population)
    baseline = _predictions(baseline_predictions, population) if baseline_predictions is not None else None
    sources = defaultdict(list)
    for image_id in sorted(population):
        item = population[image_id]
        sources[item['dataset_id']].append(item)
    reports = {}
    for source, selected in sorted(sources.items()):
        report, after = _measure(selected, predicted)
        if baseline is not None:
            before_report, before = _measure(selected, baseline)
            cases = Counter(('both_correct' if before[k] and after[k] else
                             'harmed' if before[k] else 'repaired' if after[k] else 'both_wrong')
                            for k in before)
            report['baseline'] = before_report
            report['paired'] = {k: cases[k] for k in ('repaired', 'harmed', 'both_correct', 'both_wrong')}
            report['paired'].update(n_images=len(selected),
                accuracy_delta=(cases['repaired'] - cases['harmed']) / len(selected))
        reports[source] = report
    return dict(schema_version=1, label_ids=list(LABELS), population_count=len(population),
        sources=reports, claim_scope='descriptive; source names do not establish untouched external status',
        denominator_policy='all supplied adjudicated eligible images, including missing/unavailable outputs')


def write_report(path, report):
    """Atomic no-clobber publication; identical reports are idempotent."""
    path = Path(path).absolute()
    payload = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError('report output must be a regular nonsymlink file')
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError('report output conflict; preserve it and choose a new path')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.resolve() != path.parent:
        raise ValueError('report parent must not traverse symlinks')
    fd, temporary = tempfile.mkstemp(prefix='.report-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError as exc:
            if path.is_symlink() or not path.is_file() or path.read_bytes() != payload:
                raise ValueError('report output conflict') from exc
    finally:
        os.unlink(temporary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--predictions', required=True, type=Path)
    parser.add_argument('--baseline-predictions', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    from .data import load_manifest
    manifest_bytes = args.manifest.read_bytes()
    manifest = load_manifest(args.manifest)
    if args.manifest.read_bytes() != manifest_bytes:
        raise ValueError('manifest changed during evaluation')
    hashes = {'manifest': hashlib.sha256(manifest_bytes).hexdigest()}
    def read_rows(path, name):
        raw = path.read_bytes()
        if raw and not raw.endswith(b'\n'):
            raise ValueError('incomplete prediction JSONL tail')
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return [json.loads(line) for line in raw.splitlines()]
    predictions = read_rows(args.predictions, 'predictions')
    baseline = read_rows(args.baseline_predictions, 'baseline_predictions') if args.baseline_predictions else None
    report = evaluate(manifest['items'], predictions, baseline_predictions=baseline)
    report['input_sha256'] = hashes
    if args.output:
        write_report(args.output, report)
    else:
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
