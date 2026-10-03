import hashlib
import importlib.util
import json
from pathlib import Path
import tarfile

import pytest


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.automatic_export'), 'automatic export missing'
    from experiments.leaf_reference import automatic_export
    return automatic_export


def finished(tmp_path, root=None):
    root=root or tmp_path/'run'
    (root/'state').mkdir(parents=True)
    (root/'producer').mkdir()
    selected=root/'selected.pt'; selected.write_bytes(b'selected fixture')
    from experiments.leaf_reference.evaluate import write_report
    metric=root/'metrics.json'; write_report(metric,{})
    files=[str(selected),str(metric)]
    jobs=[dict(id='train-fixture',outputs=files)]
    m=module(); code=Path(m.__file__).parent
    producer=dict(method_id='automatic_leaf_consistency_v1',jobs=jobs,
        source={name:hashlib.sha256((code/name).read_bytes()).hexdigest() for name in m.SOURCE_FILES})
    (root/'producer/run-inputs.json').write_text(json.dumps(producer))
    m.package_source(root/'producer/source.tar.gz')
    state=dict(status='complete',jobs=['train-fixture'],completed=['train-fixture'],
               identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(),
               output_hashes={'train-fixture':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files}})
    (root/'state/queue-state.json').write_text(json.dumps(state))
    return root


def test_shipped_layout_can_write_reports_and_export(tmp_path):
    from experiments.leaf_reference.automatic_queue import load_config
    folder=tmp_path/'experiments/leaf_reference'; folder.mkdir(parents=True)
    config_path=folder/'automatic_gpu_config.json'
    config_path.write_text(json.dumps({'output':'../../results/automatic_leaf_source_screen'}))
    root=finished(tmp_path,Path(load_config(config_path)['output']))
    module().export_results(root,tmp_path/'results.tar.gz')


def test_source_member_content_must_match_recorded_source(tmp_path):
    m=module(); root=finished(tmp_path)
    path=root/'producer/run-inputs.json'; producer=json.loads(path.read_text())
    producer['source']['automatic.py']='0'*64
    path.write_text(json.dumps(producer))
    statepath=root/'state/queue-state.json'; state=json.loads(statepath.read_text())
    state['identity']=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    statepath.write_text(json.dumps(state))
    with pytest.raises(ValueError,match='source'):
        m.export_results(root,tmp_path/'results.tar.gz')


@pytest.mark.parametrize('defect',['missing','duplicate','link','unexpected'])
def test_source_members_must_be_exact_regular_files(tmp_path,defect):
    m=module(); root=finished(tmp_path); source=root/'producer/source.tar.gz'
    code=Path(m.__file__).parent
    with tarfile.open(source,'w:gz') as archive:
        for index,name in enumerate(m.SOURCE_FILES):
            member='experiments/leaf_reference/'+name
            if index==0 and defect=='missing':
                continue
            if index==0 and defect=='link':
                info=tarfile.TarInfo(member); info.type=tarfile.SYMTYPE; info.linkname='somewhere'
                archive.addfile(info)
                continue
            archive.add(code/name,arcname=member,recursive=False)
            if index==0 and defect=='duplicate':
                archive.add(code/name,arcname=member,recursive=False)
        if defect=='unexpected':
            archive.add(code/'automatic.py',arcname='unexpected.py',recursive=False)
    with pytest.raises(ValueError,match='source'):
        m.export_results(root,tmp_path/'results.tar.gz')


def test_changed_producer_is_refused_even_after_export(tmp_path):
    m=module(); root=finished(tmp_path); target=tmp_path/'results.tar.gz'
    m.export_results(root,target)
    path=root/'producer/run-inputs.json'; producer=json.loads(path.read_text())
    producer['environment']={'changed':True}; path.write_text(json.dumps(producer))
    with pytest.raises(ValueError,match='producer'):
        m.export_results(root,target)


def test_non_archive_producer_source_is_refused(tmp_path):
    m=module(); root=finished(tmp_path)
    (root/'producer/source.tar.gz').write_bytes(b'not source')
    with pytest.raises(ValueError,match='source'):
        m.export_results(root,tmp_path/'results.tar.gz')


def test_existing_archive_must_match_current_member_contents(tmp_path):
    m=module(); root=finished(tmp_path); target=tmp_path/'results.tar.gz'
    m.export_results(root,target)
    # A self-consistent replacement state/producer still cannot reuse a different backup.
    path=root/'producer/run-inputs.json'; producer=json.loads(path.read_text())
    producer['environment']={'changed':True}; path.write_text(json.dumps(producer))
    statepath=root/'state/queue-state.json'; state=json.loads(statepath.read_text())
    state['identity']=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest()
    statepath.write_text(json.dumps(state))
    with pytest.raises(ValueError,match='archive'):
        m.export_results(root,target)


def test_export_requires_unchanged_completed_outputs(tmp_path):
    m=module(); root=finished(tmp_path)
    (root/'metrics.json').unlink()
    with pytest.raises((ValueError,OSError)):
        m.export_results(root,tmp_path/'results.tar.gz')
    assert not (tmp_path/'results.tar.gz').exists()


def test_small_export_excludes_rolling_and_base_and_resumes_identically(tmp_path):
    m=module(); root=finished(tmp_path)
    (root/'last.pt').write_bytes(b'excluded optimizer')
    (root/'base.pth').write_bytes(b'excluded base')
    target=tmp_path/'results.tar.gz'
    first=m.export_results(root,target)
    assert m.export_results(root,target)==first
    with tarfile.open(target) as archive:
        names=archive.getnames()
        assert 'results/selected.pt' in names and 'results/metrics.json' in names
        assert not any(x.endswith(('last.pt','base.pth')) for x in names)


def test_changed_archive_is_not_accepted_as_backup(tmp_path):
    m=module(); root=finished(tmp_path); target=tmp_path/'results.tar.gz'
    m.export_results(root,target); target.write_bytes(b'changed')
    with pytest.raises(ValueError,match='archive'):
        m.export_results(root,target)


def test_source_allowlist_is_automatic_not_ui_or_annotations():
    m=module()
    assert 'automatic_train.py' in m.SOURCE_FILES
    assert 'automatic_gpu_config.json' in m.SOURCE_FILES
    assert 'AUTOMATIC_README.md' in m.SOURCE_FILES
    assert 'app.py' not in m.SOURCE_FILES
    assert 'ANNOTATION_INSTRUCTIONS.md' not in m.SOURCE_FILES


def test_transfer_kit_includes_only_declared_small_prepared_files(tmp_path):
    m=module(); prepared=tmp_path/'prepared'; prepared.mkdir()
    for name in ('source.json','validation.json','heldout.json','receipt.json'):
        (prepared/name).write_text('{}')
    (prepared/'unrelated.pth').write_bytes(b'excluded')
    target=tmp_path/'kit.tar.gz'
    result=m.package_source(target,prepared_dir=prepared)
    assert 'prepared/source.json' in result['members']
    assert len(result['members'])==len(m.SOURCE_FILES)+4
    assert not any(name.endswith('.pth') for name in result['members'])
