"""Recompute blindfold evidence before descriptive, full-population scoring."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from .evaluate import LABELS, evaluate, write_report

METHOD_ID = 'blindfold_leaf_v1'
CONDITIONS = ('whole_ce', 'tile_ce', 'blindfold_reconstruction',
              'blindfold_discriminative', 'blindfold_combined')
ERROR_FIELDS = ('class_errors', 'tile_errors', 'context_class_errors', 'context_tile_errors')


def _vector(value, size):
    if (type(value) is not list or len(value) != size or
            any(type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1 for x in value)):
        raise ValueError('finite bounded numerical vector required')
    return value


def _close(a, b):
    return all(math.isclose(x, y, abs_tol=1e-6, rel_tol=1e-5) for x, y in zip(a, b))


def validate_errors(row, prefix=''):
    """Public numerical validator also used by the static reveal utility."""
    tiles = row.get(prefix + 'tile_errors')
    if type(tiles) is not list or len(tiles) != 16:
        raise ValueError('exact sixteen tile errors required')
    for tile in tiles:
        _vector(tile, 3)
    means = [sum(tile[c] for tile in tiles) / 16 for c in range(3)]
    saved_errors = _vector(row.get(prefix + 'class_errors'), 3)
    if not _close(saved_errors, means):
        raise ValueError('class errors disagree with equal tile means')
    # Float32 reduction ties can differ from Python means. Validate the means,
    # but rank the authoritative serialized model vector, never its recomputation.
    return saved_errors


def _validate_rows(items, rows):
    if type(rows) is not list or not rows:
        raise ValueError('nonempty rows required for condition/synthetic identity')
    population = {r['image_id']: r for r in items}
    condition, synthetic = rows[0].get('condition'), rows[0].get('synthetic')
    if condition not in CONDITIONS or type(synthetic) is not bool:
        raise ValueError('blindfold condition and exact synthetic flag required')
    for row in rows:
        if (type(row) is not dict or type(row.get('schema_version')) is not int or row['schema_version'] != 1
                or row.get('method_id') != METHOD_ID or row.get('condition') != condition
                or type(row.get('synthetic')) is not bool or row['synthetic'] != synthetic):
            raise ValueError('mixed or wrong method/condition/synthetic identity')
        item = population.get(row.get('image_id'))
        if item is None or any(row.get(k) != item.get(k) or k not in row
                               for k in ('dataset_id', 'group_id', 'image_sha256', 'split')):
            raise ValueError('prediction population identity mismatch')
        if row.get('status') not in ('valid', 'error', 'unavailable'):
            raise ValueError('unsupported prediction status')
        if row['status'] != 'valid':
            if any(row.get(k) is not None for k in ('predicted_label', 'probabilities', *ERROR_FIELDS)):
                raise ValueError('error outputs must be null')
            if type(row.get('reason')) is not str or not re.fullmatch('[a-z0-9_]{1,80}', row['reason']):
                raise ValueError('bounded error reason required')
            continue
        scores = _vector(row.get('probabilities'), 3)
        if not math.isclose(sum(scores), 1, abs_tol=1e-5):
            raise ValueError('scores must sum to one')
        if condition.startswith('blindfold_'):
            errors = validate_errors(row)
            validate_errors(row, 'context_')
            chosen = min(range(3), key=errors.__getitem__)
            exponentials = [math.exp(-(x - min(errors)) / .05) for x in errors]
            expected = [x / sum(exponentials) for x in exponentials]
            if row.get('predicted_label') != LABELS[chosen] or not _close(scores, expected):
                raise ValueError('prediction must derive only from reconstruction errors')
        elif any(row.get(k) is not None for k in ERROR_FIELDS):
            raise ValueError('CE control errors must be null')
        elif row.get('predicted_label') != LABELS[max(range(3), key=scores.__getitem__)]:
            raise ValueError('CE label must match first score argmax')
    # Shared validator rejects duplicate IDs, truth fields and nonfinite metadata.
    evaluate(items, rows)
    return condition, synthetic


def evaluate_blindfold(items, predictions, *, baseline_predictions=None):
    evaluate(items, [])
    for item in items:
        if item.get('split') not in ('train', 'validation', 'test', 'external'):
            raise ValueError('exact population split required')
        if type(item.get('image_sha256')) is not str or not re.fullmatch('[0-9a-f]{64}', item['image_sha256']):
            raise ValueError('exact image hash required')
    condition, synthetic = _validate_rows(items, predictions)
    if baseline_predictions is not None:
        baseline_condition, baseline_synthetic = _validate_rows(items, baseline_predictions)
        if baseline_condition != 'tile_ce' or baseline_synthetic != synthetic:
            raise ValueError('paired baseline must be matching synthetic tile_ce')
    groups = defaultdict(list)
    for item in sorted(items, key=lambda r:r['image_id']):
        groups[(item['dataset_id'], item['split'])].append(item)
    sources = {}
    for (source, split), selected in sorted(groups.items()):
        ids = {r['image_id'] for r in selected}
        rows = [r for r in predictions if r['image_id'] in ids]
        base = [r for r in baseline_predictions if r['image_id'] in ids] if baseline_predictions is not None else None
        metric = evaluate(selected, rows, baseline_predictions=base)['sources'][source]
        if base is not None:
            metric['paired']['macro_f1_delta'] = metric['macro_f1'] - metric['baseline']['macro_f1']
        diagnostic = None
        if condition.startswith('blindfold_'):
            valid = [r for r in rows if r['status'] == 'valid']
            differences = [abs(a-b) for r in valid for a,b in zip(r['class_errors'], r['context_class_errors'])]
            mean = sum(differences)/len(differences) if differences else None
            changes = sum(LABELS[min(range(3), key=r['context_class_errors'].__getitem__)] != r['predicted_label'] for r in valid)
            rate = changes / len(selected)
            diagnostic = dict(n_images=len(selected), n_valid=len(valid),
                mean_absolute_class_error_change=mean, mean_denominator='three errors per valid row',
                label_changes=changes, label_change_rate=rate, rate_denominator='full governed population',
                context_use_flag=bool(mean is not None and mean >= .001 and rate >= .05))
        metric['context_diagnostic'] = diagnostic
        sources.setdefault(source, {})[split] = metric
    return dict(schema_version=1, method_id=METHOD_ID, condition=condition, synthetic=synthetic,
        label_ids=list(LABELS), population_count=len(items), sources=sources,
        baseline_condition='tile_ce' if baseline_predictions is not None else None,
        claim_scope='descriptive engineering diagnostic, not mechanism success or biological proof',
        score_semantics='normalized class scores, not calibrated probabilities',
        denominator_policy='all governed images including missing/error/unavailable outputs')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'predictions', 'output'):
        parser.add_argument('--' + name, type=Path, required=name != 'output')
    parser.add_argument('--baseline-predictions', type=Path)
    args = parser.parse_args(argv)
    from .automatic_data import load_whole_image_manifest
    manifest_bytes = args.manifest.read_bytes()
    manifest = load_whole_image_manifest(args.manifest, purpose='predict')
    if args.manifest.read_bytes() != manifest_bytes:
        raise ValueError('manifest changed')
    hashes = {'manifest':hashlib.sha256(manifest_bytes).hexdigest()}
    bindings = {}
    def read(path, name):
        raw = path.read_bytes()
        if not raw.endswith(b'\n'):
            raise ValueError('incomplete prediction stream')
        rows = [json.loads(line) for line in raw.splitlines()]
        condition, synthetic = _validate_rows(manifest['items'], rows)
        binding_path = Path(str(path) + '.binding.json')
        if binding_path.is_symlink(): raise ValueError('unsafe binding')
        binding_raw = binding_path.read_bytes()
        binding = json.loads(binding_raw)
        expected = dict(method_id=METHOD_ID, condition=condition, synthetic=synthetic,
                        manifest_sha256=hashes['manifest'], output_sha256=hashlib.sha256(raw).hexdigest())
        if (type(binding) is not dict or type(binding.get('schema_version')) is not int or binding['schema_version'] != 1
                or any(binding.get(k) != v for k,v in expected.items())
                or type(binding.get('synthetic')) is not bool or synthetic != manifest.get('synthetic')
                or not re.fullmatch('[0-9a-f]{64}', str(binding.get('checkpoint_sha256')))):
            raise ValueError('completed prediction binding mismatch')
        hashes[name] = expected['output_sha256']
        hashes[name + '_binding'] = hashlib.sha256(binding_raw).hexdigest()
        bindings[name] = binding
        return rows
    predictions = read(args.predictions, 'predictions')
    baseline = read(args.baseline_predictions, 'baseline_predictions') if args.baseline_predictions else None
    report = evaluate_blindfold(manifest['items'], predictions, baseline_predictions=baseline)
    report.update(input_sha256=hashes, prediction_bindings=bindings)
    if args.output: write_report(args.output, report)
    else: print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
