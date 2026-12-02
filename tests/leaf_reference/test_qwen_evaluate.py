"""Generated truth-free Qwen rows; no images, runtimes, providers or models."""
import importlib
import hashlib
import json
import subprocess
import sys
import types

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.qwen_evaluate')


def items():
    labels = ('early_blight','late_blight','leaf_mold')
    return [dict(image_id=str(i),dataset_id='plantvillage' if i < 3 else 'plantseg',
                 split='validation',group_id='g'+str(i),image_sha256=f'{i:064x}',
                 eligibility='leaf',label_id=labels[i % 3]) for i in range(6)]


def row(i, *, condition='qwen_lora', status='valid', label=None):
    item = items()[i]
    return dict(schema_version=1,method_id='qwen_leaf_lora_v1',condition=condition,synthetic=True,
                **{k:item[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
                status=status,predicted_label=(label or item['label_id']) if status == 'valid' else None,
                raw_text=(label or item['label_id']) if status == 'valid' else '',parser_version='qwen_leaf_exact_v1')


def test_full_denominator_and_paired_before_after():
    predictions = [row(0),row(1,label='early_blight'),row(3,status='invalid'),row(4,status='error')]
    base = [row(i,condition='qwen_pretrained') for i in range(6)]
    report = module().evaluate_qwen(items(),predictions,baseline_predictions=base)
    metric = report['sources']['plantvillage']['validation']
    assert metric['accuracy'] == pytest.approx(1/3)
    assert metric['macro_f1'] == pytest.approx(2/9)
    assert metric['paired']['harmed'] == 2 and metric['paired']['repaired'] == 0
    assert metric['paired']['accuracy_delta'] == pytest.approx(-2/3)
    assert metric['paired']['macro_f1_delta'] == pytest.approx(-7/9)
    assert metric['status_counts'] == {'valid':2,'missing':1}
    other = report['sources']['plantseg']['validation']
    assert other['status_counts'] == {'invalid':1,'error':1,'missing':1}
    assert other['n_images'] == 3 and other['accuracy'] == 0
    assert sum(map(sum,other['confusion_matrix'])) == 3
    assert report['population_count'] == 6 and report['synthetic'] is True
    assert 'pooled_accuracy' not in report


@pytest.mark.parametrize('fault', ['id','dataset','group','sha','split','truth','method','condition',
                                  'synthetic','status','label','duplicate','missing_field','baseline'])
def test_invalid_identity_or_output_refuses(fault):
    rows = [row(0),row(1)]
    r = rows[0]
    if fault == 'id': r['image_id'] = 'outside'
    if fault == 'dataset': r['dataset_id'] = 'plantcity'
    if fault == 'group': r['group_id'] = 'other'
    if fault == 'sha': r['image_sha256'] = 'f'*64
    if fault == 'split': r['split'] = 'train'
    if fault == 'truth': r['true_label_id'] = 'early_blight'
    if fault == 'method': r['method_id'] = 'blindfold_leaf_v1'
    if fault == 'condition': r['condition'] = 'other'
    if fault == 'synthetic': r['synthetic'] = False
    if fault == 'status': r['status'] = 'invalid'
    if fault == 'label': r['predicted_label'] = 'healthy'
    if fault == 'duplicate': rows.append(rows[0])
    if fault == 'missing_field': del r['group_id']
    kwargs = {'baseline_predictions':[row(0)]} if fault == 'baseline' else {}
    with pytest.raises(ValueError): module().evaluate_qwen(items(),rows,**kwargs)


@pytest.mark.parametrize('fault', ['train','heldout','missing_hash','empty_stream'])
def test_source_validation_authority(fault):
    population = items(); predictions = [row(0)]
    if fault == 'train': population[0]['split'] = 'train'
    if fault == 'heldout': population[0]['dataset_id'] = 'plantcity'
    if fault == 'missing_hash': del population[0]['image_sha256']
    if fault == 'empty_stream': predictions = []
    with pytest.raises(ValueError): module().evaluate_qwen(population,predictions)


def files(tmp_path,monkeypatch,*,full_source=True):
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(synthetic=True,items=items())))
    fake = types.ModuleType('experiments.leaf_reference.automatic_data')
    fake.load_whole_image_manifest = lambda path,purpose:json.loads(path.read_text())
    monkeypatch.setitem(sys.modules,fake.__name__,fake)
    paths = []
    for condition in ('qwen_lora','qwen_pretrained'):
        path = tmp_path/(condition+'.jsonl')
        path.write_text(''.join(json.dumps(row(i,condition=condition))+'\n' for i in range(6)))
        binding = dict(schema_version=1,method_id='qwen_leaf_lora_v1',condition=condition,synthetic=True,
                       output_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                       manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                       model_id='Qwen/Qwen3-VL-4B-Instruct',model_revision='ebb281ec70b05090aa6165b016eac8ec08e71b17',
                       adapter_sha256='a'*64 if condition == 'qwen_lora' else None,
                       prompt_sha256='b'*64,code_sha256s={'qwen_train.py':'c'*64},
                       snapshot_sha256='e'*64,parser_version='qwen_leaf_exact_v1',
                       labels=['early_blight','late_blight','leaf_mold'])
        sidecar = tmp_path/(condition+'.jsonl.binding.json'); sidecar.write_text(json.dumps(binding))
        paths.append((path,sidecar))
    output = tmp_path/'report.json'
    args = ['--manifest',str(manifest),'--predictions',str(paths[0][0]),
            '--baseline-predictions',str(paths[1][0]),'--output',str(output)]
    if full_source: full_source_manifest(manifest,paths)
    return manifest,paths,output,args


