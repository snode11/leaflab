"""Generated metadata/checkpoints only; the gate never runs a disease model."""
import copy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from tests.leaf_reference._support.student_evaluate import (
    LABELS,
    build,
    fixture,
    module,
    receipt_fixture,
    save,
    sha,
    student_rows,
)


@pytest.mark.parametrize('teacher,baseline,eligible', [
    ((0,1,2,0,1,2), (1,1,2,1,1,2), True),
    ((0,1,2,0,1,2), (0,1,2,0,1,2), False),
    ((1,1,2,1,1,2), (0,1,2,0,1,2), False)])
def test_gate_strict_pooled_macro_f1(tmp_path, teacher, baseline, eligible):
    paths = fixture(tmp_path, teacher=teacher, baseline=baseline)
    result = build(paths)
    assert result['eligible'] is eligible
    assert result['population_count'] == 6
    assert result['pooled']['teacher']['n_images'] == 6
    assert result['per_source']['plantvillage']['teacher']['n_images'] == 3
    assert result['input_hashes']['source_manifest'] == sha(paths['manifest_path'])
    assert result['input_hashes']['teacher_checkpoint'] == sha(paths['teacher_checkpoint'])


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'error', 'identity', 'errors',
    'checkpoint', 'checkpoint_source', 'validation_only', 'validation_labels', 'synthetic', 'binding'])
def test_gate_bad_evidence_is_failure_not_skip(tmp_path, fault):
    paths = fixture(tmp_path)
    if fault in ('missing','duplicate','error','identity','errors'):
        p = paths['teacher_predictions']; rows = [json.loads(x) for x in p.read_text().splitlines()]
        if fault == 'missing': rows.pop()
        if fault == 'duplicate': rows.append(copy.deepcopy(rows[0]))
        if fault == 'error':
            rows[0].update(status='error', reason='invalid_model_output', predicted_label=None,
                          probabilities=None, class_errors=None, tile_errors=None,
                          context_class_errors=None, context_tile_errors=None)
        if fault == 'identity': rows[0]['group_id'] = 'changed'
        if fault == 'errors': rows[0]['tile_errors'][0][0] = .9
        p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
        side = Path(str(p)+'.binding.json'); value = json.loads(side.read_text())
        value['output_sha256'] = sha(p); save(side,value)
    if fault == 'checkpoint': paths['teacher_checkpoint'] = paths['baseline_checkpoint']
    if fault == 'checkpoint_source':
        import torch
        p = paths['teacher_checkpoint']; saved = torch.load(p,weights_only=True)
        saved['binding']['manifest_sha256'] = 'f'*64; torch.save(saved,p)
        side = Path(str(paths['teacher_predictions'])+'.binding.json'); value=json.loads(side.read_text())
        value['checkpoint_sha256']=sha(p); save(side,value)
    if fault == 'validation_only': paths['manifest_path'] = paths['prediction_manifest_path']
    if fault in ('validation_labels','synthetic'):
        p=paths['prediction_manifest_path']; value=json.loads(p.read_text())
        if fault == 'validation_labels': value['items'][0]['label_id'] = LABELS[1]
        else: value['synthetic'] = False
        save(p,value)
    if fault == 'binding':
        side=Path(str(paths['teacher_predictions'])+'.binding.json'); value=json.loads(side.read_text())
        value['code_sha256s']={}; save(side,value)
    with pytest.raises(ValueError): build(paths)


@pytest.mark.parametrize('fault', [None,'eligible','metric','reference','checkpoint','predictions'])
def test_gate_loader_reauthenticates_and_refuses_edited_decision(tmp_path, fault):
    paths=fixture(tmp_path); gate=tmp_path/'gate.json'; value=build(paths); save(gate,value)
    if fault == 'eligible': value['eligible']=False
    if fault == 'metric': value['pooled']['teacher']['macro_f1']=.123
    if fault == 'reference': value['references']['source_manifest']=str(paths['prediction_manifest_path'])
    if fault in ('eligible','metric','reference'): save(gate,value)
    if fault == 'checkpoint': paths['teacher_checkpoint'].write_bytes(b'changed')
    if fault == 'predictions': paths['teacher_predictions'].write_text('{}\n')
    kwargs={k:paths[k] for k in ('manifest_path','prediction_manifest_path','teacher_checkpoint')}
    if fault:
        with pytest.raises(ValueError): module().load_student_gate(gate,**kwargs,synthetic=True)
    else:
        assert module().load_student_gate(gate,**kwargs,synthetic=True)==value


