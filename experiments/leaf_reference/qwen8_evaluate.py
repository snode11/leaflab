"""Authenticated leaf-only Qwen8B panels; no images, checkpoints or ML imports.

The producer authenticates snapshot and adapter loading. Evaluation authenticates
its completed byte receipt against the exact admitted cohort and frozen parser.
Previously exposed evaluation panels are descriptive, never a new blind test.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path

from .evaluate import LABELS, evaluate, write_report
from .investigator_gpu_evaluate import load_prediction_manifest, _digest
from .qwen8_runtime import PARSER_VERSION, PROMPT_SHA256, parse_label
from .student_evaluate import _bytes, _json

METHOD_ID = 'qwen8b_leaf_lora_v1'
CONDITIONS = ('qwen8b_pretrained', 'qwen8b_lora')
MODEL_ID = 'Qwen/Qwen3-VL-8B-Instruct'
MODEL_REVISION = '0c351dd01ed87e9c1b53cbc748cba10e6187ff3b'


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_qwen8_manifest(manifest_path, *, scope='validation', source_manifest_path=None, synthetic=False):
    """Return (normalized document, authority); full source ancestry is mandatory."""
    if source_manifest_path is None:
        raise ValueError('original full source manifest required for Qwen8B ancestry')
    return load_prediction_manifest(manifest_path, scope=scope,
        source_manifest_path=source_manifest_path, synthetic=synthetic)


def _read_predictions(path, document, authority, synthetic):
    raw = _bytes(path)
    side = _bytes(str(path)+'.binding.json')
    binding = _json(side)
    expected = dict(authority, method_id=METHOD_ID, model_id=MODEL_ID,
        model_revision=MODEL_REVISION, labels=list(LABELS), parser_version=PARSER_VERSION,
        prompt_sha256=PROMPT_SHA256, output_sha256=_sha(raw))
    if (type(binding) is not dict or type(binding.get('schema_version')) is not int
            or binding['schema_version'] != 1 or binding.get('synthetic') is not synthetic
            or binding.get('condition') not in CONDITIONS
            or any(binding.get(k) != v for k,v in expected.items())
            or not _digest(binding.get('snapshot_sha256'))):
        raise ValueError('completed Qwen8B prediction/source/runtime binding mismatch')
    condition = binding['condition']
    if ('adapter_sha256' not in binding
            or (condition == CONDITIONS[0] and binding['adapter_sha256'] is not None)
            or (condition == CONDITIONS[1] and not _digest(binding['adapter_sha256']))):
        raise ValueError('Qwen8B condition/selected adapter mismatch')
    codes = binding.get('code_sha256s')
    if type(codes) is not dict or not codes or any(type(k) is not str or not k or not _digest(v) for k,v in codes.items()):
        raise ValueError('producer code digests required')
    if raw and not raw.endswith(b'\n'):
        raise ValueError('incomplete prediction JSONL')
    rows = [_json(line) for line in raw.splitlines()]
    population = {r['image_id']:r for r in document['items']}
    for row in rows:
        if (type(row) is not dict or type(row.get('schema_version')) is not int or row['schema_version'] != 1
                or row.get('method_id') != METHOD_ID or row.get('condition') != condition
                or row.get('synthetic') is not synthetic or type(row.get('image_id')) is not str
                or row['image_id'] not in population or 'truth' in row):
            raise ValueError('prediction method/condition/identity mismatch')
        item = population[row['image_id']]
        if any(row.get(k) != item[k] for k in ('dataset_id','split','group_id','image_sha256')):
            raise ValueError('prediction differs from governed population')
        if row.get('parser_version') != PARSER_VERSION or type(row.get('raw_text')) is not str:
            raise ValueError('exact raw text/parser required')
        status = row.get('status')
        parsed = parse_label(row['raw_text'])
        if status == 'error':
            if row['raw_text'] != '' or type(row.get('error')) is not str or not row['error'].strip():
                raise ValueError('explicit error diagnostic and empty raw output required')
        elif status in ('valid','invalid'):
            if (row.get('error') is not None or row.get('predicted_label') != parsed
                    or (status == 'valid') != (parsed is not None)):
                raise ValueError('stored label/status differs from exact raw parser')
        else:
            raise ValueError('valid/invalid/error status required')
    # Shared validation rejects duplicates, truth fields and non-null failure labels.
    evaluate(document['items'], rows)
    return rows, binding, dict(predictions=_sha(raw), prediction_binding=_sha(side))


def evaluate_qwen8(manifest_path, predictions_path, output_path, *, baseline_predictions=None,
                   scope='validation', source_manifest_path=None, synthetic=False):
    document, authority = load_qwen8_manifest(manifest_path, scope=scope,
        source_manifest_path=source_manifest_path, synthetic=synthetic)
    rows, binding, hashes = _read_predictions(predictions_path, document, authority, synthetic)
    baseline = None
    bindings = {'predictions':binding}
    if baseline_predictions is not None:
        baseline, before_binding, before_hashes = _read_predictions(baseline_predictions, document, authority, synthetic)
        if binding['condition'] != CONDITIONS[1] or before_binding['condition'] != CONDITIONS[0]:
            raise ValueError('paired comparison requires LoRA versus pretrained Qwen8B')
        for key in ('model_id','model_revision','snapshot_sha256','prompt_sha256','parser_version','code_sha256s'):
            if binding[key] != before_binding[key]:
                raise ValueError('paired producer identities differ')
        hashes.update(baseline_predictions=before_hashes['predictions'],baseline_binding=before_hashes['prediction_binding'])
        bindings['baseline_predictions'] = before_binding
    items = document['items']
    metrics = evaluate(items, rows, baseline_predictions=baseline)['sources']
    datasets = {}
    for source, metric in metrics.items():
        split = next(item['split'] for item in items if item['dataset_id']==source)
        if baseline is not None:
            metric['paired']['macro_f1_delta'] = metric['macro_f1']-metric['baseline']['macro_f1']
        datasets[source] = {split:metric}
    counts = Counter(row['status'] for row in rows)
    status_counts = {key:counts[key] for key in ('valid','invalid','error')}
    status_counts['missing'] = len(items)-len(rows)
    report = dict(schema_version=1, method_id=METHOD_ID, condition=binding['condition'],
        scope=scope, synthetic=synthetic, label_ids=list(LABELS), parser_version=PARSER_VERSION,
        population_count=len(items), prediction_count=len(rows), complete=len(rows)==len(items),
        status_counts=status_counts, datasets=datasets, prediction_bindings=bindings,
        baseline_condition=CONDITIONS[0] if baseline is not None else None,
        baseline_complete=len(baseline)==len(items) if baseline is not None else None,
        input_sha256=dict(hashes, **authority),
        dataset_claims={s:('same-dataset held-out PlantSeg test; previously exposed' if s=='plantseg' else
            'external dataset; previously exposed') if scope=='external' else
            'selection-exposed source validation' for s in datasets},
        claim_scope=('selection-exposed source validation; development evidence only' if scope=='validation' else
            'previously exposed project cohort; not new blind confirmation; dataset panels not pooled'),
        denominator_policy='all governed images including missing, invalid and error outputs')
    write_report(output_path, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest','source-manifest','predictions','output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--baseline-predictions', type=Path)
    parser.add_argument('--scope', choices=('validation','external'), default='validation')
    parser.add_argument('--synthetic', action='store_true')
    args = parser.parse_args(argv)
    evaluate_qwen8(args.manifest, args.predictions, args.output,
        baseline_predictions=args.baseline_predictions, scope=args.scope,
        source_manifest_path=args.source_manifest, synthetic=args.synthetic)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
