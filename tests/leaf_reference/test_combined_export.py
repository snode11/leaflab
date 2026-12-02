"""Exact combined archives, using generated metadata and no training/network."""
import hashlib
import importlib
import json
from pathlib import Path
import tarfile

import pytest

from tests.leaf_reference._support.student_evaluate import fixture, receipt_fixture, save, sha


def module():
    return importlib.import_module('experiments.leaf_reference.combined_export')


def kit(tmp_path,monkeypatch):
    m=module(); code=tmp_path/'code'; code.mkdir()
    for name in m.SOURCE_FILES: (code/name).write_text('generated source '+name)
    monkeypatch.setattr(m,'__file__',str(code/'combined_export.py'))
    return m,code


def finished(tmp_path,monkeypatch,*,skipped=False):
    from experiments.leaf_reference.combined_queue import jobs
    m,code=kit(tmp_path,monkeypatch)
    from experiments.leaf_reference import student_train as st
    actual=Path(st.__file__).parent
    # Receipt code identities must describe the bytes in the producer archive.
    for name in st.code_hashes(): (code/name).write_bytes((actual/name).read_bytes())
    authority=tmp_path/'authority'; authority.mkdir()
    paths=fixture(authority,baseline=(0,1,2,0,1,2) if skipped else (1,1,2,1,1,2))
    root=tmp_path/'run'; root.mkdir()
    config=dict(method_id='combined_leaf_source_v1',phase='source_screen',conditional_student=True,
        conditions=['whole_ce','tile_ce','blindfold_reconstruction','blindfold_discriminative','blindfold_combined'],
        output=str(root),seeds=[20260921],epochs=10,batch_size=16,image_size=224,learning_rate=.001,threads=2,
        qwen_epochs=3,training_manifest=str(paths['manifest_path']),prediction_manifest=str(paths['prediction_manifest_path']),
        encoder_weights='/not-read/generated.pth',qwen_snapshot='/not-read/generated-snapshot')
    tasks=jobs(config)
    for kind,condition in [('teacher','blindfold_combined'),('baseline','whole_ce')]:
        selected=root/'fits'/f'{condition}-seed-20260921'/'selected.pt'; selected.parent.mkdir(parents=True)
        paths[kind+'_checkpoint'].rename(selected); paths[kind+'_checkpoint']=selected
        prediction=root/'predictions'/f'{condition}-seed-20260921.jsonl'; prediction.parent.mkdir(exist_ok=True)
        old=paths[kind+'_predictions']; old.rename(prediction)
        Path(str(old)+'.binding.json').rename(Path(str(prediction)+'.binding.json'))
        paths[kind+'_predictions']=prediction
    gate,receipt=receipt_fixture(root,paths,skipped=skipped)
    # The receipt must bind the canonical gate path, not an alias created later.
    expected_gate=root/'student_gate.json'; gate.rename(expected_gate)
    for task in tasks:
        for filename in task['outputs']:
            path=Path(filename); path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists(): path.write_text('generated '+path.name)
    (root/'producer').mkdir(); (root/'state').mkdir()
    producer=dict(method_id=config['method_id'],config=config,jobs=tasks,
        input_documents={name:json.loads(Path(config[name]).read_text()) for name in ('training_manifest','prediction_manifest')},
        source={name:sha(code/name) for name in m.SOURCE_FILES},
        **{name:sha(Path(config[name])) for name in ('training_manifest','prediction_manifest')})
    save(root/'producer/run-inputs.json',producer)
    m.package_source(root/'producer/source.tar.gz')
    ids=[task['id'] for task in tasks]
    state=dict(identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(),
        status='complete',jobs=ids,completed=ids,
        output_hashes={t['id']:{name:sha(Path(name)) for name in t['outputs']} for t in tasks})
    save(root/'state/queue-state.json',state)
    (root/'student/last.pt').write_text('rolling state never exported')
    (root/'logs').mkdir(); (root/'logs/worker.log').write_text('no export')
    return m,root


def test_source_exact_union_and_three_prepared_documents(tmp_path,monkeypatch):
    m,code=kit(tmp_path,monkeypatch)
    from experiments.leaf_reference.blindfold_export import SOURCE_FILES as old
    assert set(old).issubset(m.SOURCE_FILES) and len(m.SOURCE_FILES)==len(set(m.SOURCE_FILES))
    assert {'qwen_runtime.py','qwen_train.py','qwen_evaluate.py','student_train.py','student_evaluate.py',
        'combined_export.py','combined_queue.py','combined_launch.py','combined_gpu_config.json',
        'combined_requirements.txt','COMBINED_README.md'}.issubset(m.SOURCE_FILES)
    prepared=tmp_path/'prepared'; prepared.mkdir()
    for name in ('source.json','validation.json','receipt.json','heldout.json'): save(prepared/name,{})
    out=tmp_path/'source.tar.gz'; result=m.package_source(out,prepared_dir=prepared)
    assert set(result['members'])=={'experiments/leaf_reference/'+name for name in m.SOURCE_FILES}|{
        'prepared/source.json','prepared/validation.json','prepared/receipt.json'}
    original=out.read_bytes(); assert m.package_source(out,prepared_dir=prepared)==result
    assert out.read_bytes()==original
    (code/'student_evaluate.py').write_text('changed')
    with pytest.raises(ValueError): m.package_source(out,prepared_dir=prepared)
    assert out.read_bytes()==original