def test_gate_cli_is_immutable_and_explicit_synthetic(tmp_path):
    paths=fixture(tmp_path); output=tmp_path/'gate.json'
    flags={'manifest_path':'manifest','prediction_manifest_path':'prediction-manifest'}
    args=['gate','--synthetic','--output',str(output)]
    for key,path in paths.items(): args += ['--'+flags.get(key,key.replace('_','-')),str(path)]
    assert module().main(args)==0
    raw=output.read_bytes(); assert module().main(args)==0 and output.read_bytes()==raw
    with pytest.raises(ValueError): module().main([a for a in args if a!='--synthetic'])
    assert output.read_bytes()==raw


def test_student_full_denominator_and_accuracy_criterion_only(tmp_path):
    paths=fixture(tmp_path)
    items=json.loads(paths['prediction_manifest_path'].read_text())['items']
    teacher=[json.loads(x) for x in paths['teacher_predictions'].read_text().splitlines()]
    baseline=[json.loads(x) for x in paths['baseline_predictions'].read_text().splitlines()]
    rows=student_rows(paths); rows.pop()
    rows[0].update(status='error',reason='invalid_model_output',predicted_label=None,probabilities=None)
    report=module().evaluate_student(items,rows,teacher_predictions=teacher,baseline_predictions=baseline,synthetic=True)
    assert report['pooled']['student']['accuracy']==pytest.approx(4/6)
    assert report['pooled']['student']['status_counts']=={'valid':4,'error':1,'missing':1}
    assert report['performance_criterion_met'] is False
    assert report['deployment_qualification']=='pending_matched_cpu_measurement'
    assert report['cpu_latency'] is None
    assert report['paired']['teacher']['harmed']==2
    assert report['paired']['baseline']['n_images']==6
    complete=module().evaluate_student(items,student_rows(paths),teacher_predictions=teacher,
                                      baseline_predictions=baseline,synthetic=True)
    assert complete['performance_criterion_met'] is True
    assert complete['pooled']['student']['macro_f1']==1


@pytest.mark.parametrize('fault',['synthetic','truth','probabilities','duplicate','unknown','method'])
def test_student_rows_fail_closed(tmp_path,fault):
    paths=fixture(tmp_path); rows=student_rows(paths)
    items=json.loads(paths['prediction_manifest_path'].read_text())['items']
    if fault=='synthetic': rows[0]['synthetic']=False
    if fault=='truth': rows[0]['label_id']=LABELS[0]
    if fault=='probabilities': rows[0]['probabilities']=[.5,.5,.5]
    if fault=='duplicate': rows.append(copy.deepcopy(rows[0]))
    if fault=='unknown': rows[0]['image_id']='unknown'
    if fault=='method': rows[0]['method_id']='blindfold_leaf_v1'
    with pytest.raises(ValueError):
        module().evaluate_student(items,rows,
            teacher_predictions=[json.loads(x) for x in paths['teacher_predictions'].read_text().splitlines()],
            baseline_predictions=[json.loads(x) for x in paths['baseline_predictions'].read_text().splitlines()],synthetic=True)


@pytest.mark.parametrize('skipped',[False,True])
def test_evaluation_cli_receipt_and_immutable_report(tmp_path,skipped):
    paths=fixture(tmp_path,baseline=(0,1,2,0,1,2) if skipped else (1,1,2,1,1,2))
    gate,receipt=receipt_fixture(tmp_path,paths,skipped=skipped); out=tmp_path/'report.json'
    args=['evaluate','--manifest',str(paths['manifest_path']),'--prediction-manifest',str(paths['prediction_manifest_path']),
          '--gate',str(gate),'--receipt',str(receipt),'--output',str(out),'--synthetic']
    assert module().main(args)==0
    original=out.read_bytes(); result=json.loads(original)
    assert result['status']==('skipped' if skipped else 'complete')
    assert result['performance_criterion_met'] is (None if skipped else True)
    assert result['cpu_latency'] is None
    assert module().main(args)==0 and out.read_bytes()==original


@pytest.mark.parametrize('fault',['artifact','traversal','symlink','receipt_hash','recipe','prediction_binding',
                                 'selected_binding','cache_validation','synthetic','wrong_skip'])
