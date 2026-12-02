"""Generated selected-only archives; no historical archive, weights or photos copied."""
import hashlib
import importlib
import json
from pathlib import Path
import sys
import types

import pytest

from tests.leaf_reference._support.matched_evaluate import CONDITIONS, file_fixture, save, sha


def module():
    return importlib.import_module('experiments.leaf_reference.matched_export')


def kit(tmp_path,monkeypatch):
    m=module(); root=tmp_path/'code'; root.mkdir()
    for name in m.SOURCE_FILES: (root/name).write_text('generated '+name)
    monkeypatch.setattr(m,'__file__',str(root/'matched_export.py'))
    return m,root


def jobs(config):
    root=Path(config['output']); result=[]
    for condition in ('resnet50','efficientnet_b0','handcrafted_svm'):
        prefix=root/'fits'/(condition+'-seed-20260921')
        result.append(dict(id='train-'+condition,argv=[sys.executable,'-m','generated','fit',condition],
            outputs=[str(prefix/'selected.pt'),str(prefix/'history.json'),str(prefix/'fit.json')]))
    for condition in CONDITIONS:
        path=root/'predictions'/(condition+'-seed-20260921.jsonl')
        result.append(dict(id='predict-'+condition,argv=[sys.executable,'-m','generated','predict',condition],
                          outputs=[str(path),str(path)+'.binding.json']))
    result.append(dict(id='evaluate',argv=[sys.executable,'-m','generated','evaluate'],outputs=[str(root/'evaluation/matched.json')]))
    return result


def finished(tmp_path,monkeypatch,*,real_graph=False):
    m,code=kit(tmp_path,monkeypatch)
    if real_graph:
        from experiments.leaf_reference import matched_queue
    else:
        fake=types.ModuleType('experiments.leaf_reference.matched_queue'); fake.jobs=jobs
        monkeypatch.setitem(sys.modules,fake.__name__,fake)
    fixture_root=tmp_path/'authority'; fixture_root.mkdir()
    paths=file_fixture(fixture_root,codes={'evaluate.py':sha(code/'evaluate.py')})
    root=tmp_path/'run'; (root/'producer').mkdir(parents=True); (root/'state').mkdir()
    descriptors=json.loads(paths['streams_path'].read_text())
    for condition,entry in descriptors.items():
        prediction=root/'predictions'/(condition+'-seed-20260921.jsonl'); prediction.parent.mkdir(exist_ok=True)
        Path(entry['predictions']).rename(prediction)
        Path(entry['predictions']+'.binding.json').rename(Path(str(prediction)+'.binding.json'))
        entry['predictions']=str(prediction)
        if condition in ('resnet50','efficientnet_b0','handcrafted_svm'):
            selected=root/'fits'/(condition+'-seed-20260921')/'selected.pt'; selected.parent.mkdir(parents=True)
            Path(entry['checkpoint']).rename(selected); entry['checkpoint']=str(selected)
            save(selected.parent/'history.json',dict(status='complete',selected_sha256=sha(selected)))
            save(selected.parent/'fit.json',dict(status='complete',synthetic=True))
    stream_path=root/'producer/streams.json'; save(stream_path,descriptors)
    from experiments.leaf_reference.matched_evaluate import evaluate_files
    report=evaluate_files(manifest_path=paths['manifest_path'],source_manifest_path=paths['source_manifest_path'],
                          streams_path=stream_path,synthetic=True)
    (root/'evaluation').mkdir(); save(root/'evaluation/matched.json',report)
    source=json.loads(paths['source_manifest_path'].read_text())
    validation=fixture_root/'validation.json'; save(validation,dict(source,items=[r for r in source['items'] if r['split']=='validation']))
    config=dict(method_id='leaf_matched_continuation_v1',seeds=[20260921],output=str(root),
        training_manifest=str(paths['source_manifest_path']),validation_manifest=str(validation),
        prediction_manifest=str(paths['manifest_path']),prior_source_export=m.PRIOR_SOURCE_EXPORT)
    if real_graph:
        config.update(phase='matched_leaf_external',prior_source_output=str(tmp_path/'prior'),
            qwen_snapshot=str(tmp_path/'qwen'),gemma_snapshot=str(tmp_path/'gemma'),
            resnet_weights=str(tmp_path/'resnet.pth'),efficientnet_weights=str(tmp_path/'efficientnet.pth'),
            openclip_checkpoint=str(tmp_path/'openclip.bin'),project_ceiling_usd=300,
            max_hours=2,hourly_usd=1,gpu_allowance_usd=2,remaining_project_usd=10,
            rental_started_at_unix=1790063078.7632382,minimum_free_disk_bytes=1024,
            protocol_approved=True,paid_run_approved=False)
        matched_queue.validate_config(config)
        planned=matched_queue.streams(config)
        for condition,entry in descriptors.items():
            checkpoint=planned[condition]['checkpoint']
            if checkpoint and checkpoint!=entry['checkpoint']:
                Path(checkpoint).parent.mkdir(parents=True,exist_ok=True)
                Path(entry['checkpoint']).rename(checkpoint)
        descriptors=planned
        save(stream_path,descriptors)
        report=evaluate_files(manifest_path=paths['manifest_path'],source_manifest_path=paths['source_manifest_path'],
                              streams_path=stream_path,synthetic=True)
        save(root/'evaluation/matched.json',report)
    tasks=matched_queue.jobs(config) if real_graph else jobs(config)
    producer=dict(method_id=config['method_id'],config=config,jobs=tasks,environment={'python':'synthetic','packages':{}},
        source={name:sha(code/name) for name in m.SOURCE_FILES},prior_source_export=m.PRIOR_SOURCE_EXPORT,
        input_documents={name:json.loads(Path(config[key]).read_text()) for name,key in
                         [('source','training_manifest'),('validation','validation_manifest'),('heldout','prediction_manifest')]},
        streams_document=descriptors,streams_sha256=sha(stream_path))
    save(root/'producer/run-inputs.json',producer); m.package_source(root/'producer/source.tar.gz')
    ids=[j['id'] for j in tasks]
    save(root/'state/queue-state.json',dict(status='complete',jobs=ids,completed=ids,
        identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(),
        output_hashes={j['id']:{p:sha(Path(p)) for p in j['outputs']} for j in tasks}))
    (root/'last.pt').write_text('excluded rolling state'); (root/'model-base.bin').write_text('excluded baseline')
    return m,root,config


