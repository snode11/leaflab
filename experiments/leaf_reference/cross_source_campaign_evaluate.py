"""Metadata-only admission and dataset-separated repeated final-fit evaluation."""
from collections import Counter
from pathlib import Path, PurePosixPath
import math
import statistics

from .cross_source_evaluate import _admit_metadata, _sha, _fit, ARMS, evaluate_cross_source
from .automatic_data import _validate
from .data import FIELDS, _check_leakage
from .evaluate import LABELS, evaluate, _measure, write_report
from .challenger_evaluate import _paired, _equal_group
from .investigator_gpu_evaluate import _digest, items_digest, validate_real_authority, ITEM_PINS, COHORT_PIN
from .student_evaluate import _bytes, _json, _canonical

SEEDS = (20260926, 20260927, 20260928)
ROLES = {'plantseg': 'test', 'plantcity': 'external', 'imtiaz': 'external'}
METHOD_ID = 'leaf_cross_source_campaign_evaluation_v1'


def validate_campaign_bundle(bundle):
    """Validate a caller-supplied bundle; an 'admitted' flag is never authority."""
    hashes = ('source_manifest_sha256', 'source_items_sha256', 'target_manifest_sha256',
              'target_items_sha256', 'cohort_sha256')
    if (type(bundle) is not dict or set(bundle) != set(hashes)|{'items','source_items','synthetic','labels'}
            or type(bundle['synthetic']) is not bool or bundle['labels'] != list(LABELS)
            or any(not _digest(bundle[key]) for key in hashes)):
        raise ValueError('exact campaign bundle fields/types required')
    for name in ('source_items', 'items'):
        rows = bundle[name]
        evaluate(rows, [])
        for row in rows:
            if (set(row) != set(FIELDS)|{'eligibility'}
                    or any(type(row[k]) is not str or not row[k].strip() for k in FIELDS)
                    or not _digest(row['image_sha256'])):
                raise ValueError('canonical campaign row required')
            path = PurePosixPath(row['image_path'])
            if (not path.parts or path.is_absolute() or '..' in path.parts
                    or path.as_posix()!=row['image_path'] or '\\' in row['image_path']
                    or ':' in path.parts[0] or any(ord(c)<32 for c in row['image_path'])):
                raise ValueError('safe canonical relative image path required')
        if rows != sorted(rows, key=lambda r:r['image_id']):
            raise ValueError('canonical image order required')
    source, target = bundle['source_items'], bundle['items']
    if (items_digest(source) != bundle['source_items_sha256']
            or items_digest(target) != bundle['target_items_sha256']
            or any(r['dataset_id'] not in ('plantseg','plantvillage') or r['split'] not in ('train','validation') for r in source)
            or any(r['dataset_id'] not in ROLES or r['split'] != ROLES[r['dataset_id']] for r in target)
            or {r['dataset_id'] for r in target} != set(ROLES)):
        raise ValueError('campaign population/role digest mismatch')
    for split in ('train','validation'):
        if {r['label_id'] for r in source if r['split']==split} != set(LABELS):
            raise ValueError('source split class support required')
    for key in ('image_id','group_id','image_sha256'):
        if {r[key] for r in source}&{r[key] for r in target}:
            raise ValueError('source/target identity overlap')
    _check_leakage(source+target)
    if not bundle['synthetic'] and (bundle['source_items_sha256'] != ITEM_PINS['source']
            or bundle['target_items_sha256'] != ITEM_PINS['external'] or bundle['cohort_sha256'] != COHORT_PIN):
        raise ValueError('original real campaign population pins required')
    return bundle