def test_receipt_refuses_tamper_before_report(tmp_path,fault):
    paths=fixture(tmp_path); gate,receipt=receipt_fixture(tmp_path,paths); r=json.loads(receipt.read_text())
    root=receipt.parent
    if fault=='artifact': (root/'predictions.jsonl').write_text('{}\n')
    if fault=='traversal': r['artifacts']['../leak']='0'*64
    if fault=='symlink':
        path=root/'history.json'; path.rename(root/'saved-history'); path.symlink_to(root/'saved-history')
    if fault=='receipt_hash': r['source_manifest_sha256']='0'*64
    if fault=='recipe': r['recipe']['temperature']=1.
    if fault=='synthetic': r['synthetic']=False
    if fault=='wrong_skip': r.update(status='skipped',artifacts={})
    if fault=='prediction_binding':
        p=root/'predictions.jsonl.binding.json'; d=json.loads(p.read_text()); d['gate_sha256']='0'*64; save(p,d)
        r['artifacts'][p.name]=sha(p)
    if fault=='selected_binding':
        import torch
        p=root/'selected.pt'; d=torch.load(p,weights_only=True); d['binding']['source_manifest_sha256']='0'*64
        torch.save(d,p); r['artifacts'][p.name]=sha(p)
    if fault=='cache_validation':
        p=root/'teacher_scores.json'; d=json.loads(p.read_text()); d['rows'][0]['split']='validation'; save(p,d)
        r['artifacts'][p.name]=sha(p)
    save(receipt,r)
    with pytest.raises(ValueError):
        module().evaluate_student_receipt(manifest_path=paths['manifest_path'],
            prediction_manifest_path=paths['prediction_manifest_path'],receipt_path=receipt,gate_path=gate,synthetic=True)


def test_retained_performance_uses_macro_f1_not_accuracy(tmp_path):
    paths=fixture(tmp_path,teacher=(0,1,2,1,0,1),baseline=(0,0,0,0,0,0))
    rows=student_rows(paths)
    for row,choice in zip(rows,(0,0,0,0,1,0)):
        row['probabilities']=[1. if i==choice else 0. for i in range(3)]
        row['predicted_label']=LABELS[choice]
    report=module().evaluate_student(json.loads(paths['prediction_manifest_path'].read_text())['items'],rows,
        teacher_predictions=[json.loads(x) for x in paths['teacher_predictions'].read_text().splitlines()],
        baseline_predictions=[json.loads(x) for x in paths['baseline_predictions'].read_text().splitlines()],synthetic=True)
    assert report['pooled']['student']['accuracy']==report['pooled']['teacher']['accuracy']==.5
    assert report['performance_criterion_met'] is False
    assert report['criterion_metric']=='pooled_source_validation_macro_f1'


def test_actual_generated_producer_to_evaluation_without_model_or_image_reads(tmp_path,monkeypatch):
    from tests.leaf_reference._support.student_train import authenticated_inputs
    from experiments.leaf_reference import student_train as st
    from PIL import Image
    args=authenticated_inputs(tmp_path,monkeypatch)
    st.run_student(**args,epochs=1,batch_size=2)
    monkeypatch.setattr(st,'build_blindfold_model',lambda *a,**kw:pytest.fail('evaluation loaded model'))
    monkeypatch.setattr(Image,'open',lambda *a,**kw:pytest.fail('evaluation decoded photo'))
    report=module().evaluate_student_receipt(manifest_path=args['manifest'],
        prediction_manifest_path=args['prediction_manifest'],receipt_path=args['output']/'receipt.json',
        gate_path=args['gate'],synthetic=True)
    assert report['status']=='complete' and report['population_count']==3
    assert report['student_artifacts']['selected.pt']==sha(args['output']/'selected.pt')
    assert report['cpu_latency'] is None


def test_evaluation_and_export_imports_are_no_runtime_no_network():
    script='''
import builtins, socket
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in {'torch','torchvision','transformers','peft','openai','anthropic'}:
        raise AssertionError('eager runtime: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
socket.socket = lambda *a, **k: (_ for _ in ()).throw(AssertionError('network'))
import experiments.leaf_reference.student_evaluate
import experiments.leaf_reference.combined_export
'''
    result=subprocess.run([sys.executable,'-B','-c',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
