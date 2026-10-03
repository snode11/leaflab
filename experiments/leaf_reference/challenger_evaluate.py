"""Source-validation Challenger diagnostics, not independent test evidence."""
from collections import Counter
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time

from .evaluate import LABELS, evaluate, _measure, write_report
from .student_evaluate import _bytes

METHOD_ID = 'leaf_challenger_evaluation_v1'
CONDITIONS = ('preview', 'detail', 'fusion', 'correction')


def _validate_rows(items, rows):
    evaluate(items, [])
    if any(r.get('split') != 'validation' or r['dataset_id'] not in ('plantseg','plantvillage') for r in items):
        raise ValueError('source validation only; training/heldout rows prohibited')
    if type(rows) is not list:
        raise ValueError('prediction list required')
    population = {r['image_id']:r for r in items}
    seen = set()
    for row in rows:
        if (type(row) is not dict or type(row.get('schema_version')) is not int or row['schema_version'] != 1
                or row.get('method_id') != METHOD_ID or row.get('labels') != list(LABELS)
                or type(row.get('image_id')) is not str or row['image_id'] not in population
                or row['image_id'] in seen
                or any(k in row for k in ('label_id','truth','true_label','true_label_id'))):
            raise ValueError('prediction identity/labels differ')
        seen.add(row['image_id'])
        if any(row.get(k) != population[row['image_id']].get(k) for k in ('dataset_id','group_id','split','image_sha256')):
            raise ValueError('prediction authority differs')
        if row.get('status') == 'error':
            if row.get('conditions') is not None or type(row.get('error')) is not str or not row['error'].strip():
                raise ValueError('explicit error with null conditions required')
            continue
        if (row.get('status') != 'valid' or row.get('error') is not None
                or type(row.get('conditions')) is not dict or set(row['conditions']) != set(CONDITIONS)):
            raise ValueError('all four valid condition outputs required')
        for decision in row['conditions'].values():
            if type(decision) is not dict:
                raise ValueError('condition decision required')
            p = decision.get('probabilities')
            if (type(p) is not list or len(p) != len(LABELS)
                    or any(type(v) not in (int,float) or not math.isfinite(v) or not 0 <= v <= 1 for v in p)
                    or not math.isclose(sum(p),1.,rel_tol=0.,abs_tol=1e-6)
                    or decision.get('predicted_label') != LABELS[p.index(max(p))]):
                raise ValueError('finite normalized probabilities and first-label argmax required')


def _equal_group(items, predictions):
    """Each source-qualified observed group contributes total weight one."""
    sizes = Counter((r['dataset_id'],r['group_id']) for r in items)
    cm = [[0.]*4 for _ in LABELS]
    for item in items:
        label = predictions.get(item['image_id'],{}).get('predicted_label')
        cm[LABELS.index(item['label_id'])][LABELS.index(label) if label is not None else 3] += 1/sizes[(item['dataset_id'],item['group_id'])]
    per_class = {}
    for i,label in enumerate(LABELS):
        tp=cm[i][i];fp=sum(r[i] for r in cm)-tp;support=sum(cm[i]);fn=support-tp
        per_class[label]=dict(support_weight=support,precision=tp/(tp+fp) if tp+fp else 0.,
            recall=tp/support if support else 0.,f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.)
    return dict(n_groups=len(sizes),accuracy=sum(cm[i][i] for i in range(3))/len(sizes),
        macro_f1=sum(r['f1'] for r in per_class.values())/3,per_class=per_class,
        confusion_columns=[*LABELS,'__unavailable__'],confusion_matrix=cm,
        weighting='one total weight per observed dataset/group; not image-weighted')


def _paired(items, after, before):
    counts=dict(repaired=0,harmed=0,both_correct=0,both_wrong=0)
    for item in items:
        a=after.get(item['image_id'],{}).get('predicted_label')==item['label_id']
        b=before.get(item['image_id'],{}).get('predicted_label')==item['label_id']
        counts['both_correct' if a and b else 'repaired' if a else 'harmed' if b else 'both_wrong']+=1
    return dict(counts,n_images=len(items),accuracy_delta=(counts['repaired']-counts['harmed'])/len(items),
        macro_f1_delta=_measure(items,after)[0]['macro_f1']-_measure(items,before)[0]['macro_f1'])


def summarize_challenger(items, rows):
    """Pure independent truth join; missing/errors fail all four denominators."""
    _validate_rows(items,rows)
    streams={name:{r['image_id']:dict(image_id=r['image_id'],status=r['status'],
        predicted_label=r['conditions'][name]['predicted_label'] if r['status']=='valid' else None)
        for r in rows} for name in CONDITIONS}
    qualified=[dict(r,group_id=r['dataset_id']+'::'+r['group_id']) for r in items]
    conditions={}
    for name,predictions in streams.items():
        sources={}
        for source in sorted({r['dataset_id'] for r in items}):
            selected=[r for r in items if r['dataset_id']==source]
            sources[source]=_measure(selected,predictions)[0]
            sources[source]['equal_group']=_equal_group(selected,predictions)
            for reference in ('preview','fusion'):
                sources[source]['paired_vs_'+reference]=_paired(selected,predictions,streams[reference])
        conditions[name]=dict(pooled=_measure(qualified,predictions)[0],sources=sources,
            equal_group=_equal_group(items,predictions),
            paired_vs_preview=_paired(items,predictions,streams['preview']),
            paired_vs_fusion=_paired(items,predictions,streams['fusion']))
    oracle=sum(any(streams[c].get(r['image_id'],{}).get('predicted_label')==r['label_id']
                   for c in ('preview','detail')) for r in items)
    return dict(schema_version=1,method_id=METHOD_ID,label_ids=list(LABELS),population_count=len(items),
        prediction_count=len(rows),complete=len(rows)==len(items),conditions=conditions,
        oracle_diagnostic=dict(correct_count=oracle,n_images=len(items),accuracy=oracle/len(items),
            deployed=False,definition='label-informed preview-or-detail correctness ceiling; diagnostic only'),
        denominator_policy='all governed validation images; errors and missing rows fail every condition',
        claim_scope='selection-exposed source validation; fixed ImageNet features/head-only feasibility; no independent test or causal claim')