def admit_campaign(source_manifest, heldout_manifest, *, synthetic=False):
    """Return original identities, never resolve or read historical image paths.

    The inference runtime separately authenticates actual pixels under its explicit
    image_root. Truth remains in this authority, never an input to the model.
    """
    source, source_sha = _admit_metadata(source_manifest, synthetic=synthetic)
    raw = _bytes(heldout_manifest)
    target = _json(raw)
    if (type(target) is not dict or type(target.get('schema_version')) is not int
            or target['schema_version'] != 1 or target.get('synthetic') is not synthetic
            or target.get('labels') != list(LABELS)
            or target.get('workflow') != 'automatic_leaf_whole_image_v1'
            or target.get('input_kind') != 'whole_image'
            or type(target.get('image_root')) is not str or not target['image_root'].strip()
            or target.get('source_cohort_sha256') != source['source_cohort_sha256']):
        raise ValueError('matching original whole-image target authority required')
    rows = target.get('items')
    if type(rows) is not list or not rows:
        raise ValueError('nonempty target items required')
    for row in rows:
        if (type(row) is not dict or set(row) != set(FIELDS)|{'eligibility'}
                or any(type(row[k]) is not str or not row[k].strip() for k in FIELDS)
                or row['dataset_id'] not in ROLES or row['split'] != ROLES[row['dataset_id']]
                or row['eligibility'] != 'leaf' or row['label_id'] not in LABELS
                or not _digest(row['image_sha256'])):
            raise ValueError('exact nonsource leaf roles/labels required')
        path = PurePosixPath(row['image_path'])
        if (path.is_absolute() or '..' in path.parts or not path.parts
                or path.as_posix() != row['image_path'] or '\\' in row['image_path']
                or ':' in path.parts[0] or any(ord(c)<32 for c in row['image_path'])):
            raise ValueError('safe canonical relative image path required')
    evaluate(rows, [])
    if {row['dataset_id'] for row in rows} != set(ROLES):
        raise ValueError('all three nonsource datasets required')
    for key in ('image_id', 'group_id', 'image_sha256'):
        if {r[key] for r in rows} & {r[key] for r in source['items']}:
            raise ValueError('source/target identity overlap')
    _check_leakage(source['items'] + rows)
    if not synthetic:
        _validate(target, 'predict')
        if target['admission']['role'] != 'heldout':
            raise ValueError('heldout authority required')
        validate_real_authority(target, 'external')
        if (Counter(r['dataset_id'] for r in rows) != dict(plantseg=39, plantcity=842, imtiaz=59)
                or Counter(r['split'] for r in source['items']) != dict(train=580, validation=138)):
            raise ValueError('exact original populations required')
    if _bytes(heldout_manifest) != raw or _sha(_bytes(source_manifest)) != source_sha:
        raise ValueError('authority changed during admission')
    return validate_campaign_bundle(dict(items=sorted(rows, key=lambda r:r['image_id']), source_items=source['items'],
        source_manifest_sha256=source_sha, source_items_sha256=items_digest(source['items']),
        target_manifest_sha256=_sha(raw), target_items_sha256=items_digest(rows),
        synthetic=synthetic, labels=list(LABELS), cohort_sha256=source['source_cohort_sha256']))


def _stream(path, checkpoint, bundle, fit, arm, seed):
    from .cross_source_runtime import verify_prediction
    receipt = verify_prediction(path, checkpoint, bundle)
    raw = _bytes(path)
    expected = {k:v for k,v in bundle.items() if k not in ('items','source_items')}
    expected.update(arm=arm,seed=seed,checkpoint_sha256=fit['selected_checkpoint_sha256'],
                    output_sha256=_sha(raw),config=fit['config'])
    if any(_canonical(receipt.get(k)) != _canonical(v) for k,v in expected.items()):
        raise ValueError('prediction receipt differs from campaign authority/fit')
    if not raw.endswith(b'\n'):
        raise ValueError('complete native prediction JSONL required')
    population={r['image_id']:r for r in bundle['items']}; predictions={}
    for line in raw.splitlines():
        row=_json(line)
        if type(row) is not dict or type(row.get('image_id')) is not str or row['image_id'] not in population or row['image_id'] in predictions:
            raise ValueError('unknown/duplicate native prediction')
        key=row['image_id']
        identity=dict(schema_version=1,method_id='leaf_cross_source_runtime_prediction_v1',synthetic=bundle['synthetic'],
            arm=arm,seed=seed,checkpoint_sha256=fit['selected_checkpoint_sha256'],labels=list(LABELS),
            **{k:population[key][k] for k in ('dataset_id','group_id','image_sha256','label_id','split')})
        if any(_canonical(row.get(k)) != _canonical(v) for k,v in identity.items()):
            raise ValueError('native prediction authority/truth/seed mismatch')
        p=row.get('probabilities')
        if (type(p) is not list or len(p)!=3
                or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in p)
                or not math.isclose(sum(p),1.,rel_tol=0.,abs_tol=1e-6)
                or row.get('predicted_label') != LABELS[p.index(max(p))]
                or row.get('status','valid')!='valid' or row.get('error') is not None):
            raise ValueError('valid finite normalized native prediction required')
        predictions[key]=dict(image_id=key,status='valid',predicted_label=row['predicted_label'])
    if set(predictions)!=set(population):
        raise ValueError('all target predictions required; no denominator exclusions')
    return predictions,dict(receipt,receipt_sha256=_sha(_bytes(str(path)+'.receipt.json')))


