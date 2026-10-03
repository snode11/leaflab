"""Authenticated source-only student gate and descriptive evaluation.

The gate is a recomputed decision, not a permission boolean. Checkpoint loading
is lazy, CPU-only and weights-only; no model is constructed and no image decoded.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re

from .evaluate import LABELS, evaluate, _measure, write_report

METHOD_ID = 'blindfold_student_v1'
CONDITION = 'blindfold_student'
POLICY = 'complete_source_validation_pooled_macro_f1_teacher_strictly_gt_whole_v1'


def _bytes(path):
    path = Path(path).absolute()
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError('input must be a regular file without symlink traversal')
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or len(raw) != after.st_size:
        raise ValueError('input changed during read')
    return raw


def _sha(path):
    return hashlib.sha256(_bytes(path)).hexdigest()


def _json(raw):
    def pairs(entries):
        result = {}
        for key, value in entries:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('nonfinite JSON value')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def _canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))


def _manifests(manifest_path, prediction_manifest_path, synthetic):
    from .automatic_data import load_whole_image_manifest
    from .data import _items, _check_leakage
    if type(synthetic) is not bool:
        raise ValueError('exact synthetic flag required')
    documents, hashes = [], []
    for path, purpose in ((manifest_path, 'train'), (prediction_manifest_path, 'predict')):
        raw = _bytes(path); document = _json(raw)
        if (type(document) is not dict or type(document.get('schema_version')) is not int
                or document['schema_version'] != 1 or document.get('synthetic') is not synthetic
                or document.get('labels') != list(LABELS)
                or document.get('workflow') != 'automatic_leaf_whole_image_v1'
                or document.get('input_kind') != 'whole_image'):
            raise ValueError('explicit matching whole-image manifest required')
        if synthetic:
            document['items'] = _items(document.get('items'), document.get('image_root'))
            evaluate(document['items'], [])
            _check_leakage(document['items'])
        else:
            document = load_whole_image_manifest(path, purpose=purpose)
        if _bytes(path) != raw:
            raise ValueError('manifest changed during validation')
        documents.append(document); hashes.append(hashlib.sha256(raw).hexdigest())
    source, validation = documents
    items = source['items']
    if any(x['dataset_id'] not in ('plantvillage', 'plantseg') or
           x['split'] not in ('train', 'validation') for x in items):
        raise ValueError('full source train/validation ancestry required')
    for split in ('train', 'validation'):
        if {x['label_id'] for x in items if x['split'] == split} != set(LABELS):
            raise ValueError('full source must contain all three classes in both splits')
    expected = [x for x in items if x['split'] == 'validation']
    if validation['items'] != expected:
        raise ValueError('prediction population must exactly equal full source validation')
    for key in ('image_root', 'workflow', 'input_kind', 'labels', 'source_cohort', 'source_cohort_sha256'):
        if source.get(key) != validation.get(key):
            raise ValueError('source/validation ancestry differs')
    if not synthetic:
        left, right = dict(source['admission']), dict(validation['admission'])
        if left.pop('role') != 'source' or right.pop('role') != 'validation' or left != right:
            raise ValueError('source/validation admission differs')
        if (len(items), len(expected)) != (718, 138):
            raise ValueError('all 580 training and 138 validation images required')
    return expected, hashes


def _checkpoint(path, condition, source_hash, synthetic):
    import torch
    from .blindfold_train import _checkpoint as validate_checkpoint
    raw = _bytes(path)
    try:
        saved = torch.load(io.BytesIO(raw), map_location='cpu', weights_only=True)
    except Exception as exc:
        raise ValueError('unreadable selected checkpoint') from exc
    if type(saved) is not dict:
        raise ValueError('selected checkpoint must be an object')
    validate_checkpoint(saved, synthetic)
    config = saved['binding']['config']
    expected = dict(condition=condition, learning_rate=.001,
                    image_size=224, threads=2, seed=20260921, weight_decay=.0001)
    if (saved['condition'] != condition or saved['binding'].get('manifest_sha256') != source_hash
            or any(config.get(k) != v or type(config.get(k)) is not type(v) for k,v in expected.items())
            or type(config.get('epochs')) is not int or config['epochs'] < 1
            or type(config.get('batch_size')) is not int or not 1 <= config['batch_size'] <= 16
            or (not synthetic and config['batch_size'] != 16)
            or (not synthetic and config['epochs'] != 10)
            or type(saved.get('selected_epoch')) is not int
            or not 1 <= saved['selected_epoch'] <= config['epochs']):
        raise ValueError('selected checkpoint condition/source/frozen recipe mismatch')
    return saved, hashlib.sha256(raw).hexdigest()


def _blindfold_rows(path, items, condition, synthetic, validation_hash, checkpoint_hash, saved):
    from .blindfold_evaluate import _validate_rows
    raw = _bytes(path)
    if not raw.endswith(b'\n'):
        raise ValueError('incomplete prediction stream')
    rows = [_json(line) for line in raw.splitlines()]
    actual_condition, actual_synthetic = _validate_rows(items, rows)
    if (actual_condition != condition or actual_synthetic is not synthetic
            or len(rows) != len(items) or any(r['status'] != 'valid' for r in rows)):
        raise ValueError('gate requires complete valid teacher and baseline populations')
    sidecar_raw = _bytes(Path(str(path)+'.binding.json')); binding = _json(sidecar_raw)
    expected = dict(schema_version=1, method_id='blindfold_leaf_v1', condition=condition,
        synthetic=synthetic, checkpoint_sha256=checkpoint_hash, manifest_sha256=validation_hash,
        output_sha256=hashlib.sha256(raw).hexdigest(), code_sha256s=saved['binding']['code_sha256s'])
    if type(binding) is not dict or any(_canonical(binding.get(k)) != _canonical(v) for k,v in expected.items()):
        raise ValueError('completed prediction/checkpoint binding mismatch')
    return rows, expected['output_sha256'], hashlib.sha256(sidecar_raw).hexdigest()


def _pooled(items, rows):
    # Source-qualified group identities avoid collapsing equal local group names.
    scoped = [dict(x, group_id=x['dataset_id']+'::'+x['group_id']) for x in items]
    return _measure(scoped, {r['image_id']:r for r in rows})[0]


def build_student_gate(*, manifest_path, prediction_manifest_path, teacher_predictions,
                       baseline_predictions, teacher_checkpoint, baseline_checkpoint, synthetic=False):
    items, (source_hash, validation_hash) = _manifests(manifest_path, prediction_manifest_path, synthetic)
    references = dict(source_manifest=manifest_path, validation_manifest=prediction_manifest_path,
        teacher_predictions=teacher_predictions, baseline_predictions=baseline_predictions,
        teacher_checkpoint=teacher_checkpoint, baseline_checkpoint=baseline_checkpoint)
    hashes = dict(source_manifest=source_hash, validation_manifest=validation_hash)
    streams, configs = {}, []
    for name, condition in (('teacher', 'blindfold_combined'), ('baseline', 'whole_ce')):
        saved, checkpoint_hash = _checkpoint(references[name+'_checkpoint'], condition, source_hash, synthetic)
        rows, prediction_hash, binding_hash = _blindfold_rows(references[name+'_predictions'], items,
            condition, synthetic, validation_hash, checkpoint_hash, saved)
        configs.append({k:v for k,v in saved['binding']['config'].items() if k != 'condition'})
        streams[name] = rows
        hashes.update({name+'_checkpoint':checkpoint_hash, name+'_predictions':prediction_hash,
                       name+'_binding':binding_hash})
    if configs[0] != configs[1]:
        raise ValueError('teacher and whole-image fit recipes differ')
    pooled = {name:_pooled(items, rows) for name,rows in streams.items()}
    source_reports = {name:evaluate(items,rows)['sources'] for name,rows in streams.items()}
    per_source = {source:{name:value[source] for name,value in source_reports.items()}
                  for source in source_reports['teacher']}
    eligible = pooled['teacher']['macro_f1'] > pooled['baseline']['macro_f1']
    return dict(schema_version=1, method_id=METHOD_ID, policy=POLICY, synthetic=synthetic,
        eligible=eligible, decision_reason='teacher_strictly_better' if eligible else 'teacher_not_strictly_better',
        label_ids=list(LABELS), population_count=len(items), pooled=pooled, per_source=per_source,
        input_hashes=hashes, references={k:str(Path(v).absolute()) for k,v in references.items()},
        claim_scope='source-validation eligibility only; not deployment or generalization evidence')


def load_student_gate(gate_path, *, manifest_path, prediction_manifest_path, teacher_checkpoint, synthetic=False):
    """Recompute all authority and metrics, refusing edited or stale decisions."""
    gate = _json(_bytes(gate_path))
    refs = gate.get('references', {}) if type(gate) is dict else {}
    required = {'source_manifest','validation_manifest','teacher_predictions','baseline_predictions',
                'teacher_checkpoint','baseline_checkpoint'}
    if type(refs) is not dict or set(refs) != required or any(type(p) is not str or not Path(p).is_absolute() for p in refs.values()):
        raise ValueError('exact absolute gate references required')
    for key,path in [('source_manifest',manifest_path),('validation_manifest',prediction_manifest_path),
                     ('teacher_checkpoint',teacher_checkpoint)]:
        if str(Path(path).absolute()) != refs[key]:
            raise ValueError('caller inputs differ from gate references')
    expected = build_student_gate(manifest_path=manifest_path, prediction_manifest_path=prediction_manifest_path,
        teacher_checkpoint=teacher_checkpoint, baseline_checkpoint=Path(refs['baseline_checkpoint']),
        teacher_predictions=Path(refs['teacher_predictions']), baseline_predictions=Path(refs['baseline_predictions']),
        synthetic=synthetic)
    if _canonical(gate) != _canonical(expected):
        raise ValueError('gate changed or no longer authenticates to its evidence')
    return expected


def _student_rows(items, rows, synthetic):
    from .blindfold_evaluate import _validate_rows
    evaluate(items, rows)
    adapted = []
    for row in rows:
        if (row.get('method_id') != METHOD_ID or row.get('condition') != CONDITION
                or row.get('synthetic') is not synthetic
                or any(k in row for k in ('class_errors','tile_errors','context_class_errors','context_tile_errors'))):
            raise ValueError('student prediction identity differs')
        adapted.append(dict(row, method_id='blindfold_leaf_v1', condition='whole_ce'))
    if adapted:
        _validate_rows(items, adapted)


def _paired(items, rows, baseline):
    left = {r['image_id']:r for r in rows}; right = {r['image_id']:r for r in baseline}
    result = dict(n_images=len(items), repaired=0, harmed=0, both_correct=0, both_wrong=0)
    for item in items:
        after = left.get(item['image_id'], {}).get('predicted_label') == item['label_id']
        before = right.get(item['image_id'], {}).get('predicted_label') == item['label_id']
        key = 'both_correct' if after and before else 'harmed' if before else 'repaired' if after else 'both_wrong'
        result[key] += 1
    result['accuracy_delta'] = (result['repaired'] - result['harmed']) / len(items)
    result['macro_f1_delta'] = _pooled(items,rows)['macro_f1'] - _pooled(items,baseline)['macro_f1']
    return result


def evaluate_student(items, predictions, *, teacher_predictions, baseline_predictions, synthetic=False):
    """Use the entire validation denominator, even for missing/error student rows."""
    from .blindfold_evaluate import _validate_rows
    if type(synthetic) is not bool or any(x.get('split') != 'validation' or
            x.get('dataset_id') not in ('plantvillage','plantseg') for x in items):
        raise ValueError('exact source validation population required')
    _student_rows(items,predictions,synthetic)
    for rows,condition in ((teacher_predictions,'blindfold_combined'),(baseline_predictions,'whole_ce')):
        if _validate_rows(items,rows) != (condition,synthetic) or len(rows) != len(items) or any(r['status']!='valid' for r in rows):
            raise ValueError('complete matching gate comparator required')
    streams=dict(student=predictions,teacher=teacher_predictions,baseline=baseline_predictions)
    pooled={name:_pooled(items,rows) for name,rows in streams.items()}
    per_source={}
    for source in sorted({r['dataset_id'] for r in items}):
        selected=[r for r in items if r['dataset_id']==source]; ids={r['image_id'] for r in selected}
        per_source[source]={name:_pooled(selected,[r for r in rows if r['image_id'] in ids]) for name,rows in streams.items()}
    meets=(pooled['student']['macro_f1'] >= pooled['baseline']['macro_f1'] and
           pooled['student']['macro_f1'] >= pooled['teacher']['macro_f1'] - .01)
    return dict(schema_version=1, method_id=METHOD_ID, condition=CONDITION, synthetic=synthetic,
        status='complete', label_ids=list(LABELS), population_count=len(items), pooled=pooled, per_source=per_source,
        paired={name:_paired(items,predictions,rows) for name,rows in streams.items() if name!='student'},
        performance_criterion_met=meets, criterion_metric='pooled_source_validation_macro_f1',
        performance_criterion='student macro-F1 >= whole and >= teacher - 0.01',
        cpu_latency=None, deployment_qualification='pending_matched_cpu_measurement',
        denominator_policy='full governed validation population including missing/error outputs',
        claim_scope='source-validation descriptive performance only; no deployment/generalization claim')


def validate_student_receipt(receipt_path, *, gate, gate_path):
    """Authenticate every declared selected/cache/prediction artifact; no repair."""
    from .student_train import student_recipe, code_hashes, ARTIFACTS
    receipt = _json(_bytes(receipt_path))
    if type(receipt) is not dict or type(receipt.get('recipe')) is not dict:
        raise ValueError('student receipt/recipe object required')
    recipe = receipt['recipe']
    expected_recipe=student_recipe(epochs=recipe.get('epochs'),batch_size=recipe.get('batch_size'),
        device=recipe.get('device'),synthetic=gate['synthetic'])
    identity=dict(schema_version=1,method_id=METHOD_ID,condition=CONDITION,synthetic=gate['synthetic'],
        gate_sha256=_sha(gate_path),teacher_sha256=gate['input_hashes']['teacher_checkpoint'],
        source_manifest_sha256=gate['input_hashes']['source_manifest'],
        validation_manifest_sha256=gate['input_hashes']['validation_manifest'],recipe=expected_recipe,
        code_sha256s=code_hashes())
    status='complete' if gate['eligible'] else 'skipped'
    if (set(receipt) != set(identity)|{'status','artifacts'}
            or any(_canonical(receipt.get(k)) != _canonical(v) for k,v in identity.items())
            or receipt.get('status') != status or type(receipt.get('artifacts')) is not dict
            or set(receipt['artifacts']) != (set(ARTIFACTS) if gate['eligible'] else set())):
        raise ValueError('student receipt identity/status/artifact contract differs')
    root=Path(receipt_path).absolute().parent
    for name,digest in receipt['artifacts'].items():
        if type(digest) is not str or re.fullmatch('[0-9a-f]{64}',digest) is None or _sha(root/name)!=digest:
            raise ValueError('student artifact hash differs')
    if status=='complete':
        import torch
        from .blindfold import method_config, ENCODER_SHA256
        from .student_train import _cache_rows
        cache=_json(_bytes(root/'teacher_scores.json'))
        cache_binding=dict(identity,encoder_sha256=None if gate['synthetic'] else ENCODER_SHA256,
                           transform_config=method_config())
        source=_json(_bytes(Path(gate['references']['source_manifest'])))
        train=sorted((x for x in source['items'] if x['split']=='train'),key=lambda x:x['image_id'])
        _cache_rows(cache,cache_binding,[{'item':x} for x in train])
        try:
            selected=torch.load(io.BytesIO(_bytes(root/'selected.pt')),map_location='cpu',weights_only=True)
        except Exception as exc:
            raise ValueError('unreadable student selected checkpoint') from exc
        fit_binding=dict(cache_binding,cache_sha256=receipt['artifacts']['teacher_scores.json'])
        if type(selected) is not dict or _canonical(selected.get('binding')) != _canonical(fit_binding):
            raise ValueError('student selected checkpoint ancestry differs')
        history=_json(_bytes(root/'history.json'))
        if (type(history) is not dict or history.get('method_id')!=METHOD_ID or history.get('condition')!=CONDITION
                or history.get('synthetic') is not gate['synthetic'] or history.get('recipe')!=recipe
                or history.get('epochs_done')!=recipe['epochs']):
            raise ValueError('student history identity differs')
        binding=_json(_bytes(root/'predictions.jsonl.binding.json'))
        expected={k:v for k,v in identity.items() if k!='validation_manifest_sha256'}
        expected.update(manifest_sha256=identity['validation_manifest_sha256'],
            checkpoint_sha256=receipt['artifacts']['selected.pt'],output_sha256=receipt['artifacts']['predictions.jsonl'])
        if _canonical(binding)!=_canonical(expected):
            raise ValueError('student prediction binding differs')
    return receipt


def evaluate_student_receipt(*, manifest_path, prediction_manifest_path, receipt_path, gate_path, synthetic=False):
    document=_json(_bytes(gate_path)); refs=document.get('references',{})
    gate=load_student_gate(gate_path,manifest_path=manifest_path,prediction_manifest_path=prediction_manifest_path,
                          teacher_checkpoint=Path(refs.get('teacher_checkpoint','')),synthetic=synthetic)
    receipt=validate_student_receipt(receipt_path,gate=gate,gate_path=gate_path)
    if receipt['status']=='skipped':
        report=dict(schema_version=1,method_id=METHOD_ID,condition=CONDITION,synthetic=synthetic,status='skipped',
            decision_reason=gate['decision_reason'],population_count=gate['population_count'],
            performance_criterion_met=None,criterion_metric='pooled_source_validation_macro_f1',
            cpu_latency=None,deployment_qualification='not_evaluated_gate_skipped')
    else:
        items,_=_manifests(manifest_path,prediction_manifest_path,synthetic)
        raw=_bytes(Path(receipt_path).parent/'predictions.jsonl')
        if not raw.endswith(b'\n'): raise ValueError('incomplete student prediction stream')
        rows=[_json(line) for line in raw.splitlines()]
        comparators={name:[_json(line) for line in _bytes(Path(refs[name+'_predictions'])).splitlines()]
                     for name in ('teacher','baseline')}
        report=evaluate_student(items,rows,teacher_predictions=comparators['teacher'],
                                baseline_predictions=comparators['baseline'],synthetic=synthetic)
    report.update(input_hashes=dict(gate['input_hashes'],gate=_sha(gate_path),receipt=_sha(receipt_path)),
                  student_artifacts=receipt['artifacts'])
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    gate = commands.add_parser('gate')
    for name in ('manifest','prediction-manifest','teacher-predictions','baseline-predictions',
                 'teacher-checkpoint','baseline-checkpoint','output'):
        gate.add_argument('--'+name, type=Path, required=True)
    gate.add_argument('--synthetic', action='store_true')
    evaluation=commands.add_parser('evaluate')
    for name in ('manifest','prediction-manifest','receipt','gate','output'):
        evaluation.add_argument('--'+name,type=Path,required=True)
    evaluation.add_argument('--synthetic',action='store_true')
    args = vars(parser.parse_args(argv)); command=args.pop('command'); output=args.pop('output')
    args['manifest_path']=args.pop('manifest'); args['prediction_manifest_path']=args.pop('prediction_manifest')
    if command=='evaluate':
        args['receipt_path']=args.pop('receipt'); args['gate_path']=args.pop('gate')
    report=build_student_gate(**args) if command=='gate' else evaluate_student_receipt(**args)
    write_report(output,report)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