def _sha(path):
    return hashlib.sha256(_bytes(path)).hexdigest()


def evaluate_challenger(cache_path, checkpoint_path, output_dir, *, synthetic=False):
    """Evaluate all validation feature rows once; publish binding last, never overwrite.

    No images are read here. Latency measures cached-feature heads only, excluding
    the ten encoder passes required by this fixed-feature feasibility method.
    """
    if type(synthetic) is not bool:
        raise ValueError('exact synthetic flag required')
    output = Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve() != output:
        raise ValueError('fresh nonsymlink output directory required')
    from .challenger_features import load_feature_cache
    from .challenger_train import load_challenger
    from .challenger import decide
    cache,binding = load_feature_cache(cache_path,synthetic=synthetic)
    items=cache['items']
    if any(r['split'] not in ('train','validation') or r['dataset_id'] not in ('plantseg','plantvillage') for r in items):
        raise ValueError('source-only cache required; heldout rows prohibited')
    indices=[i for i,r in enumerate(items) if r['split']=='validation']
    validation=[items[i] for i in indices]
    _validate_rows(validation,[])
    model,metadata = load_challenger(checkpoint_path)
    fields=('cache_sha256','source_manifest_sha256','source_items_sha256','encoder_sha256','labels')
    hashes=dict(cache_sha256=_sha(cache_path),checkpoint_sha256=_sha(checkpoint_path))
    if (metadata.get('schema_version') != 1 or metadata.get('method_id') != 'leaf_challenger_heads_v1'
            or metadata.get('complete') is not True or metadata.get('synthetic') is not synthetic
            or binding.get('synthetic') is not synthetic or metadata.get('labels') != list(LABELS)
            or any(metadata.get(k) != binding.get(k) for k in fields)
            or any(metadata.get(k) != v for k,v in hashes.items())):
        raise ValueError('cache/checkpoint/source/label ancestry mismatch')
    import torch
    model.cpu().eval()
    old_threads=torch.get_num_threads();torch.set_num_threads(2)
    rows=[];started=time.perf_counter()
    try:
        with torch.inference_mode():
            for index in indices:
                item=items[index]
                row=dict(schema_version=1,method_id=METHOD_ID,labels=list(LABELS),synthetic=synthetic,
                    **{k:item[k] for k in ('image_id','dataset_id','group_id','split','image_sha256')})
                tick=time.perf_counter()
                try:
                    outputs=model(cache['overview'][index:index+1],cache['regions'][index:index+1])
                    decision=decide(outputs,model.gate(outputs['gate_features']))
                    conditions={name:dict(predicted_label=LABELS[int(decision[name]['predictions'][0])],
                        probabilities=decision[name]['scores'][0].tolist()) for name in CONDITIONS}
                    row.update(status='valid',error=None,conditions=conditions,
                        gate_value=float(decision['gate_values'][0]),
                        action='fusion' if bool(decision['actions'][0]) else 'preview',
                        detail_available=bool(decision['detail_available'][0]))
                    if not math.isfinite(row['gate_value']):
                        raise ValueError('nonfinite controller output')
                    _validate_rows([item],[row])
                except Exception as exc:
                    # Retain runtime/invalid-output failures; never silently drop images.
                    row.update(status='error',error=type(exc).__name__,conditions=None,
                        gate_value=None,action=None,detail_available=None)
                row['head_latency_seconds']=time.perf_counter()-tick
                rows.append(row)
    finally:
        torch.set_num_threads(old_threads)
    report=summarize_challenger(validation,rows)
    report.update(synthetic=synthetic,input_sha256=hashes,cache_binding=binding,checkpoint_metadata=metadata,
        execution=dict(device='cpu',threads=2,head_evaluation_seconds=time.perf_counter()-started,
            latency_scope='cached-feature heads only; excludes frozen encoder extraction and file loading',
            head_parameter_count=sum(p.numel() for p in model.parameters()),
            checkpoint_bytes=Path(checkpoint_path).stat().st_size,
            acquisition='all nine regions plus overview; not active-acquisition efficiency'))
    if _sha(cache_path)!=hashes['cache_sha256'] or _sha(checkpoint_path)!=hashes['checkpoint_sha256']:
        raise ValueError('input changed during evaluation')
    output.mkdir(parents=True,exist_ok=False)
    raw=b''.join((json.dumps(r,sort_keys=True,allow_nan=False)+'\n').encode() for r in rows)
    with (output/'predictions.jsonl').open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    write_report(output/'report.json',report)
    receipt=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,
        input_sha256=hashes,source_manifest_sha256=binding['source_manifest_sha256'],
        source_items_sha256=binding['source_items_sha256'],labels=list(LABELS),
        code_sha256s={'challenger_evaluate.py':_sha(__file__)},
        output_sha256s={name:_sha(output/name) for name in ('predictions.jsonl','report.json')})
    write_report(output/'binding.json',receipt)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('cache','checkpoint','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--synthetic',action='store_true')
    args=parser.parse_args(argv)
    evaluate_challenger(args.cache,args.checkpoint,args.output,synthetic=args.synthetic)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
