"""Twelve truth-free generated streams on one declared nonsource population."""
import copy
import hashlib
import importlib
import json
import math
from pathlib import Path
import subprocess
import sys

import pytest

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


def test_dataset_separation_exact_denominators_and_paired_cases():
    rows=streams()
    rows['qwen_lora'].pop(0)
    rows['qwen_lora'][0].update(status='invalid',raw_text='not a label',predicted_label=None)
    rows['qwen_lora'][1]=row(population()[2],'qwen_lora',choice=0)
    result=module().evaluate_matched(population(),rows,synthetic=True)
    assert result['condition_ids']==CONDITIONS and result['population_count']==9
    assert 'pooled' not in result and 'accuracy' not in result
    test=result['datasets']['plantseg']['test']
    metric=test['conditions']['qwen_lora']
    assert metric['n_images']==3 and metric['accuracy']==0
    assert metric['status_counts']=={'invalid':1,'missing':1,'valid':1}
    assert sum(map(sum,metric['confusion_matrix']))==3
    assert result['datasets']['plantcity']['external']['conditions']['qwen_lora']['accuracy']==1
    pair=test['paired']['qwen_lora_vs_qwen_pretrained']
    assert pair['harmed']==3 and pair['repaired']==0 and pair['accuracy_delta']==-1
    assert 'exploratory' in result['claim_scope']


@pytest.mark.parametrize('fault',['missing_condition','extra_student','unknown','duplicate','truth','split','dataset',
    'group','image_hash','synthetic','method','scores','error_label','qwen_parse','gemma_parse','clip_labels','svm_scores'])
def test_native_schema_and_common_cohort_refusals(fault):
    rows=streams(); first=rows['qwen_lora'][0]
    if fault=='missing_condition': rows.pop('whole_ce')
    if fault=='extra_student': rows['blindfold_student']=[]
    if fault=='unknown': first['image_id']='foreign'
    if fault=='duplicate': rows['qwen_lora'].append(copy.deepcopy(first))
    if fault=='truth': first['label_id']=LABELS[0]
    if fault=='split': first['split']='validation'
    if fault=='dataset': first['dataset_id']='plantvillage'
    if fault=='group': first['group_id']='wrong'
    if fault=='image_hash': first['image_sha256']='0'*64
    if fault=='synthetic': first['synthetic']=False
    if fault=='method': first['method_id']='other'
    if fault=='scores': rows['resnet50'][0]['probabilities']=[.4]*3
    if fault=='error_label': first['status']='error'
    if fault=='qwen_parse': first['raw_text']=' early_blight '
    if fault=='gemma_parse': rows['gemma4b'][0]['raw_text']='not a class'
    if fault=='clip_labels': rows['openclip'][0]['score_label_ids']=list(reversed(LABELS))
    if fault=='svm_scores': rows['handcrafted_svm'][0]['decision_scores']=[-1.,2.,-1.]
    with pytest.raises(ValueError): module().evaluate_matched(population(),rows,synthetic=True)


def test_entire_missing_stream_is_reported_not_intersected():
    rows=streams(); rows['gemma4b']=[]
    result=module().evaluate_matched(population(),rows,synthetic=True)
    for splits in result['datasets'].values():
        for value in splits.values():
            assert value['conditions']['gemma4b']['status_counts']=={'missing':3}
            assert value['conditions']['gemma4b']['macro_f1']==0


@pytest.mark.parametrize('fault',['mixed_source','wrong_external_role','duplicate_population','nonleaf','bad_hash'])
def test_population_cannot_redefine_the_comparison(fault):
    items=population()
    if fault=='mixed_source': items[0]['split']='validation'
    if fault=='wrong_external_role': items[0]['split']='external'
    if fault=='duplicate_population': items.append(copy.deepcopy(items[0]))
    if fault=='nonleaf': items[0]['eligibility']='fruit'
    if fault=='bad_hash': items[0]['image_sha256']='not-a-hash'
    with pytest.raises(ValueError): module().evaluate_matched(items,streams(),synthetic=True)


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


def test_bound_cli_report_and_no_clobber(tmp_path):
    paths=file_fixture(tmp_path); report_path=tmp_path/'report.json'
    args=['--manifest',str(paths['manifest_path']),'--source-manifest',str(paths['source_manifest_path']),
          '--streams',str(paths['streams_path']),'--output',str(report_path),'--synthetic']
    assert module().main(args)==0
    before=report_path.read_bytes(); result=json.loads(before)
    assert result['input_sha256']['manifest']==sha(paths['manifest_path'])
    assert len(result['prediction_bindings'])==12
    assert result['prediction_bindings']['qwen_lora']['source_manifest_sha256']==sha(paths['source_manifest_path'])
    assert module().main(args)==0 and report_path.read_bytes()==before


