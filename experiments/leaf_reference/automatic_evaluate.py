"""Descriptive whole-image evaluation; no images, model imports or human regions."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from .evaluate import LABELS, evaluate, write_report

METHOD_ID = 'automatic_leaf_consistency_v1'
WORKFLOW_ID = 'automatic_leaf_whole_image_v1'
CONDITIONS = ('whole_ce', 'two_view_ce', 'two_view_js')


def _population(items):
    # Reuse the shared truth/group validator before making split-specific slices.
    evaluate(items, [])
    for item in items:
        if item.get('split') not in ('train', 'validation', 'test', 'external'):
            raise ValueError('population requires an exact split')
        if type(item.get('image_sha256')) is not str or not re.fullmatch('[0-9a-f]{64}', item['image_sha256']):
            raise ValueError('population requires exact image SHA256')
    return {item['image_id']: item for item in items}


def _scores_valid(scores, label):
    return (type(scores) is list and len(scores) == len(LABELS)
            and all(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1 for x in scores)
            and math.isclose(sum(scores), 1, abs_tol=1e-5)
            and label in LABELS and scores[LABELS.index(label)] == max(scores))


def _rows(rows, population, *, baseline=False):
    if type(rows) is not list or not rows:
        raise ValueError('at least one prediction is needed to establish condition identity')
    condition = None
    clean, seen = [], set()
    for row in rows:
        if type(row) is not dict:
            raise ValueError('prediction must be an object')
        image_id = row.get('image_id')
        if type(image_id) is not str or image_id not in population or image_id in seen:
            raise ValueError('duplicate or unexpected prediction identity')
        seen.add(image_id)
        if row.get('method_id') != METHOD_ID or row.get('condition') not in CONDITIONS:
            raise ValueError('automatic method and condition required')
        if condition is None:
            condition = row['condition']
        if row['condition'] != condition or (baseline and condition != 'two_view_ce'):
            raise ValueError('mixed condition or baseline is not two_view_ce')
        for field in ('dataset_id', 'group_id', 'image_sha256'):
            if field not in row or row[field] != population[image_id][field]:
                raise ValueError('prediction identity disagrees with population')
        if 'split' in row and row['split'] != population[image_id]['split']:
            raise ValueError('prediction split disagrees with population')
        if any(key in row for key in ('label_id', 'true_label', 'true_label_id')):
            raise ValueError('predictions must not supply evaluation truth')
        if row.get('status') not in ('valid', 'error', 'unavailable'):
            raise ValueError('unknown automatic prediction status')
        result = dict(row)
        if row['status'] == 'valid':
            if row.get('predicted_label') not in LABELS:
                raise ValueError('unknown predicted label')
            if not _scores_valid(row.get('probabilities'), row['predicted_label']):
                result.update(status='error', predicted_label=None, probabilities=None,
                              evaluation_error='invalid_probabilities')
        elif row.get('predicted_label') is not None or row.get('probabilities') is not None:
            raise ValueError('failed predictions require null label and probabilities')
        # The shared evaluator rejects other nonfinite/invalid JSON fields.
        clean.append(result)
    return condition, clean


def evaluate_automatic(items, predictions, *, baseline_predictions=None):
    """Evaluate full source/split populations, with optional two_view_ce control.

    Missing rows are failures. An entirely empty stream has no condition authority
    and is refused. Malformed scores become errors, never silently excluded rows.
    """
    population = _population(items)
    condition, clean = _rows(predictions, population)
    baseline = None
    if baseline_predictions is not None:
        _, baseline = _rows(baseline_predictions, population, baseline=True)
    grouped = defaultdict(list)
    for item in sorted(items, key=lambda item: item['image_id']):
        grouped[(item['dataset_id'], item['split'])].append(item)
    sources = {}
    for (dataset, split), selected in sorted(grouped.items()):
        ids = {item['image_id'] for item in selected}
        current_rows = [row for row in clean if row['image_id'] in ids]
        baseline_rows = [row for row in baseline if row['image_id'] in ids] if baseline is not None else None
        report = evaluate(selected, current_rows, baseline_predictions=baseline_rows)['sources'][dataset]
        if baseline is not None:
            report['paired']['macro_f1_delta'] = report['macro_f1'] - report['baseline']['macro_f1']
        sources.setdefault(dataset, {})[split] = report
    return dict(schema_version=1, workflow_id=WORKFLOW_ID, method_id=METHOD_ID,
                condition=condition, baseline_condition='two_view_ce' if baseline is not None else None,
                label_ids=list(LABELS), population_count=len(population), sources=sources,
                claim_scope='descriptive source selection; exposed test/external results exploratory',
                denominator_policy='all governed leaf images including missing, unavailable and error outputs')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--predictions', required=True, type=Path)
    parser.add_argument('--baseline-predictions', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    from .automatic_data import load_whole_image_manifest
    raw_manifest = args.manifest.read_bytes()
    manifest = load_whole_image_manifest(args.manifest, purpose='predict')
    if args.manifest.read_bytes() != raw_manifest:
        raise ValueError('manifest changed during evaluation')
    hashes = {'manifest': hashlib.sha256(raw_manifest).hexdigest()}

    def read_rows(path, name):
        raw = path.read_bytes()
        if raw and not raw.endswith(b'\n'):
            raise ValueError('incomplete prediction JSONL tail')
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return [json.loads(line) for line in raw.splitlines()]

    predictions = read_rows(args.predictions, 'predictions')
    baseline = read_rows(args.baseline_predictions, 'baseline_predictions') if args.baseline_predictions else None
    report = evaluate_automatic(manifest['items'], predictions, baseline_predictions=baseline)

    def authenticate_binding(path, name, condition):
        sidecar = path.with_suffix(path.suffix + '.binding.json')
        try:
            if sidecar.is_symlink():
                raise ValueError('unsafe binding path')
            raw = sidecar.read_bytes()
            binding = json.loads(raw)
            expected = dict(schema_version=1, method_id=METHOD_ID, condition=condition,
                            manifest_sha256=hashes['manifest'], output_sha256=hashes[name])
            if (type(binding) is not dict or type(binding.get('schema_version')) is not int
                    or any(binding.get(key) != value for key, value in expected.items())):
                raise ValueError('incomplete or conflicting prediction binding')
            checkpoint = binding.get('checkpoint_sha256')
            if type(checkpoint) is not str or re.fullmatch('[0-9a-f]{64}', checkpoint) is None:
                raise ValueError('binding checkpoint digest missing')
        except (OSError, ValueError, TypeError) as exc:
            raise ValueError('prediction binding authentication failed') from exc
        hashes[name + '_binding'] = hashlib.sha256(raw).hexdigest()
        return binding

    report['prediction_bindings'] = {
        'predictions': authenticate_binding(args.predictions, 'predictions', report['condition'])}
    if baseline is not None:
        report['prediction_bindings']['baseline_predictions'] = authenticate_binding(
            args.baseline_predictions, 'baseline_predictions', 'two_view_ce')
    report['input_sha256'] = hashes
    if args.output:
        write_report(args.output, report)
    else:
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
