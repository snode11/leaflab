"""Generated pixels only: the three-arm train/predict/report/export contract."""
import hashlib
import json
import tarfile

from PIL import Image


def test_three_arm_headless_chain(tmp_path,monkeypatch):
    import torch
    from experiments.leaf_reference import automatic_train as train
    from experiments.leaf_reference.automatic_evaluate import evaluate_automatic
    from experiments.leaf_reference.automatic_export import export_results, package_source, SOURCE_FILES
    from pathlib import Path
    from experiments.leaf_reference.queue import _output_hashes
    labels=['early_blight','late_blight','leaf_mold']
    items=[]
    for split in ('train','validation'):
        for index,label in enumerate(labels):
            name=f'{split}-{index}.png'; image=tmp_path/name
            Image.new('RGB',(40,48),(30+40*index,90,80 if split=='train' else 82)).save(image)
            items.append(dict(image_id=name,dataset_id='plantvillage',group_id=name,
                image_path=name,image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                label_id=label,split=split,eligibility='leaf'))
    manifest=tmp_path/'synthetic.json'
    manifest.write_text(json.dumps(dict(schema_version=1,synthetic=True,
        workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',image_root=str(tmp_path),items=items)))
    def small(mode):
        return torch.nn.Sequential(torch.nn.AdaptiveAvgPool2d(1),torch.nn.Flatten(),torch.nn.Linear(3,3))
    monkeypatch.setattr(train,'build_model',small)
    root=tmp_path/'run'; streams={}; tasks=[]
    for condition in ('whole_ce','two_view_ce','two_view_js'):
        fit=root/'fits'/condition; output=root/'predictions'/f'{condition}.jsonl'
        train.fit_automatic(manifest,fit,condition=condition,encoder_weights=None,
                            epochs=1,batch_size=3,image_size=32,synthetic=True)
        streams[condition]=train.predict_automatic(fit/'selected.pt',manifest,output,synthetic=True)
        tasks.append(dict(id='train-'+condition,outputs=[str(fit/'selected.pt'),str(fit/'history.json')]))
        tasks.append(dict(id='predict-'+condition,outputs=[str(output),str(output)+'.binding.json']))
    (root/'evaluation').mkdir()
    for condition,rows in streams.items():
        result=evaluate_automatic(items,rows,baseline_predictions=streams['two_view_ce'])
        assert result['population_count']==6
        assert set(result['sources']['plantvillage'])=={'train','validation'}
        path=root/'evaluation'/f'{condition}.json'; path.write_text(json.dumps(result))
        tasks.append(dict(id='evaluate-'+condition,outputs=[str(path)]))
    (root/'producer').mkdir(); (root/'state').mkdir()
    producer=dict(method_id=train.METHOD_ID,jobs=tasks,
        source={name:hashlib.sha256((Path(train.__file__).parent/name).read_bytes()).hexdigest() for name in SOURCE_FILES})
    (root/'producer/run-inputs.json').write_text(json.dumps(producer))
    package_source(root/'producer/source.tar.gz')
    (root/'state/queue-state.json').write_text(json.dumps(dict(status='complete',
        identity=hashlib.sha256(json.dumps(producer,sort_keys=True).encode()).hexdigest(),
        jobs=[j['id'] for j in tasks],completed=[j['id'] for j in tasks],
        output_hashes={j['id']:_output_hashes(j) for j in tasks})))
    destination=tmp_path/'results.tar.gz'
    export_results(root,destination)
    with tarfile.open(destination) as archive:
        assert sum(name.endswith('selected.pt') for name in archive.getnames())==3
        assert sum('/evaluation/' in name for name in archive.getnames())==3
        assert not any(name.endswith('last.pt') for name in archive.getnames())