@pytest.mark.parametrize('fault',['output','manifest','source','labels','checkpoint','compact_source','condition',
    'code','qwen_adapter','qwen_prompt','model_identity','descriptor_missing','descriptor_symlink','ancestor','role'])
def test_file_binding_refusal_before_report(tmp_path,fault):
    paths=file_fixture(tmp_path); descriptors=json.loads(paths['streams_path'].read_text())
    condition='resnet50'; binding_path=Path(descriptors[condition]['predictions']+'.binding.json')
    binding=json.loads(binding_path.read_text())
    if fault=='output': binding['output_sha256']='0'*64
    if fault=='manifest': binding['manifest_sha256']='0'*64
    if fault=='source': binding['source_manifest_sha256']='0'*64
    if fault=='labels': binding['labels']=list(reversed(LABELS))
    if fault=='checkpoint': Path(descriptors[condition]['checkpoint']).write_bytes(b'changed checkpoint')
    if fault=='condition': binding['condition']='efficientnet_b0'
    if fault=='code': binding['code_sha256s']={}
    save(binding_path,binding)
    if fault=='compact_source':
        import torch
        p=Path(descriptors['whole_ce']['checkpoint']); saved=torch.load(p,weights_only=True)
        saved['binding']['manifest_sha256']='0'*64; torch.save(saved,p)
        bp=Path(descriptors['whole_ce']['predictions']+'.binding.json'); b=json.loads(bp.read_text()); b['checkpoint_sha256']=sha(p); save(bp,b)
    if fault in ('qwen_adapter','qwen_prompt','model_identity'):
        name='gemma4b' if fault=='model_identity' else 'qwen_lora'
        bp=Path(descriptors[name]['predictions']+'.binding.json'); b=json.loads(bp.read_text())
        if fault=='qwen_adapter': b['adapter_sha256']='0'*64
        if fault=='qwen_prompt': b['prompt_sha256']='0'*64
        if fault=='model_identity': b['model_identity']['labels']=list(reversed(LABELS))
        save(bp,b)
    if fault=='descriptor_missing': descriptors.pop('gemma4b'); save(paths['streams_path'],descriptors)
    if fault=='descriptor_symlink':
        p=paths['streams_path']; moved=tmp_path/'moved.json'; p.rename(moved); p.symlink_to(moved)
    if fault in ('ancestor','role'):
        p=paths['manifest_path']; document=json.loads(p.read_text())
        if fault=='ancestor': document['source_cohort_sha256']='d'*64
        else: document['items'][0]['split']='validation'
        save(p,document)
    with pytest.raises(ValueError): module().evaluate_files(**paths,synthetic=True)


def test_stream_descriptor_is_fixed_and_immutable(tmp_path):
    paths=file_fixture(tmp_path); values=json.loads(paths['streams_path'].read_text())
    output=tmp_path/'canonical.json'; module().write_streams(output,values)
    original=output.read_bytes(); module().write_streams(output,values)
    assert output.read_bytes()==original
    values['resnet50']['checkpoint']='../escape'
    with pytest.raises(ValueError): module().write_streams(output,values)
    assert output.read_bytes()==original


def test_specialist_missing_interior_rows_remain_in_full_denominator():
    rows=streams(); rows['resnet50'].pop(1)
    result=module().evaluate_matched(population(),rows,synthetic=True)
    metric=result['datasets']['plantseg']['test']['conditions']['resnet50']
    assert metric['accuracy']==pytest.approx(2/3) and metric['status_counts']=={'valid':2,'missing':1}


def test_compact_stream_cannot_smuggle_truth_under_generic_key():
    rows=streams(); rows['whole_ce'][0]['truth']=LABELS[0]
    with pytest.raises(ValueError,match='truth'):
        module().evaluate_matched(population(),rows,synthetic=True)


def test_native_vlm_formatter_and_no_eager_model_network_imports():
    from experiments.leaf_reference.matched_vlms import make_row
    rows=streams()
    for condition in ('qwen_pretrained','qwen_lora','openclip','gemma4b'):
        rows[condition]=[make_row(item,dict(raw_text=item['label_id'],usage={},
            cosine_similarities=[.8 if label==item['label_id'] else .1 for label in LABELS]),condition,True)
            for item in population()]
    assert module().evaluate_matched(population(),rows,synthetic=True)['population_count']==9
    script='''
import builtins, socket
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in {'torch','torchvision','transformers','open_clip','sklearn','skimage'}:
        raise AssertionError('eager model import: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
socket.socket = lambda *a, **k: (_ for _ in ()).throw(AssertionError('network'))
import experiments.leaf_reference.matched_evaluate
import experiments.leaf_reference.matched_export
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
