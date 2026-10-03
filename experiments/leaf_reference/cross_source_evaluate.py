"""Four-arm source-development evaluation from sixteen complete bound fit folders."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
import math
from pathlib import Path, PurePosixPath

from .evaluate import LABELS, _measure, evaluate, write_report
from .challenger_evaluate import _equal_group, _paired
from .investigator_gpu_evaluate import _digest, items_digest, validate_device, validate_real_authority
from .data import FIELDS, _check_leakage
from .automatic_data import _validate
from .student_evaluate import _bytes, _json, _canonical
from .train import _json_bytes

ARMS=('frozen','finetune','supcon','cross_source')
METHOD_ID='leaf_cross_source_evaluation_v1'
ENCODER_SHA256='047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
FIXED=dict(batch_size=12,seed=20260926,head_lr=.001,encoder_lr=.0001,weight_decay=.0001,
    temperature=.1,contrastive_coefficient=.1,threads=2)


def _sha(raw):return hashlib.sha256(raw).hexdigest()


def _admit_metadata(path,*,synthetic=False):
    """Validate original source authority without resolving historical image paths."""
    raw=_bytes(path);document=_json(raw)
    if (type(synthetic) is not bool or type(document) is not dict
            or type(document.get('schema_version')) is not int or document['schema_version']!=1
            or document.get('synthetic') is not synthetic or document.get('labels')!=list(LABELS)
            or document.get('workflow')!='automatic_leaf_whole_image_v1'
            or document.get('input_kind')!='whole_image' or not _digest(document.get('source_cohort_sha256'))
            or any(type(document.get(k)) is not str or not document[k].strip() or '\x00' in document[k]
                   for k in ('image_root',) + (('source_cohort',) if 'source_cohort' in document else ()))):
        raise ValueError('original whole-image source schema/authority required')
    items=document.get('items')
    if type(items) is not list or not items:raise ValueError('nonempty canonical source items required')
    seen=set()
    for row in items:
        if (type(row) is not dict or set(row)!=set(FIELDS)|{'eligibility'}
                or any(type(row[k]) is not str or not row[k].strip() for k in FIELDS)
                or row['image_id'] in seen or row['label_id'] not in LABELS or row['eligibility']!='leaf'
                or row['dataset_id'] not in ('plantseg','plantvillage')
                or row['split'] not in ('train','validation') or not _digest(row['image_sha256'])):
            raise ValueError('unique canonical source/label/organ items required')
        seen.add(row['image_id'])
        relative=PurePosixPath(row['image_path'])
        if (relative.is_absolute() or '..' in relative.parts or not relative.parts
                or relative.as_posix()!=row['image_path'] or '\\' in row['image_path']
                or ':' in relative.parts[0] or any(ord(c)<32 for c in row['image_path'])):
            raise ValueError('safe canonical relative image_path syntax required')
    evaluate(items,[]);_check_leakage(items)
    for split in ('train','validation'):
        if {r['label_id'] for r in items if r['split']==split}!=set(LABELS):
            raise ValueError('three-class support required in both source splits')
    if not synthetic:
        _validate(document,'train')
        validate_real_authority(document,'source')
    if _bytes(path)!=raw:raise ValueError('source changed during metadata admission')
    return dict(document,items=sorted(items,key=lambda r:r['image_id'])),_sha(raw)


def _config(config,synthetic,*,seed=20260926):
    if type(config) is not dict or set(config)-{'fold_seed'}!=set(FIXED)|{'epochs','image_size','device'}:
        raise ValueError('exact fixed recipe required')
    if type(config.get('fold_seed',20260926)) is not int or config.get('fold_seed',20260926)!=20260926:
        raise ValueError('fixed development fold seed required')
    if type(seed) is not int or seed not in (20260926,20260927,20260928):
        raise ValueError('approved fit seed required')
    if any(_canonical(config[k])!=_canonical(v) for k,v in dict(FIXED,seed=seed).items()):
        raise ValueError('recipe differs from fixed controlled comparison')
    if (type(config['epochs']) is not int or config['epochs']<1
            or type(config['image_size']) is not int or not 64<=config['image_size']<=512
            or (not synthetic and (config['epochs'],config['image_size'])!=(20,224))):
        raise ValueError('epochs/image size differ from approved recipe')
    validate_device(config['device'])


def _fit(root,arm,fold,items,folds,source_sha,synthetic,*,seed=20260926):
    if fold is not None and seed!=20260926:raise ValueError('development folds use base seed only')
    raw=_bytes(root/'receipt.json');receipt=_json(raw)
    held=[r for r in items if (r['split']=='validation' if fold is None else r['split']=='train' and folds[r['image_id']]==fold)]
    fit=[r for r in items if r['split']=='train' and (fold is None or folds[r['image_id']]!=fold)]
    expected=dict(schema_version=1,method_id='leaf_cross_source_fit_v1',complete=True,synthetic=synthetic,
        arm=arm,fold=fold,source_manifest_sha256=source_sha,source_items_sha256=items_digest(items),
        fit_items_sha256=items_digest(fit),held_items_sha256=items_digest(held),
        fold_assignments_sha256=_sha(_json_bytes(folds)),encoder_sha256=None if synthetic else ENCODER_SHA256,
        model_seed=seed+(3 if fold is None else fold),
        labels=list(LABELS),fit_image_ids=[r['image_id'] for r in fit],held_image_ids=[r['image_id'] for r in held])
    if type(receipt) is not dict or any(_canonical(receipt.get(k))!=_canonical(v) for k,v in expected.items()):
        raise ValueError('fit/source/fold/label/initializer receipt binding mismatch')
    _config(receipt.get('config'),synthetic,seed=seed)
    codes=receipt.get('code_sha256s')
    if type(codes) is not dict or not codes or any(type(k) is not str or not k or not _digest(v) for k,v in codes.items()):
        raise ValueError('producer code identities required')
    if not _digest(receipt.get('batch_schedule_sha256')):
        raise ValueError('matched batch schedule digest required')
    outputs=receipt.get('outputs')
    if type(outputs) is not dict or set(outputs)!={'selected.pt','history.json','held_predictions.jsonl'}:
        raise ValueError('exact complete fit artifacts required')
    contents={name:_bytes(root/name) for name in outputs}
    if (any(not _digest(digest) or _sha(contents[name])!=digest for name,digest in outputs.items())
            or receipt.get('selected_checkpoint_sha256')!=outputs['selected.pt']):
        raise ValueError('checkpoint/prediction/history digest mismatch')
    for key in ('parameter_count','total_parameters'):
        if type(receipt.get(key)) is not int or receipt[key]<0:
            raise ValueError('exact measured parameter counts required')
    if receipt['parameter_count']>receipt['total_parameters']:
        raise ValueError('trainable parameter count exceeds total')
    prediction_bytes=contents['held_predictions.jsonl']
    if not prediction_bytes.endswith(b'\n'):
        raise ValueError('complete prediction JSONL required')
    rows=[_json(line) for line in prediction_bytes.splitlines()];seen=set();population={r['image_id']:r for r in held}
    for row in rows:
        if type(row) is not dict or type(row.get('image_id')) is not str or row['image_id'] not in population or row['image_id'] in seen:
            raise ValueError('duplicate/unknown prediction identity')
        key=row['image_id'];seen.add(key)
        identity=dict(schema_version=1,method_id='leaf_cross_source_prediction_v1',synthetic=synthetic,
            arm=arm,fold=fold,labels=list(LABELS),**{k:population[key][k] for k in ('dataset_id','group_id','image_sha256','label_id','split')})
        if any(_canonical(row.get(k))!=_canonical(v) for k,v in identity.items()):
            raise ValueError('prediction truth/source/fold/label join mismatch')
        p=row.get('probabilities')
        if (type(p) is not list or len(p)!=3
                or any(type(v) not in (float,int) or not math.isfinite(v) or not 0<=v<=1 for v in p)
                or not math.isclose(sum(p),1.,rel_tol=0.,abs_tol=1e-6)
                or row.get('predicted_label')!=LABELS[p.index(max(p))]
                or row.get('status','valid')!='valid' or row.get('error') is not None):
            raise ValueError('complete finite normalized prediction/argmax required')
    if seen!=set(population):raise ValueError('missing held prediction; no denominator exclusions allowed')
    # Truth from original source is used downstream, never from emitted label_id.
    predictions={r['image_id']:dict(image_id=r['image_id'],predicted_label=r['predicted_label'],status='valid') for r in rows}
    if _bytes(root/'receipt.json')!=raw:raise ValueError('receipt changed during read')
    return predictions,dict(receipt,receipt_sha256=_sha(raw),checkpoint_bytes=len(contents['selected.pt']))


def _equal_cell_group(items,predictions):
    counts=Counter((r['dataset_id'],r['label_id'],r['group_id']) for r in items)
    groups=defaultdict(set)
    for s,c,g in counts:groups[s,c].add(g)
    cm=[[0.]*3 for _ in LABELS]
    for r in items:
        cell=r['dataset_id'],r['label_id'];group=(*cell,r['group_id'])
        weight=1/(len(groups)*len(groups[cell])*counts[group])
        cm[LABELS.index(r['label_id'])][LABELS.index(predictions[r['image_id']]['predicted_label'])]+=weight
    per_class={}
    for i,c in enumerate(LABELS):
        tp=cm[i][i];fp=sum(r[i] for r in cm)-tp;support=sum(cm[i]);fn=support-tp
        per_class[c]=dict(support_weight=support,precision=tp/(tp+fp) if tp+fp else 0.,
            recall=tp/support if support else 0.,f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.)
    return dict(accuracy=sum(cm[i][i] for i in range(3))/sum(map(sum,cm)),
        macro_f1=sum(r['f1'] for r in per_class.values())/3,per_class=per_class,confusion_matrix=cm,
        weighting='equal supported source/class cells; equal observed groups within cell; equal images within group')


def _panel(items,streams):
    result={}
    for arm,predictions in streams.items():
        if set(predictions)!={r['image_id'] for r in items}:raise ValueError('paired population incomplete')
        sources={}
        for source in sorted({r['dataset_id'] for r in items}):
            selected=[r for r in items if r['dataset_id']==source]
            sources[source]=dict(_measure(selected,predictions)[0],equal_group=_equal_group(selected,predictions),
                equal_cell_group=_equal_cell_group(selected,predictions),
                paired_vs_frozen=_paired(selected,predictions,streams['frozen']),
                paired_vs_finetune=_paired(selected,predictions,streams['finetune']))
        result[arm]=dict(pooled=_measure(items,predictions)[0],sources=sources,equal_group=_equal_group(items,predictions),
            equal_cell_group=_equal_cell_group(items,predictions),paired_vs_frozen=_paired(items,predictions,streams['frozen']),
            paired_vs_finetune=_paired(items,predictions,streams['finetune']))
    return dict(population_count=len(items),conditions=result)


def evaluate_cross_source(source_manifest,study_dir,output_dir,*,synthetic=False):
    """Authenticate metadata/files only; never decode images or construct models."""
    output=Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve()!=output:
        raise ValueError('fresh real output directory required')
    document,source_sha=_admit_metadata(source_manifest,synthetic=synthetic);items=document['items']
    if any(r['split'] not in ('train','validation') or r['dataset_id'] not in ('plantseg','plantvillage') for r in items):
        raise ValueError('source-only train/validation required')
    from .challenger_train import make_folds
    folds=make_folds(items,seed=20260926)
    train=[r for r in items if r['split']=='train'];validation=[r for r in items if r['split']=='validation']
    if not synthetic and (len(train),len(validation))!=(580,138):raise ValueError('exact real source populations required')
    evaluate(validation,[])
    study=Path(study_dir).absolute();bindings={};streams={name:{} for name in ('group_held_train','exposed_validation')}
    common=None;schedules={}
    for arm in ARMS:
        accumulated={}
        for fold in (0,1,2,None):
            name=f'{arm}/'+(f'fold-{fold}' if fold is not None else 'final')
            predictions,binding=_fit(study/name,arm,fold,items,folds,source_sha,synthetic)
            current=(dict(binding['config'],fold_seed=20260926),binding['code_sha256s'])
            if common is not None and current!=common:raise ValueError('all sixteen fits require matching recipe/device/producer code')
            common=current;bindings[name]=binding
            if fold in schedules and schedules[fold]!=binding['batch_schedule_sha256']:
                raise ValueError('arms used different training batch schedules')
            schedules[fold]=binding['batch_schedule_sha256']
            if fold is None:streams['exposed_validation'][arm]=predictions
            else:
                if set(accumulated)&set(predictions):raise ValueError('duplicate group-held predictions')
                accumulated.update(predictions)
        streams['group_held_train'][arm]=accumulated
    report=dict(schema_version=1,method_id=METHOD_ID,synthetic=synthetic,labels=list(LABELS),complete=True,
        study_kind='group-held source development; not nested CV',
        panels=dict(group_held_train=_panel(train,streams['group_held_train']),
                    exposed_validation=_panel(validation,streams['exposed_validation'])),
        fit_bindings=bindings,source_manifest_sha256=source_sha,source_items_sha256=items_digest(items),
        prediction_latency_seconds=None,
        limits='source folds are not independent replications; validation is exposed development; no intervals, superiority or deployment selection',
        denominator_policy='all exact source rows required in each arm/panel; missing/error evidence refuses, never dropped')
    if _sha(_bytes(source_manifest))!=source_sha:raise ValueError('source changed during evaluation')
    output.mkdir(parents=True,exist_ok=False);write_report(output/'report.json',report)
    write_report(output/'binding.json',dict(schema_version=1,method_id=METHOD_ID,complete=True,
        source_manifest_sha256=source_sha,report_sha256=_sha(_bytes(output/'report.json')),
        fit_receipt_sha256s={k:v['receipt_sha256'] for k,v in bindings.items()},code_sha256=_sha(_bytes(__file__))))
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('source-manifest','study-dir','output-dir'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--synthetic',action='store_true');args=parser.parse_args(argv)
    evaluate_cross_source(args.source_manifest,args.study_dir,args.output_dir,synthetic=args.synthetic)
    return 0


if __name__=='__main__':raise SystemExit(main())
