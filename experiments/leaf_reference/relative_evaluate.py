"""Source-validation evidence for four relative-leaf modes; no model loading."""
import hashlib
import math
from pathlib import Path
import re

from .evaluate import LABELS, evaluate, _measure, write_report
from .student_evaluate import _bytes, _json, _canonical

METHOD_ID='relative_leaf_evidence_v1'
CONDITIONS=('attention','uniform','shuffled','learned')
ENCODER_SHA256='047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def _manifest(path,synthetic):
    from .automatic_data import load_whole_image_manifest
    from .data import _items, _check_leakage
    raw=_bytes(path); document=_json(raw)
    if (type(synthetic) is not bool or type(document) is not dict
            or type(document.get('schema_version')) is not int or document['schema_version']!=1
            or document.get('synthetic') is not synthetic or document.get('labels')!=list(LABELS)
            or document.get('workflow')!='automatic_leaf_whole_image_v1'
            or document.get('input_kind')!='whole_image'
            or not _digest(document.get('source_cohort_sha256'))):
        raise ValueError('matching validation manifest authority required')
    if synthetic:
        document['items']=_items(document.get('items'),document.get('image_root'))
        _check_leakage(document['items'])
    else:
        document=load_whole_image_manifest(path,purpose='predict')
        if document['admission']['role']!='validation' or len(document['items'])!=138:
            raise ValueError('all 138 real source-validation records required')
    items=document['items']; evaluate(items,[])
    if (any(x['split']!='validation' or x['dataset_id'] not in ('plantseg','plantvillage') for x in items)
            or {x['dataset_id'] for x in items}!={'plantseg','plantvillage'}
            or {x['label_id'] for x in items}!=set(LABELS)):
        raise ValueError('both source datasets, validation only and all three labels required')
    if _bytes(path)!=raw: raise ValueError('manifest changed during validation')
    return document,_sha(raw)


def _binding(raw,manifest_hash,document,prediction_hash,synthetic):
    binding=_json(raw)
    if type(binding) is not dict: raise ValueError('prediction binding object required')
    condition=binding.get('condition'); config=binding.get('config'); codes=binding.get('code_sha256s')
    expected=dict(method_id=METHOD_ID,synthetic=synthetic,manifest_sha256=manifest_hash,
        labels=list(LABELS),output_sha256=prediction_hash,
        validation_items_sha256=_sha(_canonical(sorted(document['items'],key=lambda x:x['image_id'])).encode()))
    if (type(binding.get('schema_version')) is not int or binding['schema_version']!=1
            or condition not in CONDITIONS or binding.get('synthetic') is not synthetic
            or any(binding.get(k)!=v for k,v in expected.items())
            or any(not _digest(binding.get(k)) for k in ('checkpoint_sha256','training_manifest_sha256'))
            or type(binding.get('seed')) is not int or binding['seed']<0
            or type(config) is not dict or config.get('condition')!=condition
            or type(codes) is not dict or not codes
            or any(type(k) is not str or not k or not _digest(v) for k,v in codes.items())):
        raise ValueError('prediction method/label/cohort/training binding mismatch')
    for key in ('epochs','batch_size','image_size','threads','seed'):
        if type(config.get(key)) is not int or config[key]<(0 if key=='seed' else 1):
            raise ValueError('exact positive integer training settings required')
    for key in ('learning_rate','weight_decay'):
        if type(config.get(key)) not in (int,float) or not math.isfinite(config[key]) or config[key]<=0:
            raise ValueError('finite positive optimizer settings required')
    if config['seed']!=binding['seed'] or type(config.get('device')) is not str or not config['device']:
        raise ValueError('seed/device binding mismatch')
    if binding.get('encoder_sha256')!=(None if synthetic else ENCODER_SHA256):
        raise ValueError('initializer identity differs')
    if not synthetic:
        fixed=dict(epochs=10,batch_size=16,image_size=448,learning_rate=.001,weight_decay=.0001,
                   threads=2,seed=20260923,device='cpu')
        if any(config.get(k)!=v for k,v in fixed.items()): raise ValueError('real pilot recipe differs')
    return binding


def _rows(raw,items,binding):
    if raw and not raw.endswith(b'\n'): raise ValueError('incomplete JSONL tail')
    rows=[_json(line) for line in raw.splitlines()]
    evaluate(items,rows)
    population={x['image_id']:x for x in items}
    for row in rows:
        item=population[row['image_id']]
        if (type(row.get('schema_version')) is not int or row['schema_version']!=1
                or any(row.get(k)!=binding[k] for k in ('method_id','condition','labels','checkpoint_sha256'))
                or row.get('synthetic') is not binding['synthetic'] or 'truth' in row
                or any(row.get(k)!=item[k] for k in ('dataset_id','group_id','image_sha256','split'))):
            raise ValueError('prediction row identity/truth mismatch')
        scores=row.get('probabilities')
        if row['status']=='valid':
            if (type(scores) is not list or len(scores)!=3
                    or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in scores)
                    or not math.isclose(sum(scores),1,abs_tol=1e-6)
                    # Distinct FP32 logits can round to identical softmax values.
                    # Preserve the producer's logit argmax, but only at an exact maximum.
                    or scores[LABELS.index(row['predicted_label'])]!=max(scores)):
                raise ValueError('finite ordered normalized probabilities/argmax required')
        elif row['status']!='error' or scores is not None or row.get('reason')!='invalid_model_output':
            raise ValueError('native error requires null scores and exact reason')
    return rows


