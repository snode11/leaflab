"""Source-only first-look inspection audit; label-informed ceilings are not predictions."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import time

from .data import LABELS
from .investigator import PAIRS

METHOD_ID='investigator_first_look_diagnostic_v1'
COST=.02


def _deadline(deadline):
    if type(deadline) not in (int,float) or not math.isfinite(deadline):
        raise ValueError('finite absolute deadline required')
    if time.time()>=deadline:raise TimeoutError('inspection diagnostic deadline expired')


def _checked(value,shape):
    import torch
    if not isinstance(value,torch.Tensor) or tuple(value.shape)!=shape or not torch.isfinite(value).all():
        raise ValueError('finite expected model output shape required')
    return value


def inspect_image(model,image,*,image_size=224,deadline):
    """No label argument: score/select before observing any detailed crop outcome."""
    import torch
    from PIL import ImageOps
    from .investigator import prepare_canvas,prepare_region
    from .investigator_gpu_train import _precision_policy,_synchronize
    _deadline(deadline)
    device=next(model.parameters()).device
    modes=[(module,module.training) for module in model.modules()]
    image=ImageOps.exif_transpose(image).convert('RGB')
    try:
        model.eval()
        with torch.inference_mode(),_precision_policy(device):
            preview=model.preview(prepare_canvas(image,size=image_size)[None].to(device))
            state=_checked(preview['state'],(1,64));tokens=_checked(preview['tokens'],(1,9,64))
            logits=_checked(preview['logits'],(1,3))
            utilities=_checked(model.score_actions(state,tokens,logits),(1,36))[0]
            learned=int(utilities.argmax().item())
            _deadline(deadline)
            # Nine original oriented-image regions encoded exactly once each.
            regions=_checked(model.encode_regions(torch.stack([
                prepare_region(image,i,size=image_size) for i in range(9)]).to(device)),(9,64))
            _deadline(deadline)
            pair_features=regions[torch.tensor(PAIRS,device=device)]
            updated=model.update(state.expand(36,-1),pair_features)
            _checked(updated['state'],(36,64));after=_checked(updated['logits'],(36,3))
            _synchronize(device);_deadline(deadline)
            return dict(preview_logits=logits[0].cpu().tolist(),learned_pair=learned,
                pairs=[dict(pair_id=i,region_ids=list(pair),predicted_utility=float(utilities[i]),
                            logits=after[i].cpu().tolist()) for i,pair in enumerate(PAIRS)],
                encodings=dict(preview=1,regions=9),image_size=image_size)
    finally:
        for module,training in modes:module.training=training


def pair_metrics(observation,label_id):
    """Ground truth enters only this diagnostic scoring, never inspect_image."""
    import torch
    if label_id not in LABELS:raise ValueError('known source label required')
    pairs=observation['pairs']
    if (len(pairs)!=36 or any(p['pair_id']!=i or p['region_ids']!=list(PAIRS[i]) for i,p in enumerate(pairs))
            or any(type(p['predicted_utility']) not in (int,float) or not math.isfinite(p['predicted_utility']) for p in pairs)):
        raise ValueError('exact finite 36-pair outcomes required')
    preview=_checked(torch.tensor(observation['preview_logits'],dtype=torch.float64),(3,))
    after=_checked(torch.tensor([p['logits'] for p in pairs],dtype=torch.float64),(36,3))
    learned=max(range(36),key=lambda i:pairs[i]['predicted_utility'])
    if observation['learned_pair']!=learned:raise ValueError('learned choice must follow label-free utility')
    truth=LABELS.index(label_id);before_ce=float(-preview.log_softmax(0)[truth])
    losses=-after.log_softmax(1)[:,truth];oracle=int(losses.argmin())
    initial_correct=int(preview.argmax())==truth;correct=(after.argmax(1)==truth).tolist()
    probabilities=after.softmax(1);preview_probability=preview.softmax(0)
    rows=[]
    for i,p in enumerate(pairs):
        reduction=before_ce-float(losses[i])
        rows.append(dict(p,predicted_label=LABELS[int(after[i].argmax())],scores=probabilities[i].tolist(),
            correct=correct[i],cross_entropy=float(losses[i]),ce_reduction=reduction,acquisition_utility=reduction-COST,
            logit_l2_shift=float(torch.linalg.vector_norm(after[i]-preview)),
            probability_l1_shift=float((probabilities[i]-preview_probability).abs().sum())))
    mean_correct=sum(correct)/36;oracle_ce=float(losses[oracle]);learned_ce=float(losses[learned])
    metrics=dict(preview_accuracy=float(initial_correct),learned_accuracy=float(correct[learned]),
        uniform_random_expected_accuracy=mean_correct,minimum_ce_oracle_accuracy=float(correct[oracle]),
        any_correct_pair_upper_bound=float(any(correct)),preview_cross_entropy=before_ce,
        learned_cross_entropy=learned_ce,uniform_random_expected_cross_entropy=float(losses.mean()),
        minimum_ce_oracle_cross_entropy=oracle_ce,learned_ce_regret=learned_ce-oracle_ce,
        learned_ce_reduction=before_ce-learned_ce,learned_acquisition_utility=before_ce-learned_ce-COST,
        uniform_random_expected_ce_reduction=before_ce-float(losses.mean()),
        positive_utility_pair_fraction=sum(r['acquisition_utility']>0 for r in rows)/36,
        selector_utility_mae=sum(abs(r['predicted_utility']-r['acquisition_utility']) for r in rows)/36,
        any_pair_rescue=float(not initial_correct and any(correct)),
        learned_rescue=float(not initial_correct and correct[learned]),
        learned_harm=float(initial_correct and not correct[learned]),
        uniform_random_expected_rescue=mean_correct if not initial_correct else 0.,
        uniform_random_expected_harm=1-mean_correct if initial_correct else 0.,
        learned_logit_l2_shift=rows[learned]['logit_l2_shift'],
        learned_probability_l1_shift=rows[learned]['probability_l1_shift'])
    result=dict(preview=dict(logits=preview.tolist(),scores=preview_probability.tolist(),
        predicted_label=LABELS[int(preview.argmax())],cross_entropy=before_ce,correct=initial_correct),
        pairs=rows,learned_pair=learned,minimum_ce_oracle_pair=oracle,metrics=metrics,
        rescue_pair_count=sum(correct) if not initial_correct else 0,
        harm_pair_count=36-sum(correct) if initial_correct else 0,
        encodings=observation['encodings'],image_size=observation['image_size'])
    json.dumps(result,allow_nan=False)
    return result


def _aggregate(rows):
    groups={}
    for row in rows:groups.setdefault((row['dataset_id'],row['group_id']),[]).append(row)
    keys=list(rows[0]['metrics']) if rows else []
    return dict(images=len(rows),groups=len(groups),
        image_weighted={k:sum(r['metrics'][k] for r in rows)/len(rows) for k in keys},
        equal_group_weighted={k:sum(sum(r['metrics'][k] for r in group)/len(group)
            for group in groups.values())/len(groups) for k in keys})


def summarize(rows):
    if any(r['split'] not in ('train','validation') for r in rows):raise ValueError('source splits only')
    output={}
    for split in ('train','validation'):
        selected=[r for r in rows if r['split']==split]
        output[split]=dict(_aggregate(selected),per_class={label:_aggregate([
            r for r in selected if r['label_id']==label]) for label in LABELS},
            per_source={name:_aggregate([r for r in selected if r['dataset_id']==name])
                        for name in sorted({r['dataset_id'] for r in selected})})
    return output


def _admit(source,synthetic,image_root=None):
    from .investigator_gpu_evaluate import _document
    from .automatic_train import load_automatic_inputs
    if image_root is None:
        document,sha=_document(source,'source',synthetic)
        _,records=load_automatic_inputs(source,purpose='train',synthetic=synthetic)
        return document,sha,records
    # Existing file-based loaders require the historical host path to exist.
    # Reuse their pure authority/path validators on unchanged records in memory;
    # source SHA is ALWAYS the original document, never a rewritten derivative.
    from .automatic_data import _read,_validate
    from .data import FIELDS,SOURCES,_items,_check_leakage,safe_image_path
    from .investigator_gpu_evaluate import _digest,validate_real_authority
    from .evaluate import evaluate
    from PIL import Image
    root=Path(image_root)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir():
        raise ValueError('alternate image root must be an absolute real nonsymlink directory')
    document,sha=_read(source)
    if (type(synthetic) is not bool or document.get('synthetic') is not synthetic
            or type(document.get('schema_version')) is not int or document['schema_version']!=1
            or document.get('labels')!=list(LABELS) or document.get('workflow')!='automatic_leaf_whole_image_v1'
            or document.get('input_kind')!='whole_image' or not _digest(document.get('source_cohort_sha256'))
            or type(document.get('image_root')) is not str or not Path(document['image_root']).is_absolute()
            or type(document.get('items')) is not list
            or any(type(r) is not dict or set(r)!=set(FIELDS)|{'eligibility'} for r in document['items'])):
        raise ValueError('original source authority malformed')
    document['items']=_items(document['items'],root)
    items=document['items'];evaluate(items,[]);_check_leakage(items)
    if any(r['dataset_id'] not in SOURCES or r['split'] not in ('train','validation') or r['eligibility']!='leaf' for r in items):
        raise ValueError('source training/validation leaves only')
    for split in ('train','validation'):
        if {r['label_id'] for r in items if r['split']==split}!=set(LABELS):raise ValueError('source class support incomplete')
    if not synthetic:
        _validate(document,'train');validate_real_authority(document,'source')
    records=[]
    for item in items:
        path=safe_image_path(item,root);raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=item['image_sha256']:raise ValueError('relocated image SHA mismatch')
        with Image.open(io.BytesIO(raw)) as image:image.load()
        records.append(dict(item=item,path=path))
    if _read(source)[1]!=sha:raise ValueError('original source changed during admission')
    return document,sha,records


def run_diagnostic(source_manifest,checkpoint,output_dir,*,device='cpu',deadline,synthetic=False,image_root=None):
    from .investigator_gpu_evaluate import validate_device
    from .investigator_gpu_train import load_investigator_checkpoint,_synchronize
    from .investigator_train import _items_sha,_sha,_atomic,_json_bytes
    _deadline(deadline);validate_device(device)
    if image_root is not None and device!='cpu':raise ValueError('image-root relocation is CPU-only')
    out=Path(output_dir).absolute()
    if out.exists() or out.is_symlink() or out.resolve()!=out:raise ValueError('fresh nonsymlink output required')
    document,source_sha,records=_admit(source_manifest,synthetic,image_root)
    _deadline(deadline)
    model,meta=load_investigator_checkpoint(checkpoint,device=device)
    if (meta['synthetic'] is not synthetic or meta['source_manifest_sha256']!=source_sha
            or meta['validation_items_sha256']!=_items_sha([r['item'] for r in records if r['item']['split']=='validation'])):
        raise ValueError('checkpoint/source binding mismatch')
    import torch
    from PIL import Image
    before={k:v.detach().clone() for k,v in model.state_dict().items()}
    old_threads=torch.get_num_threads();started=time.perf_counter();rows=[]
    from importlib import import_module
    codes=dict(meta['code_sha256s'])
    names=set(codes)|{'investigator_inspection_diagnostic.py','investigator_gpu_train.py',
                      'investigator_gpu_evaluate.py','student_evaluate.py'}
    # Namespace overlays keep this add-on separate from accepted producer files.
    code_paths={name:Path(import_module(f'{__package__}.{name[:-3]}').__file__).resolve()
                for name in sorted(names)}
    for name,path in code_paths.items():
        digest=_sha(path)
        if name in codes and codes[name]!=digest:
            raise ValueError('imported producer code differs from checkpoint identity')
        codes[name]=digest
    out.mkdir(parents=True,exist_ok=False)
    try:
        torch.set_num_threads(2)
        with (out/'pairs.jsonl').open('x') as stream:
            for record in records:
                _deadline(deadline);item=record['item'];raw=record['path'].read_bytes()
                if hashlib.sha256(raw).hexdigest()!=item['image_sha256']:raise ValueError('source image changed')
                with Image.open(io.BytesIO(raw)) as image:
                    image.load()
                    observation=inspect_image(model,image,image_size=meta['config']['image_size'],deadline=deadline)
                row=dict(schema_version=1,method_id=METHOD_ID,synthetic=synthetic,
                    **{k:item[k] for k in ('image_id','dataset_id','group_id','split','label_id','image_sha256')},
                    **pair_metrics(observation,item['label_id']))
                stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n');stream.flush();rows.append(row)
        _deadline(deadline)
        _,final_sha,_=_admit(source_manifest,synthetic,image_root)  # Every image rehashed before success.
        if final_sha!=source_sha or _sha(checkpoint)!=meta['checkpoint_sha256']:
            raise ValueError('source/checkpoint changed; no success receipt')
        if any(not torch.equal(v,model.state_dict()[k]) for k,v in before.items()):
            raise ValueError('diagnostic mutated model state')
        if any(_sha(code_paths[name])!=sha for name,sha in codes.items()):
            raise ValueError('diagnostic source code changed')
        _synchronize(torch.device(device));_deadline(deadline)
        summary=dict(schema_version=1,method_id=METHOD_ID,synthetic=synthetic,
            scope='source_only_first_look',acquisition_cost=COST,splits=summarize(rows),
            caveats=['Training images fitted the checkpoint; validation selected it; neither is independent generalization.',
                     'Minimum-CE oracle and any-correct-pair bound use labels and are not deployable predictions.',
                     'Uniform-random quantities average all 36 pairs; no random draw or later-prefix claim.',
                     'Equal-group weighting averages images within (dataset_id,group_id), then groups equally.'])
        _atomic(out/'summary.json',lambda f:f.write(_json_bytes(summary)))
        receipt=dict(schema_version=1,method_id=METHOD_ID,complete=True,synthetic=synthetic,
            source_manifest_sha256=source_sha,checkpoint_sha256=meta['checkpoint_sha256'],
            original_image_root=document['image_root'],resolved_image_root=str(image_root or document['image_root']),
            source_items_sha256=_items_sha(document['items']),code_sha256s=codes,labels=list(LABELS),
            environment=dict(python=platform.python_version(),torch=str(torch.__version__),cuda=torch.version.cuda,
                device=device,threads=2,precision='float32',amp_enabled=False,tf32=False),
            elapsed_seconds=time.perf_counter()-started,
            outputs={name:_sha(out/name) for name in ('pairs.jsonl','summary.json')})
        _deadline(deadline)
        _atomic(out/'receipt.json',lambda f:f.write(_json_bytes(receipt)))
        return receipt
    finally:torch.set_num_threads(old_threads)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-manifest',required=True);parser.add_argument('--checkpoint',required=True)
    parser.add_argument('--output',required=True);parser.add_argument('--device',choices=('cpu','cuda'),default='cpu')
    parser.add_argument('--max-seconds',type=float,default=600)
    parser.add_argument('--image-root',help='CPU only: relocate image bytes without rewriting the checkpoint-bound manifest')
    args=parser.parse_args()
    if not math.isfinite(args.max_seconds) or args.max_seconds<=0:parser.error('positive finite max-seconds required')
    print(json.dumps(run_diagnostic(args.source_manifest,args.checkpoint,args.output,
        device=args.device,deadline=time.time()+args.max_seconds,image_root=args.image_root),indent=2))


if __name__=='__main__':main()
