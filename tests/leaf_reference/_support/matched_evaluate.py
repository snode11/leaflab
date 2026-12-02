import hashlib
import importlib
import json
import math
from pathlib import Path

LABELS=['early_blight','late_blight','leaf_mold']
COMPACT=['whole_ce','tile_ce','blindfold_reconstruction','blindfold_discriminative','blindfold_combined']
CONDITIONS=COMPACT+['qwen_pretrained','qwen_lora','resnet50','efficientnet_b0','handcrafted_svm','openclip','gemma4b']


def module():
    return importlib.import_module('experiments.leaf_reference.matched_evaluate')


def population():
    return [dict(image_id=f'{source}-{i}',dataset_id=source,group_id=f'{source}-{i}',
        image_sha256=hashlib.sha256(f'{source}-{i}'.encode()).hexdigest(),
        split='test' if source=='plantseg' else 'external',label_id=label,eligibility='leaf')
        for source in ('plantseg','plantcity','imtiaz') for i,label in enumerate(LABELS)]


def row(item,condition,choice=None):
    choice=LABELS.index(item['label_id']) if choice is None else choice
    method=('blindfold_leaf_v1' if condition in COMPACT else 'qwen_leaf_lora_v1' if condition.startswith('qwen_')
            else 'matched_leaf_specialists_v1' if condition in ('resnet50','efficientnet_b0','handcrafted_svm')
            else 'leaf_matched_vlms_v1')
    result=dict(schema_version=1,method_id=method,condition=condition,synthetic=True,status='valid',
                predicted_label=LABELS[choice],**{k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')})
    scores=[.8 if i==choice else .1 for i in range(3)]
    if condition in COMPACT:
        errors=[.1 if i==choice else .3 for i in range(3)]
        exps=[math.exp(-v/.05) for v in errors]
        result['probabilities']=[v/sum(exps) for v in exps]
        for key in ('class_errors','tile_errors','context_class_errors','context_tile_errors'):
            result[key]=(None if not condition.startswith('blindfold_') else
                         [errors[:] for _ in range(16)] if 'tile' in key else errors[:])
    elif condition in ('resnet50','efficientnet_b0','handcrafted_svm'):
        result['probabilities']=None if condition=='handcrafted_svm' else scores
        if condition=='handcrafted_svm': result['decision_scores']=[2. if i==choice else -1. for i in range(3)]
    else:
        result.update(raw_text=LABELS[choice],parser_version='qwen_leaf_exact_v1' if condition.startswith('qwen_') else 'matched_strip_exact_v1')
        if not condition.startswith('qwen_'): result['usage']={}
        if condition=='openclip': result.update(cosine_similarities=scores,score_label_ids=LABELS)
    return result


def streams():
    return {condition:[row(item,condition) for item in population()] for condition in CONDITIONS}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,value):
    path.write_text(json.dumps(value,sort_keys=True)+'\n')


def file_fixture(tmp_path,*,codes=None):
    import torch
    images=tmp_path/'images'; images.mkdir()
    target=population()
    source=[dict(image_id=f'{split}-{i}',dataset_id='plantvillage',group_id=f'{split}-{i}',
        image_sha256=hashlib.sha256(f'{split}-{i}'.encode()).hexdigest(),split=split,
        label_id=label,eligibility='leaf') for split in ('train','validation') for i,label in enumerate(LABELS)]
    for item in target+source:
        item['image_path']=item['image_id']+'.jpg'
        (images/item['image_path']).write_bytes(b'metadata placeholder, not decoded')
    common=dict(schema_version=1,synthetic=True,labels=LABELS,workflow='automatic_leaf_whole_image_v1',
        input_kind='whole_image',image_root=str(images),source_cohort='synthetic-authority',source_cohort_sha256='a'*64)
    manifest=tmp_path/'heldout.json'; source_path=tmp_path/'source.json'
    save(manifest,dict(common,items=target)); save(source_path,dict(common,items=source))
    descriptors={}
    for condition,rows in streams().items():
        p=tmp_path/(condition+'.jsonl'); p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
        checkpoint=None
        codes=codes or {'generated.py':'b'*64}
        if condition not in ('qwen_pretrained','gemma4b'):
            checkpoint=tmp_path/(condition+'.pt')
            if condition in COMPACT:
                torch.save(dict(method_id='blindfold_leaf_v1',condition=condition,labels=LABELS,synthetic=True,
                    binding=dict(manifest_sha256=sha(source_path),code_sha256s=codes)),checkpoint)
            else: checkpoint.write_bytes(('generated selected '+condition).encode())
        b=dict(schema_version=1,method_id=module().condition_method(condition),condition=condition,synthetic=True,
            manifest_sha256=sha(manifest),checkpoint_sha256=sha(checkpoint) if checkpoint else None,
            output_sha256=sha(p),code_sha256s=codes)
        if condition not in COMPACT:
            b.update(source_manifest_sha256=sha(source_path),labels=LABELS)
        if condition.startswith('qwen_'):
            from experiments.leaf_reference.qwen_runtime import MODEL_ID,MODEL_REVISION,PROMPT_SHA256,PARSER_VERSION
            b.update(model_id=MODEL_ID,model_revision=MODEL_REVISION,snapshot_sha256='c'*64,
                prompt_sha256=PROMPT_SHA256,parser_version=PARSER_VERSION,adapter_code_sha256s=codes,
                adapter_sha256=b['checkpoint_sha256'])
        elif condition in ('openclip','gemma4b'):
            b['model_identity']=dict(model_id='synthetic-'+condition,revision='synthetic',precision='fp32',
                labels=LABELS,prompts=['fixed'],preprocessing={'fixture':True},
                asset_sha256s={'checkpoint':b['checkpoint_sha256']} if checkpoint else {'config':'c'*64},
                device='cpu',libraries={})
        elif condition in ('resnet50','efficientnet_b0','handcrafted_svm'):
            b['recipe']={'seed':20260921,'synthetic':True}
        save(Path(str(p)+'.binding.json'),b)
        descriptors[condition]=dict(predictions=str(p),checkpoint=str(checkpoint) if checkpoint else None)
    descriptor=tmp_path/'streams.json'; save(descriptor,descriptors)
    return dict(manifest_path=manifest,source_manifest_path=source_path,streams_path=descriptor)
