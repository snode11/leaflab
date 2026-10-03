"""Actual compact networks, generated pixels: no disease-performance evidence."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tarfile

import numpy as np
from PIL import Image


def test_five_arm_actual_network_pipeline(tmp_path):
    assert importlib.util.find_spec('experiments.leaf_reference.blindfold_train'), 'blindfold runtime missing'
    from experiments.leaf_reference import blindfold_train as train
    from experiments.leaf_reference.blindfold_evaluate import evaluate_blindfold
    from experiments.leaf_reference.blindfold_export import SOURCE_FILES, package_source, export_results
    from experiments.leaf_reference.queue import _output_hashes
    import torch
    prior_threads = torch.get_num_threads()
    torch.set_num_threads(1)
    items = []
    for split in ('train', 'validation'):
        for label_index, label in enumerate(('early_blight', 'late_blight', 'leaf_mold')):
            name = f'{split}-{label}.png'
            values = np.random.default_rng(label_index + (split == 'validation')*10).integers(
                0, 256, (48, 40, 3), dtype=np.uint8)
            path = tmp_path/name
            Image.fromarray(values).save(path)
            items.append(dict(image_id=name, dataset_id='plantvillage', group_id=name,
                image_path=name, image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                label_id=label, split=split, eligibility='leaf'))
    base = dict(schema_version=1, synthetic=True, workflow='automatic_leaf_whole_image_v1',
                input_kind='whole_image', image_root=str(tmp_path))
    source = tmp_path/'source.json'
    source.write_text(json.dumps(dict(base, items=items)))
    validation = tmp_path/'validation.json'
    validation_items = [r for r in items if r['split'] == 'validation']
    validation.write_text(json.dumps(dict(base, items=validation_items)))
    streams = {}
    root = tmp_path/'run'
    conditions = ('whole_ce', 'tile_ce', 'blindfold_reconstruction',
                  'blindfold_discriminative', 'blindfold_combined')
    tasks = []
    try:
        for condition in conditions:
            name = condition+'-seed-20260921'
            destination = root/'fits'/name
            summary = train.fit_blindfold(source, destination, condition=condition,
                encoder_weights=None, epochs=1, batch_size=3, threads=1, synthetic=True)
            assert summary['epochs_done'] == 1
            output = root/'predictions'/f'{name}.jsonl'
            train.predict_blindfold(destination/'selected.pt', validation, output, synthetic=True)
            streams[condition] = [json.loads(line) for line in output.read_text().splitlines()]
            assert len(streams[condition]) == 3
            assert all(r['status'] == 'valid' and r['synthetic'] is True for r in streams[condition])
        (root/'evaluation').mkdir()
        for condition, rows in streams.items():
            result = evaluate_blindfold(validation_items, rows, baseline_predictions=streams['tile_ce'])
            assert result['population_count'] == 3
            assert result['condition'] == condition
            assert set(result['sources']) == {'plantvillage'}
            assert set(result['sources']['plantvillage']) == {'validation'}
            name = condition+'-seed-20260921'
            (root/'evaluation'/f'{name}.json').write_text(json.dumps(result))
        for kind in ('train', 'predict', 'evaluate'):
            for condition in conditions:
                name = condition+'-seed-20260921'
                if kind == 'train':
                    paths = [root/'fits'/name/'selected.pt', root/'fits'/name/'history.json']
                elif kind == 'predict':
                    paths = [root/'predictions'/f'{name}.jsonl', root/'predictions'/f'{name}.jsonl.binding.json']
                else:
                    paths = [root/'evaluation'/f'{name}.json']
                tasks.append(dict(id=kind+'-'+name, outputs=[str(p) for p in paths]))
        producer = dict(method_id='blindfold_leaf_v1', synthetic=True,
            config=dict(epochs=1, batch_size=3, device='cpu', seed=20260921), jobs=tasks,
            source={name:hashlib.sha256((Path(train.__file__).parent/name).read_bytes()).hexdigest()
                    for name in SOURCE_FILES})
        (root/'producer').mkdir()
        (root/'state').mkdir()
        (root/'producer'/'run-inputs.json').write_text(json.dumps(producer))
        package_source(root/'producer'/'source.tar.gz')
        (root/'state'/'queue-state.json').write_text(json.dumps(dict(status='complete',
            identity=hashlib.sha256(json.dumps(producer, sort_keys=True).encode()).hexdigest(),
            jobs=[j['id'] for j in tasks], completed=[j['id'] for j in tasks],
            output_hashes={j['id']:_output_hashes(j) for j in tasks})))
        receipt = export_results(root, tmp_path/'smoke-results.tar.gz')
        assert receipt['bytes'] > 0
        with tarfile.open(tmp_path/'smoke-results.tar.gz') as archive:
            names = archive.getnames()
            assert sum(n.endswith('selected.pt') for n in names) == 5
            assert sum('/evaluation/' in n for n in names) == 5
            assert not any(n.endswith('last.pt') or '.log' in n for n in names)
    finally:
        torch.set_num_threads(prior_threads)