def _report(manifest_path,predictions_path,synthetic):
    document,manifest_hash=_manifest(manifest_path,synthetic)
    raw=_bytes(predictions_path); binding_raw=_bytes(str(predictions_path)+'.binding.json')
    binding=_binding(binding_raw,manifest_hash,document,_sha(raw),synthetic)
    items=document['items']; rows=_rows(raw,items,binding)
    sources=evaluate(items,rows)['sources']
    # Group names belong to source namespaces, including in pooled diagnostics.
    pooled_items=[dict(x,group_id=x['dataset_id']+'|'+x['group_id']) for x in items]
    pooled,_=_measure(pooled_items,{x['image_id']:x for x in rows})
    comparable={k:binding[k] for k in ('training_manifest_sha256','validation_items_sha256','encoder_sha256','code_sha256s')}
    comparable.update(config={k:v for k,v in binding['config'].items() if k!='condition'},
        source_cohort_sha256=document['source_cohort_sha256'],manifest_sha256=manifest_hash)
    return dict(schema_version=1,method_id=METHOD_ID,condition=binding['condition'],synthetic=synthetic,
        seed=binding['seed'],label_ids=list(LABELS),population_count=len(items),complete=len(rows)==len(items),
        pooled=pooled,sources={k:{'validation':v} for k,v in sources.items()},
        comparable_training_binding=comparable,prediction_binding=binding,
        input_sha256=dict(manifest=manifest_hash,predictions=_sha(raw),prediction_binding=_sha(binding_raw)),
        references=dict(manifest=str(Path(manifest_path).absolute()),predictions=str(Path(predictions_path).absolute())),
        denominator_policy='all governed validation images; error/invalid/missing outputs count wrong',
        claim_scope='source validation selection evidence only; not external generalization or model superiority')


def evaluate_relative(manifest_path,predictions_path,output_path,*,synthetic=False):
    """Authenticate native prediction evidence and publish an immutable report."""
    report=_report(manifest_path,predictions_path,synthetic)
    write_report(output_path,report)
    return report


def pilot_decision(reports):
    """Recheck evidence, not caller-edited scalar metrics; never grant execution."""
    if type(reports) is not dict or set(reports)!=set(CONDITIONS):
        raise ValueError('exact four comparable reports required')
    for condition,report in reports.items():
        if type(report) is not dict or report.get('condition')!=condition or type(report.get('references')) is not dict:
            raise ValueError('condition/report authority differs')
        refs=report['references']
        if set(refs)!={'manifest','predictions'} or any(type(v) is not str or not Path(v).is_absolute() for v in refs.values()):
            raise ValueError('absolute evidence references required')
        expected=_report(refs['manifest'],refs['predictions'],report.get('synthetic'))
        if _canonical(expected)!=_canonical(report): raise ValueError('report differs from authenticated evidence')
    baseline=reports['attention']
    for report in reports.values():
        if any(_canonical(report[k])!=_canonical(baseline[k]) for k in
               ('synthetic','label_ids','seed','population_count','comparable_training_binding')):
            raise ValueError('pilot source/cohort/training settings differ')
    learned=reports['learned']['pooled']; attention=baseline['pooled']
    gain=learned['macro_f1']>attention['macro_f1'] and learned['accuracy']>=attention['accuracy']
    distinction=all(learned['macro_f1']>reports[k]['pooled']['macro_f1'] for k in ('uniform','shuffled'))
    complete=all(r['complete'] for r in reports.values())
    reasons=[]
    if not complete: reasons.append('incomplete_prediction_stream')
    if not gain: reasons.append('learned_not_strictly_better_f1_without_accuracy_loss')
    if not distinction: reasons.append('uniform_or_shuffled_ties_or_beats_learned_f1')
    return dict(schema_version=1,method_id=METHOD_ID,learned_vs_attention_pass=gain,
        mechanism_distinction_pass=distinction,pilot_pass=complete and gain and distinction,reasons=reasons,
        comparisons={k:dict(macro_f1_delta=learned['macro_f1']-reports[k]['pooled']['macro_f1'],
                            accuracy_delta=learned['accuracy']-reports[k]['pooled']['accuracy'])
                     for k in ('attention','uniform','shuffled')},
        report_sha256={k:_sha(_canonical(v).encode()) for k,v in reports.items()},
        external_evaluation_authorized=False,qwen8b_training_authorized=False,
        claim_scope='source-development pilot decision only; negative controls retained')