def test_cli_exact_paired_binding_immutable_report(tmp_path,monkeypatch):
    manifest,paths,output,args = files(tmp_path,monkeypatch)
    assert module().main(args) == 0
    original = output.read_bytes()
    assert module().main(args) == 0 and output.read_bytes() == original
    report = json.loads(original)
    assert report['input_sha256']['manifest'] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert report['sources']['plantseg']['validation']['paired']['accuracy_delta'] == 0
    binding = json.loads(paths[0][1].read_text()); binding['adapter_sha256'] = 'd'*64
    paths[0][1].write_text(json.dumps(binding))
    with pytest.raises(ValueError,match='conflict'): module().main(args)
    assert output.read_bytes() == original


@pytest.mark.parametrize('fault', ['output','manifest','method','condition','synthetic','revision','adapter',
                                  'prompt','code','partial','real_subset'])
def test_cli_tampering_or_unmatched_comparison_refuses(tmp_path,monkeypatch,fault):
    manifest,paths,output,args = files(tmp_path,monkeypatch)
    binding = json.loads(paths[0][1].read_text())
    if fault in ('output','manifest'): binding[fault+'_sha256'] = 'd'*64
    if fault == 'method': binding['method_id'] = 'old'
    if fault == 'condition': binding['condition'] = 'qwen_pretrained'
    if fault == 'synthetic': binding['synthetic'] = False
    if fault == 'revision': binding['model_revision'] = 'd'*40
    if fault == 'adapter': binding['adapter_sha256'] = None
    if fault == 'prompt': binding['prompt_sha256'] = 'd'*64
    if fault == 'code': binding['code_sha256s'] = {'qwen_train.py':'d'*64}
    if fault == 'partial': del binding['output_sha256']
    if fault == 'real_subset':
        data = json.loads(manifest.read_text()); data['synthetic'] = False
        manifest.write_text(json.dumps(data))
    paths[0][1].write_text(json.dumps(binding))
    with pytest.raises(ValueError): module().main(args)
    assert not output.exists()


def test_import_traps_optional_ml_and_network():
    script = '''
import builtins,socket
original=builtins.__import__
def guard(name,*args,**kwargs):
    if name.split('.')[0] in ('torch','transformers','peft','PIL','numpy'):
        raise AssertionError(name)
    return original(name,*args,**kwargs)
builtins.__import__=guard
def refuse(*args,**kwargs): raise AssertionError('network')
socket.socket=refuse
from experiments.leaf_reference.qwen_evaluate import evaluate_qwen
'''
    result = subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode == 0,result.stderr


@pytest.mark.parametrize('raw', [' early_blight','early_blight\n','EARLY_BLIGHT','{"label":"early_blight"}', 'late_blight'])
def test_valid_label_cannot_disagree_with_exact_raw_parser(raw):
    prediction = row(0)
    prediction['raw_text'] = raw
    with pytest.raises(ValueError,match='parser'):
        module().evaluate_qwen(items(),[prediction])


def test_invalid_status_cannot_discard_valid_raw_label():
    prediction = row(0,status='invalid')
    prediction['raw_text'] = 'early_blight'
    with pytest.raises(ValueError,match='parser'):
        module().evaluate_qwen(items(),[prediction])


def test_exact_invalid_text_preserved_and_counted():
    prediction = row(0,status='invalid')
    prediction['raw_text'] = 'early_blight\n'
    report = module().evaluate_qwen(items(),[prediction])
    assert report['sources']['plantvillage']['validation']['status_counts'] == {'invalid':1,'missing':2}
    assert prediction['raw_text'] == 'early_blight\n'


def full_source_manifest(manifest,paths):
    data = json.loads(manifest.read_text())
    data['items'] += [dict(item,image_id='train-'+item['image_id'],group_id='train-'+item['group_id'],
                         image_sha256=f'{i+100:064x}',split='train') for i,item in enumerate(items()[:3])]
    manifest.write_text(json.dumps(data))
    for _,sidecar in paths:
        binding = json.loads(sidecar.read_text())
        binding['manifest_sha256'] = hashlib.sha256(manifest.read_bytes()).hexdigest()
        sidecar.write_text(json.dumps(binding))