def test_source_allowlist_has_new_modules_but_no_weights_or_old_result_archive(tmp_path,monkeypatch):
    m,_=kit(tmp_path,monkeypatch)
    assert {'matched_specialists.py','matched_vlms.py','matched_evaluate.py','matched_export.py','matched_queue.py',
        'matched_launch.py','matched_gpu_config.json','MATCHED_README.md'}.issubset(m.SOURCE_FILES)
    prepared=tmp_path/'prepared'; prepared.mkdir()
    for name in ('source.json','validation.json','heldout.json','receipt.json'): save(prepared/name,{})
    out=tmp_path/'source.tar.gz'; receipt=m.package_source(out,prepared_dir=prepared)
    assert all(not name.endswith(('.pt','.bin','.safetensors')) for name in receipt['members'])
    assert 'prepared/heldout.json' in receipt['members']
    before=out.read_bytes(); assert m.package_source(out,prepared_dir=prepared)==receipt and out.read_bytes()==before


def test_exact_selected_backup_references_prior_without_reading_it(tmp_path,monkeypatch):
    m,root,config=finished(tmp_path,monkeypatch)
    out=tmp_path/'results.tar.gz'; receipt=m.export_results(root,out)
    assert len(receipt['members'])==38
    assert sum(name.endswith('/fit.json') for name in receipt['members'])==3
    assert sum(name.endswith('/selected.pt') for name in receipt['members'])==3
    assert sum(name.endswith('.jsonl') for name in receipt['members'])==12
    assert not any('last.pt' in name or 'base.bin' in name or 'combined_leaf_results' in name for name in receipt['members'])
    assert 'results/producer/streams.json' in receipt['members']
    before=out.read_bytes(); assert m.export_results(root,out)==receipt and out.read_bytes()==before
    assert receipt['bytes']<2_000_000


def test_real_queue_graph_exports_all_declared_evidence_without_execution(tmp_path,monkeypatch):
    from experiments.leaf_reference import matched_queue
    m,root,config=finished(tmp_path,monkeypatch,real_graph=True)
    tasks=matched_queue.jobs(config)
    producer=json.loads((root/'producer/run-inputs.json').read_text())
    assert producer['jobs']==tasks and len(tasks)==16
    assert producer['streams_document']==matched_queue.streams(config)
    receipt=m.export_results(root,tmp_path/'real-graph-results.tar.gz')
    declared={'results/'+Path(p).relative_to(root).as_posix() for j in tasks for p in j['outputs']}
    assert declared.issubset(receipt['members']) and len(receipt['members'])==38
    assert sum(name.endswith('/fit.json') for name in receipt['members'])==3


@pytest.mark.parametrize('fault',['incomplete','missing_job','output','source','prior','streams','extra_output',
    'selected_symlink','new_checkpoint','report','input_document','code_binding','seed'])
def test_export_refuses_unbound_or_unsafe_evidence(tmp_path,monkeypatch,fault):
    m,root,config=finished(tmp_path,monkeypatch)
    pp=root/'producer/run-inputs.json'; p=json.loads(pp.read_text())
    sp=root/'state/queue-state.json'; s=json.loads(sp.read_text())
    if fault=='incomplete': s['status']='running'
    if fault=='seed': p['config']['seeds']=[20260922]
    if fault=='missing_job': p['jobs'].pop(); s['jobs'].pop(); s['completed'].pop()
    if fault=='output': (root/'predictions/resnet50-seed-20260921.jsonl').write_text('{}\n')
    if fault=='source': p['source']['matched_vlms.py']='0'*64
    if fault=='prior': p['prior_source_export']={**p['prior_source_export'],'sha256':'0'*64}
    if fault=='streams': p['streams_document'].pop('gemma4b')
    if fault=='extra_output': p['jobs'][0]['outputs'].append(str(root/'last.pt'))
    if fault=='selected_symlink':
        path=root/'fits/resnet50-seed-20260921/selected.pt'; path.rename(root/'saved'); path.symlink_to(root/'saved')
    if fault=='new_checkpoint':
        path=root/'fits/resnet50-seed-20260921/selected.pt'; path.write_bytes(b'different selected')
        s['output_hashes']['train-resnet50'][str(path)]=sha(path)
    if fault=='report':
        path=root/'evaluation/matched.json'; d=json.loads(path.read_text()); d['input_sha256']['source_manifest']='0'*64
        save(path,d); s['output_hashes']['evaluate'][str(path)]=sha(path)
    if fault=='input_document': p['input_documents']['heldout']['items'].pop()
    if fault=='code_binding':
        path=root/'evaluation/matched.json'; d=json.loads(path.read_text())
        d['prediction_bindings']['resnet50']['code_sha256s']={'evaluate.py':'0'*64}; save(path,d)
        s['output_hashes']['evaluate'][str(path)]=sha(path)
    save(pp,p); s['identity']=hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest(); save(sp,s)
    out=tmp_path/'results.tar.gz'
    with pytest.raises(ValueError): m.export_results(root,out)
    assert not out.exists()
