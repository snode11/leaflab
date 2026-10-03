"""Truth-free matched Qwen source-validation metrics; no model/runtime imports."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

from .evaluate import LABELS, evaluate, write_report

METHOD_ID = 'qwen_leaf_lora_v1'
CONDITIONS = ('qwen_pretrained','qwen_lora')
PARSER_VERSION = 'qwen_leaf_exact_v1'
MODEL_ID = 'Qwen/Qwen3-VL-4B-Instruct'
MODEL_REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def _population(items):
    evaluate(items, [])
    for item in items:
        if (item.get('split') != 'validation' or item['dataset_id'] not in ('plantvillage','plantseg')
                or not _digest(item.get('image_sha256'))):
            raise ValueError('authenticated source validation population required')
    return {item['image_id']:item for item in items}


def _rows(items, rows):
    # Public parser is pure and lazy; do not instantiate the optional runtime.
    from .qwen_runtime import parse_label
    if type(rows) is not list or not rows or type(rows[0]) is not dict:
        raise ValueError('nonempty prediction stream required for condition identity')
    condition, synthetic = rows[0].get('condition'), rows[0].get('synthetic')
    if condition not in CONDITIONS or type(synthetic) is not bool:
        raise ValueError('exact Qwen condition/synthetic identity required')
    population = {item['image_id']:item for item in items}
    for row in rows:
        if (type(row) is not dict or type(row.get('schema_version')) is not int or row['schema_version'] != 1
                or row.get('method_id') != METHOD_ID or row.get('condition') != condition
                or type(row.get('synthetic')) is not bool or row['synthetic'] != synthetic):
            raise ValueError('mixed or wrong prediction method/condition/synthetic identity')
        identity = row.get('image_id')
        if type(identity) is not str or identity not in population:
            raise ValueError('unknown prediction image ID')
        if any(field not in row or row[field] != population[identity][field]
               for field in ('dataset_id','group_id','image_sha256','split')):
            raise ValueError('prediction identity disagrees with population')
        if (row.get('status') not in ('valid','invalid','error')
                or type(row.get('raw_text')) is not str or row.get('parser_version') != PARSER_VERSION):
            raise ValueError('exact status/raw text/parser contract required')
        parsed = parse_label(row['raw_text'])
        if ((row['status'] == 'valid' and (parsed is None or parsed != row.get('predicted_label')))
                or (row['status'] == 'invalid' and parsed is not None)):
            raise ValueError('stored label/status disagrees with exact raw-text parser')
    evaluate(items, rows)
    return condition, synthetic


def evaluate_qwen(items, predictions, *, baseline_predictions=None):
    """Missing rows fail; explicit unexpected/mixed identities never get filtered."""
    population = _population(items)
    condition, synthetic = _rows(items,predictions)
    if baseline_predictions is not None:
        base_condition, base_synthetic = _rows(items,baseline_predictions)
        if base_condition != 'qwen_pretrained' or base_synthetic != synthetic:
            raise ValueError('baseline must be matching pretrained Qwen')
    groups = defaultdict(list)
    for item in sorted(items,key=lambda row:row['image_id']):
        groups[item['dataset_id']].append(item)
    sources = {}
    for source, selected in sorted(groups.items()):
        ids = {item['image_id'] for item in selected}
        rows = [row for row in predictions if row['image_id'] in ids]
        baseline = ([row for row in baseline_predictions if row['image_id'] in ids]
                    if baseline_predictions is not None else None)
        report = evaluate(selected,rows,baseline_predictions=baseline)['sources'][source]
        if baseline is not None:
            report['paired']['macro_f1_delta'] = report['macro_f1'] - report['baseline']['macro_f1']
        sources[source] = {'validation':report}
    return dict(schema_version=1,method_id=METHOD_ID,condition=condition,synthetic=synthetic,
                parser_version=PARSER_VERSION,label_ids=list(LABELS),population_count=len(population),
                baseline_condition='qwen_pretrained' if baseline_predictions is not None else None,
                sources=sources,claim_scope='source validation is development evidence, not generalization',
                denominator_policy='all governed images, including missing, invalid and error outputs')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True,type=Path)
    parser.add_argument('--predictions',required=True,type=Path)
    parser.add_argument('--baseline-predictions',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--synthetic',action='store_true',help='Explicit generated fixture metadata only')
    args = parser.parse_args(argv)
    from .automatic_data import load_whole_image_manifest
    raw_manifest = args.manifest.read_bytes()
    # Adapter and prediction producer bind this same full train/validation file.
    # The loader enforces split/group/content separation; metrics see only validation.
    if args.synthetic:
        from .data import _items, _check_leakage
        manifest = json.loads(raw_manifest)
        if (type(manifest) is not dict or type(manifest.get('schema_version')) is not int
                or manifest['schema_version'] != 1 or manifest.get('synthetic') is not True
                or manifest.get('workflow') != 'automatic_leaf_whole_image_v1'
                or manifest.get('input_kind') != 'whole_image'):
            raise ValueError('explicit synthetic whole-image fixture required')
        # Metadata/path checks only: unlike fitting, evaluation never decodes pixels.
        manifest['items'] = _items(manifest.get('items'),manifest.get('image_root'))
        evaluate(manifest['items'],[])
        _check_leakage(manifest['items'])
        for split in ('train','validation'):
            if {r['label_id'] for r in manifest['items'] if r['split'] == split} != set(LABELS):
                raise ValueError('synthetic source requires three classes in each split')
    else:
        manifest = load_whole_image_manifest(args.manifest,purpose='train')
    if args.manifest.read_bytes() != raw_manifest:
        raise ValueError('manifest changed during load')
    source_items = manifest['items']
    if (any(item.get('dataset_id') not in ('plantvillage','plantseg')
            or item.get('split') not in ('train','validation') for item in source_items)
            or {item.get('split') for item in source_items} != {'train','validation'}):
        raise ValueError('full source train/validation manifest required')
    validation_items = [item for item in source_items if item['split'] == 'validation']
    _population(validation_items)
    if manifest.get('synthetic') is False and (len(source_items),len(validation_items)) != (718,138):
        raise ValueError('real source requires all 580 train and 138 validation images')
    hashes = {'manifest':hashlib.sha256(raw_manifest).hexdigest()}
    bindings = {}

    def read(path,name):
        raw = path.read_bytes()
        if not raw.endswith(b'\n'): raise ValueError('incomplete prediction JSONL')
        rows = [json.loads(line) for line in raw.splitlines()]
        condition, synthetic = _rows(validation_items,rows)
        sidecar = Path(str(path)+'.binding.json')
        if sidecar.is_symlink(): raise ValueError('unsafe prediction binding')
        binding_raw = sidecar.read_bytes()
        binding = json.loads(binding_raw)
        expected = dict(method_id=METHOD_ID,condition=condition,synthetic=synthetic,
                        output_sha256=hashlib.sha256(raw).hexdigest(),manifest_sha256=hashes['manifest'],
                        model_id=MODEL_ID,model_revision=MODEL_REVISION,
                        parser_version=PARSER_VERSION,labels=list(LABELS))
        if (type(binding) is not dict or type(binding.get('schema_version')) is not int or binding['schema_version'] != 1
                or any(binding.get(k) != v for k,v in expected.items()) or type(binding.get('synthetic')) is not bool
                or type(manifest.get('synthetic')) is not bool or synthetic != manifest['synthetic']
                or not _digest(binding.get('prompt_sha256')) or not _digest(binding.get('snapshot_sha256'))
                or type(binding.get('code_sha256s')) is not dict or not binding['code_sha256s']
                or any(type(k) is not str or not _digest(v) for k,v in binding['code_sha256s'].items())):
            raise ValueError('completed prediction binding mismatch')
        if ('adapter_sha256' not in binding or (condition == 'qwen_pretrained' and binding['adapter_sha256'] is not None)
                or (condition == 'qwen_lora' and not _digest(binding['adapter_sha256']))):
            raise ValueError('condition/adapter binding mismatch')
        hashes[name] = expected['output_sha256']
        hashes[name+'_binding'] = hashlib.sha256(binding_raw).hexdigest()
        bindings[name] = binding
        return rows

    predictions = read(args.predictions,'predictions')
    baseline = read(args.baseline_predictions,'baseline_predictions') if args.baseline_predictions else None
    if baseline is not None:
        for field in ('model_id','model_revision','snapshot_sha256','prompt_sha256','code_sha256s'):
            if bindings['predictions'][field] != bindings['baseline_predictions'][field]:
                raise ValueError('paired producer identities differ')
    report = evaluate_qwen(validation_items,predictions,baseline_predictions=baseline)
    report.update(input_sha256=hashes,prediction_bindings=bindings)
    if args.output: write_report(args.output,report)
    else: print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