@pytest.mark.parametrize('skipped',[False,True])
def test_complete_23_jobs_and_exact_conditional_student_artifacts(tmp_path,monkeypatch,skipped):
    m,root=finished(tmp_path,monkeypatch,skipped=skipped)
    out=tmp_path/'results.tar.gz'; result=m.export_results(root,out)
    assert 'results/student/receipt.json' in result['members']
    assert ('results/student/selected.pt' in result['members']) is not skipped
    assert ('results/student/teacher_scores.json' in result['members']) is not skipped
    assert 'results/fits/qwen_lora-seed-20260921/selected.pt' in result['members']
    assert not any('last.pt' in n or '/logs/' in n or 'snapshot' in n or '/images/' in n for n in result['members'])
    assert len(result['members'])==len(set(result['members']))
    before=out.read_bytes(); assert m.export_results(root,out)==result and out.read_bytes()==before


@pytest.mark.parametrize('fault',['missing_job','rolling','wrong_method','source_tamper','output_tamper',
    'input_document','student_tamper','receipt_traversal','student_symlink','gate_eligibility','wrong_seed'])
def test_combined_forgery_refuses_without_archive(tmp_path,monkeypatch,fault):
    m,root=finished(tmp_path,monkeypatch)
    pp=root/'producer/run-inputs.json'; producer=json.loads(pp.read_text())
    sp=root/'state/queue-state.json'; state=json.loads(sp.read_text())
    if fault=='missing_job': producer['jobs'].pop(); state['jobs'].pop(); state['completed'].pop()
    if fault=='rolling': producer['jobs'][0]['outputs'][0]=str(root/'student/last.pt')
    if fault=='wrong_method': producer['method_id']='blindfold_leaf_v1'
    if fault=='source_tamper': producer['source']['qwen_train.py']='0'*64
    if fault=='output_tamper': (root/'evaluation/student.json').write_text('changed')
    if fault=='input_document': producer['input_documents']['training_manifest']['items'].pop()
    if fault=='student_tamper': (root/'student/teacher_scores.json').write_text('{}')
    if fault=='receipt_traversal':
        p=root/'student/receipt.json'; d=json.loads(p.read_text()); d['artifacts']['../last.pt']='0'*64; save(p,d)
        state['output_hashes']['student-run'][str(p)]=sha(p)
    if fault=='student_symlink':
        p=root/'student/selected.pt'; p.rename(root/'student/saved'); p.symlink_to(root/'student/saved')
    if fault=='gate_eligibility':
        p=root/'student_gate.json'; d=json.loads(p.read_text()); d['eligible']=False; save(p,d)
        state['output_hashes']['teacher-gate'][str(p)]=sha(p)
    if fault=='wrong_seed': producer['config']['seeds']=[3]
    save(pp,producer); state['identity']=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(); save(sp,state)
    out=tmp_path/'results.tar.gz'
    with pytest.raises(ValueError): m.export_results(root,out)
    assert not out.exists()


def test_source_duplicate_tar_member_refused(tmp_path,monkeypatch):
    m,code=kit(tmp_path,monkeypatch); path=tmp_path/'duplicate.tar.gz'
    with tarfile.open(path,'w:gz') as archive:
        for name in m.SOURCE_FILES: archive.add(code/name,arcname='experiments/leaf_reference/'+name)
        archive.add(code/m.SOURCE_FILES[0],arcname='experiments/leaf_reference/'+m.SOURCE_FILES[0])
    with pytest.raises(ValueError): m.validate_source_archive(path,{name:sha(code/name) for name in m.SOURCE_FILES})


def test_producer_archive_must_contain_the_receipt_bound_code(tmp_path,monkeypatch):
    m,root=finished(tmp_path,monkeypatch)
    pp=root/'producer/run-inputs.json'; producer=json.loads(pp.read_text())
    code=Path(m.__file__).parent; (code/'student_train.py').write_text('different producer code')
    producer['source']['student_train.py']=sha(code/'student_train.py'); save(pp,producer)
    archive=root/'producer/source.tar.gz'
    archive.unlink(); Path(str(archive)+'.json').unlink()
    m.package_source(archive)
    sp=root/'state/queue-state.json'; state=json.loads(sp.read_text())
    state['identity']=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(); save(sp,state)
    with pytest.raises(ValueError,match='source|code'): m.export_results(root,tmp_path/'result.tar.gz')
