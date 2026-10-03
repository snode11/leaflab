"""Dataset-separated matched leaf metrics; no pooled external headline score."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re

from .evaluate import LABELS, evaluate, _measure, write_report

METHOD_ID='leaf_matched_continuation_v1'
COMPACT=('whole_ce','tile_ce','blindfold_reconstruction','blindfold_discriminative','blindfold_combined')
SPECIALISTS=('resnet50','efficientnet_b0','handcrafted_svm')
VLMS=('qwen_pretrained','qwen_lora','openclip','gemma4b')
CONDITIONS=(*COMPACT,'qwen_pretrained','qwen_lora',*SPECIALISTS,'openclip','gemma4b')
ROLES={'plantseg':'test','plantcity':'external','imtiaz':'external'}
SUPPORT={'plantseg':39,'plantcity':842,'imtiaz':59}


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def _bytes(path):
    path=Path(path).absolute()
    if path.resolve()!=path or path.is_symlink() or not path.is_file():
        raise ValueError('regular nonsymlink input required')
    before=path.stat(); raw=path.read_bytes(); after=path.stat()
    signature=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mode,s.st_mtime_ns,s.st_ctime_ns)
    if signature(before)!=signature(after): raise ValueError('input changed during read')
    return raw


def _sha(path):
    path=Path(path).absolute()
    if path.resolve()!=path or path.is_symlink() or not path.is_file():
        raise ValueError('regular nonsymlink hash input required')
    before=path.stat()
    with path.open('rb') as stream: result=hashlib.file_digest(stream,'sha256').hexdigest()
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(
            after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
        raise ValueError('hash input changed')
    return result


def _json(raw):
    def pairs(entries):
        result={}
        for key,value in entries:
            if key in result: raise ValueError('duplicate JSON key')
            result[key]=value
        return result
    def invalid(value): raise ValueError('nonfinite JSON value')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def condition_method(condition):
    if condition in COMPACT: return 'blindfold_leaf_v1'
    if condition in SPECIALISTS: return 'matched_leaf_specialists_v1'
    if condition.startswith('qwen_'): return 'qwen_leaf_lora_v1'
    if condition in ('openclip','gemma4b'): return 'leaf_matched_vlms_v1'
    raise ValueError('unsupported matched condition')


def _population(items,synthetic):
    if type(synthetic) is not bool: raise ValueError('exact synthetic flag required')
    evaluate(items,[])
    for item in items:
        if item.get('dataset_id') not in ROLES or item.get('split')!=ROLES[item['dataset_id']] or not _digest(item.get('image_sha256')):
            raise ValueError('exact admitted nonsource dataset/split/hash required')
    counts=Counter(item['dataset_id'] for item in items)
    if set(counts)!=set(ROLES) or (not synthetic and dict(counts)!=SUPPORT):
        raise ValueError('complete declared PlantSeg/PlantCity/Imtiaz population required')


def _rows(items,rows,condition,synthetic):
    evaluate(items,rows)
    population={r['image_id']:r for r in items}
    for row in rows:
        if 'truth' in row:
            raise ValueError('prediction must not carry truth')
        if (type(row.get('schema_version')) is not int or row['schema_version']!=1
                or row.get('method_id')!=condition_method(condition) or row.get('condition')!=condition
                or row.get('synthetic') is not synthetic
                or any(row.get(k)!=population[row['image_id']].get(k) or k not in row
                       for k in ('dataset_id','group_id','image_sha256','split'))):
            raise ValueError('native prediction identity differs from governed population')
    if not rows: return
    if condition in COMPACT:
        from .blindfold_evaluate import _validate_rows
        _validate_rows(items,rows)
    elif condition in SPECIALISTS:
        from .matched_specialists import validate_rows
        # Producer resume checks an ordered prefix. Evaluation instead validates
        # each retained row against its exact authority, counting every absent ID.
        validate_rows([population[r['image_id']] for r in rows],rows,condition,synthetic)
    else:
        from .matched_vlms import validate_rows
        validate_rows(items,rows,condition,synthetic)


def evaluate_matched(items,streams,*,synthetic=False):
    """All twelve conditions share one authority, never a successful-row intersection."""
    _population(items,synthetic)
    if type(streams) is not dict or set(streams)!=set(CONDITIONS):
        raise ValueError('exact twelve matched streams required; no student')
    for condition in CONDITIONS: _rows(items,streams[condition],condition,synthetic)
    pairs=[(condition,'whole_ce') for condition in CONDITIONS if condition!='whole_ce']
    pairs.append(('qwen_lora','qwen_pretrained'))
    datasets={}
    for dataset,split in ROLES.items():
        selected=sorted((r for r in items if r['dataset_id']==dataset),key=lambda r:r['image_id'])
        ids={r['image_id'] for r in selected}
        metrics,correctness={},{}
        for condition in CONDITIONS:
            rows={r['image_id']:r for r in streams[condition] if r['image_id'] in ids}
            metrics[condition],correctness[condition]=_measure(selected,rows)
        paired={}
        for condition,baseline in pairs:
            after,before=correctness[condition],correctness[baseline]
            counts=Counter('both_correct' if after[k] and before[k] else 'harmed' if before[k]
                           else 'repaired' if after[k] else 'both_wrong' for k in before)
            paired[condition+'_vs_'+baseline]=dict(condition=condition,baseline=baseline,n_images=len(selected),
                **{key:counts[key] for key in ('repaired','harmed','both_correct','both_wrong')},
                accuracy_delta=metrics[condition]['accuracy']-metrics[baseline]['accuracy'],
                macro_f1_delta=metrics[condition]['macro_f1']-metrics[baseline]['macro_f1'])
        datasets[dataset]={split:dict(n_images=len(selected),conditions=metrics,paired=paired)}
    return dict(schema_version=1,method_id=METHOD_ID,synthetic=synthetic,label_ids=list(LABELS),
        condition_ids=list(CONDITIONS),population_count=len(items),datasets=datasets,
        denominator_policy='all governed images, including invalid/error/missing outputs',
        claim_scope='one-seed descriptive exploratory cross-dataset assessment; no pooled headline or confirmatory inference')


def validate_streams(streams):
    """Closed descriptor format; creation does not touch checkpoints or outputs."""
    if type(streams) is not dict or set(streams)!=set(CONDITIONS):
        raise ValueError('exact twelve stream descriptors required')
    seen=set()
    for condition,entry in streams.items():
        if type(entry) is not dict or set(entry)!={'predictions','checkpoint'}:
            raise ValueError('stream requires predictions and checkpoint keys')
        if (entry['checkpoint'] is None)!=(condition in ('qwen_pretrained','gemma4b')):
            raise ValueError('condition checkpoint identity differs')
        for key,value in entry.items():
            if value is None: continue
            if (type(value) is not str or not Path(value).is_absolute() or str(Path(value))!=value
                    or '..' in Path(value).parts or any(ord(c)<32 for c in value)):
                raise ValueError('canonical absolute stream paths required')
        if entry['predictions'] in seen: raise ValueError('conditions cannot alias one prediction file')
        seen.add(entry['predictions'])
    return streams


def write_streams(path,streams):
    write_report(path,validate_streams(streams))


def _manifests(manifest_path,source_manifest_path,synthetic):
    from .automatic_data import load_whole_image_manifest
    from .data import _items, _check_leakage
    documents=[]; hashes=[]
    for path,purpose in ((manifest_path,'predict'),(source_manifest_path,'train')):
        raw=_bytes(path); value=_json(raw)
        if (type(value) is not dict or type(value.get('schema_version')) is not int or value['schema_version']!=1
                or value.get('synthetic') is not synthetic or value.get('labels')!=list(LABELS)
                or value.get('workflow')!='automatic_leaf_whole_image_v1' or value.get('input_kind')!='whole_image'):
            raise ValueError('admitted whole-image manifest identity required')
        if synthetic:
            value['items']=_items(value.get('items'),value.get('image_root'))
        else:
            value=load_whole_image_manifest(path,purpose=purpose)
        if _bytes(path)!=raw: raise ValueError('manifest changed during metadata validation')
        documents.append(value); hashes.append(hashlib.sha256(raw).hexdigest())
    target,source=documents
    _population(target['items'],synthetic)
    evaluate(source['items'],[])
    if any(r['dataset_id'] not in ('plantvillage','plantseg') or r['split'] not in ('train','validation') for r in source['items']):
        raise ValueError('full source train/validation ancestry required')
    for split in ('train','validation'):
        if {r['label_id'] for r in source['items'] if r['split']==split}!=set(LABELS):
            raise ValueError('full source must include all classes in train and validation')
    if not synthetic and Counter(r['split'] for r in source['items'])!={'train':580,'validation':138}:
        raise ValueError('exact 580/138 source ancestry required')
    for key in ('source_cohort','source_cohort_sha256','image_root'):
        if target.get(key)!=source.get(key): raise ValueError('target and fit source ancestry differs')
    if not synthetic:
        left,right=dict(target['admission']),dict(source['admission'])
        if left.pop('role')!='heldout' or right.pop('role')!='source' or left!=right:
            raise ValueError('target and source admission parent identities differ')
    _check_leakage(source['items']+target['items'])
    return target['items'],hashes


def _codes(value):
    return type(value) is dict and bool(value) and all(type(k) is str and k and _digest(v) for k,v in value.items())


def _binding(condition,entry,raw,manifest_hash,source_hash,synthetic):
    sidecar=Path(entry['predictions']+'.binding.json'); side_raw=_bytes(sidecar); binding=_json(side_raw)
    expected=dict(schema_version=1,method_id=condition_method(condition),condition=condition,synthetic=synthetic,
                  manifest_sha256=manifest_hash,output_sha256=hashlib.sha256(raw).hexdigest())
    if (type(binding) is not dict or any(_canonical(binding.get(k))!=_canonical(v) for k,v in expected.items())
            or not _codes(binding.get('code_sha256s'))):
        raise ValueError('completed native prediction binding differs')
    checkpoint_hash=_sha(Path(entry['checkpoint'])) if entry['checkpoint'] else None
    if 'checkpoint_sha256' not in binding or binding['checkpoint_sha256']!=checkpoint_hash:
        raise ValueError('selected checkpoint digest differs from prediction binding')
    if condition in COMPACT:
        # Native compact bindings predate source_manifest_sha256. Read only the
        # weights-only envelope, never construct the model or execute its state.
        import torch
        try:
            saved=torch.load(io.BytesIO(_bytes(Path(entry['checkpoint']))),map_location='cpu',weights_only=True)
        except Exception as exc:
            raise ValueError('unreadable compact selected checkpoint') from exc
        if (type(saved) is not dict or saved.get('method_id')!='blindfold_leaf_v1'
                or saved.get('condition')!=condition or saved.get('labels')!=list(LABELS)
                or saved.get('synthetic') is not synthetic or type(saved.get('binding')) is not dict
                or saved['binding'].get('manifest_sha256')!=source_hash
                or saved['binding'].get('code_sha256s')!=binding['code_sha256s']):
            raise ValueError('compact selected checkpoint source/condition/labels differ')
    else:
        if binding.get('source_manifest_sha256')!=source_hash:
            raise ValueError('prediction binding names another fit source')
        if condition in SPECIALISTS:
            if binding.get('labels')!=list(LABELS) or type(binding.get('recipe')) is not dict or not binding['recipe']:
                raise ValueError('specialist labels/recipe missing')
        elif condition.startswith('qwen_'):
            from .qwen_runtime import MODEL_ID,MODEL_REVISION,PROMPT_SHA256,PARSER_VERSION
            fixed=dict(labels=list(LABELS),model_id=MODEL_ID,model_revision=MODEL_REVISION,
                       prompt_sha256=PROMPT_SHA256,parser_version=PARSER_VERSION,adapter_sha256=checkpoint_hash)
            if (any(binding.get(k)!=v for k,v in fixed.items()) or not _digest(binding.get('snapshot_sha256'))
                    or not _codes(binding.get('adapter_code_sha256s'))):
                raise ValueError('native Qwen model/prompt/adapter provenance differs')
        else:
            model=binding.get('model_identity')
            if (type(model) is not dict or model.get('labels')!=list(LABELS)
                    or any(not model.get(k) for k in ('model_id','revision','precision','prompts','preprocessing'))
                    or not _codes(model.get('asset_sha256s'))
                    or (condition=='openclip' and model['asset_sha256s'].get('checkpoint')!=checkpoint_hash)):
                raise ValueError('pretrained model/label/asset identity incomplete')
    return binding,hashlib.sha256(side_raw).hexdigest(),checkpoint_hash


def evaluate_files(*,manifest_path,source_manifest_path,streams_path,synthetic=False):
    items,(manifest_hash,source_hash)=_manifests(manifest_path,source_manifest_path,synthetic)
    raw_streams=_bytes(streams_path); descriptors=validate_streams(_json(raw_streams))
    streams,bindings={},{}
    hashes=dict(manifest=manifest_hash,source_manifest=source_hash,streams=hashlib.sha256(raw_streams).hexdigest())
    for condition in CONDITIONS:
        entry=descriptors[condition]; raw=_bytes(Path(entry['predictions']))
        if raw and not raw.endswith(b'\n'): raise ValueError('incomplete prediction JSONL tail')
        binding,binding_hash,checkpoint_hash=_binding(condition,entry,raw,manifest_hash,source_hash,synthetic)
        streams[condition]=[_json(line) for line in raw.splitlines()]
        bindings[condition]=binding
        hashes[condition]=dict(predictions=hashlib.sha256(raw).hexdigest(),binding=binding_hash,checkpoint=checkpoint_hash)
    report=evaluate_matched(items,streams,synthetic=synthetic)
    report.update(input_sha256=hashes,prediction_bindings=bindings,stream_descriptors=descriptors)
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('manifest','source-manifest','streams','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--synthetic',action='store_true')
    args=parser.parse_args(argv)
    report=evaluate_files(manifest_path=args.manifest,source_manifest_path=args.source_manifest,
                          streams_path=args.streams,synthetic=args.synthetic)
    write_report(args.output,report)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