def evaluate_campaign(source_manifest,heldout_manifest,campaign_dir,output_dir,*,image_root=None,synthetic=False,references=None):
    """Authenticate all 24 fits/12 streams and publish separate dataset panels.

    image_root is deliberately unused: prediction runtime owns pixel checks.
    Three-seed sample SD describes optimization variation, not sampling error.
    """
    output=Path(output_dir).absolute();campaign=Path(campaign_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve()!=output:
        raise ValueError('fresh real campaign evaluation output required')
    bundle=admit_campaign(source_manifest,heldout_manifest,synthetic=synthetic)
    from .challenger_train import make_folds
    folds=make_folds(bundle['source_items'],seed=SEEDS[0])
    streams={};bindings={};common=None
    for seed in SEEDS:
        streams[seed]={};schedule=None
        for arm in ARMS:
            relative=Path(arm)/'final' if seed==SEEDS[0] else Path('repeats')/f'seed-{seed}'/arm/'final'
            root=campaign/relative
            _,fit=_fit(root,arm,None,bundle['source_items'],folds,bundle['source_manifest_sha256'],synthetic,seed=seed)
            controlled={k:v for k,v in fit['config'].items() if k not in ('seed','fold_seed')}
            identity=(controlled,fit['code_sha256s'])
            if common is not None and identity!=common:
                raise ValueError('all final fits require identical recipe/code except seed')
            common=identity
            if schedule is not None and fit['batch_schedule_sha256']!=schedule:
                raise ValueError('same-seed arms require identical batch schedules')
            schedule=fit['batch_schedule_sha256']
            path=campaign/f'predictions/{arm}.seed-{seed}.jsonl'
            streams[seed][arm],receipt=_stream(path,root/'selected.pt',bundle,fit,arm,seed)
            bindings[f'{arm}.seed-{seed}']=dict(fit=fit,prediction=receipt)
    reference_result=dict(status='not_supplied',included=[],excluded=[])
    reference_sha=None
    if references is not None:
        from .cross_source_reference import evaluate_references
        reference_result=evaluate_references(references,bundle)
        reference_sha=_sha(_bytes(references))
    datasets={}
    for dataset in sorted(ROLES):
        items=[r for r in bundle['items'] if r['dataset_id']==dataset]
        conditions={}
        for arm in ARMS:
            results={}
            for seed in SEEDS:
                p=streams[seed][arm]
                results[str(seed)]=dict(_measure(items,p)[0],equal_group=_equal_group(items,p),
                    paired_vs_finetune=_paired(items,p,streams[seed]['finetune']),
                    paired_vs_supcon=_paired(items,p,streams[seed]['supcon']))
            summary=dict(seeds=results)
            for key in ('accuracy','macro_f1'):
                values=[r[key] for r in results.values()]
                summary[key+'_mean']=statistics.mean(values)
                summary[key+'_sample_sd']=statistics.stdev(values)
            conditions[arm]=summary
        datasets[dataset]=dict(n_images=len(items),split=ROLES[dataset],conditions=conditions)
    if bundle!=admit_campaign(source_manifest,heldout_manifest,synthetic=synthetic):
        raise ValueError('campaign authority changed during evaluation')
    development=evaluate_cross_source(source_manifest,campaign,output/'development',synthetic=synthetic)
    report=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,
        source_manifest_sha256=bundle['source_manifest_sha256'],target_manifest_sha256=bundle['target_manifest_sha256'],
        source_items_sha256=bundle['source_items_sha256'],target_items_sha256=bundle['target_items_sha256'],
        cohort_sha256=bundle['cohort_sha256'],labels=list(LABELS),population_count=len(bundle['items']),
        seeds=list(SEEDS),datasets=datasets,final_bindings=bindings,references=reference_result,
        reference_manifest_sha256=reference_sha,development_report='development/report.json',
        development_fit_count=len(development['fit_bindings']),
        seed_summary='mean and sample SD (ddof=1) across three training seeds; optimization variation, not independent datasets or confidence intervals',
        claim_scope='previously exposed exploratory benchmark; PlantSeg test separate from PlantCity/Imtiaz external; no pooled headline or seed selection',
        predefined_demo_seed=SEEDS[0])
    write_report(output/'report.json',report)
    names=('report.json','development/report.json','development/binding.json')
    write_report(output/'binding.json',dict(schema_version=1,method_id=METHOD_ID,complete=True,
        source_manifest_sha256=bundle['source_manifest_sha256'],target_manifest_sha256=bundle['target_manifest_sha256'],
        reference_manifest_sha256=reference_sha,outputs={name:_sha(_bytes(output/name)) for name in names}))
    return report