def test_cli_full_source_binding_evaluates_only_validation(tmp_path,monkeypatch):
    manifest,paths,output,args = files(tmp_path,monkeypatch)
    calls = []
    loader = sys.modules['experiments.leaf_reference.automatic_data']
    def load(path,purpose):
        calls.append(purpose)
        return json.loads(path.read_text())
    loader.load_whole_image_manifest = load
    assert module().main(args) == 0
    report = json.loads(output.read_text())
    assert calls == ['train']
    assert report['population_count'] == 6
    assert report['input_sha256']['manifest'] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert sum(r['validation']['n_images'] for r in report['sources'].values()) == 6


def test_cli_validation_only_manifest_cannot_claim_adapter_training_authority(tmp_path,monkeypatch):
    _,_,output,args = files(tmp_path,monkeypatch,full_source=False)
    with pytest.raises(ValueError,match='source'):
        module().main(args)
    assert not output.exists()


def test_training_prediction_refused_even_with_rebound_output_digest(tmp_path,monkeypatch):
    manifest,paths,output,args = files(tmp_path,monkeypatch)
    training = next(item for item in json.loads(manifest.read_text())['items'] if item['split'] == 'train')
    prediction = row(0)
    prediction.update({k:training[k] for k in ('image_id','group_id','image_sha256','split')})
    paths[0][0].write_text(json.dumps(prediction)+'\n')
    binding = json.loads(paths[0][1].read_text())
    binding['output_sha256'] = hashlib.sha256(paths[0][0].read_bytes()).hexdigest()
    paths[0][1].write_text(json.dumps(binding))
    with pytest.raises(ValueError,match='image ID'): module().main(args)
    assert not output.exists()


def test_actual_fake_producer_to_cli_without_loader_patch(tmp_path):
    from tests.leaf_reference._support.qwen_train import fixture, factory
    from tests.leaf_reference._support.qwen_runtime import snapshot
    from experiments.leaf_reference.qwen_train import fit_qwen, predict_qwen
    manifest = fixture(tmp_path)
    snap = snapshot(tmp_path)
    calls = []
    fit_qwen(manifest,tmp_path/'fit',snapshot=snap,epochs=1,synthetic=True,runtime_factory=factory(calls))
    outputs = []
    for condition in ('qwen_pretrained','qwen_lora'):
        output = tmp_path/(condition+'.jsonl')
        predict_qwen(manifest,output,snapshot=snap,condition=condition,synthetic=True,
                     checkpoint=tmp_path/'fit/selected.pt' if condition == 'qwen_lora' else None,
                     runtime_factory=factory(calls))
        outputs.append(output)
    report = tmp_path/'report.json'
    args = ['--manifest',str(manifest),'--predictions',str(outputs[1]),
            '--baseline-predictions',str(outputs[0]),'--output',str(report),'--synthetic']
    assert module().main(args) == 0
    value = json.loads(report.read_text())
    assert value['population_count'] == 3 and value['synthetic'] is True
    assert value['sources']['plantvillage']['validation']['paired']['both_correct'] == 3
    assert value['input_sha256']['manifest'] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    before = report.read_bytes()
    assert module().main(args) == 0 and report.read_bytes() == before


@pytest.mark.parametrize('fault',['real','group_leak','sha_leak','missing_class'])
def test_synthetic_cli_cannot_bypass_source_contract(tmp_path,fault):
    from tests.leaf_reference._support.qwen_train import fixture
    manifest = fixture(tmp_path)
    data = json.loads(manifest.read_text())
    if fault == 'real': data['synthetic'] = False
    if fault == 'group_leak': data['items'][3]['group_id'] = data['items'][0]['group_id']
    if fault == 'sha_leak': data['items'][3]['image_sha256'] = data['items'][0]['image_sha256']
    if fault == 'missing_class': data['items'] = data['items'][1:]
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        module().main(['--manifest',str(manifest),'--predictions',str(tmp_path/'not_read.jsonl'),'--synthetic'])


@pytest.mark.parametrize('field,value', [('snapshot_sha256','f'*64),('parser_version','other'),
    ('labels',['late_blight','early_blight','leaf_mold'])])
def test_paired_retained_snapshot_parser_and_label_binding(tmp_path,monkeypatch,field,value):
    _,paths,output,args = files(tmp_path,monkeypatch)
    binding = json.loads(paths[0][1].read_text()); binding[field] = value
    paths[0][1].write_text(json.dumps(binding))
    with pytest.raises(ValueError): module().main(args)
    assert not output.exists()
