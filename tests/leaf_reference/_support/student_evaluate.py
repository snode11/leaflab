import hashlib
import importlib
import json
import math
from pathlib import Path

LABELS = ['early_blight', 'late_blight', 'leaf_mold']


def module():
    return importlib.import_module('experiments.leaf_reference.student_evaluate')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True) + '\n')


def fixture(tmp_path, *, teacher=(0, 1, 2, 0, 1, 2), baseline=(1, 1, 2, 1, 1, 2)):
    import torch
    from experiments.leaf_reference import blindfold_train as bt
    images = tmp_path / 'images'; images.mkdir()
    items = []
    for split in ('train', 'validation'):
        for i in range(6):
            key = f'{split}-{i}'
            (images / key).write_bytes(b'generated metadata placeholder')
            items.append(dict(image_id=key, dataset_id='plantvillage' if i < 3 else 'plantseg',
                group_id=key, label_id=LABELS[i % 3], split=split, eligibility='leaf',
                image_path=key, image_sha256=hashlib.sha256(key.encode()).hexdigest()))
    source = dict(schema_version=1, synthetic=True, workflow='automatic_leaf_whole_image_v1',
                  input_kind='whole_image', labels=LABELS, image_root=str(images), items=items)
    validation = {**source, 'items': [x for x in items if x['split'] == 'validation']}
    paths = {name: tmp_path / (name + '.json') for name in ('manifest_path', 'prediction_manifest_path')}
    save(paths['manifest_path'], source); save(paths['prediction_manifest_path'], validation)
    for kind, condition, choices in [('teacher', 'blindfold_combined', teacher), ('baseline', 'whole_ce', baseline)]:
        config = dict(condition=condition, epochs=1, batch_size=16, learning_rate=.001,
                      image_size=224, threads=2, seed=20260921, device='cpu', weight_decay=.0001)
        binding = dict(method_id=bt.METHOD_ID, manifest_sha256=sha(paths['manifest_path']),
            code_sha256s=bt.code_hashes(), encoder_sha256=None, config=config,
            transform_config=bt.method_config(), synthetic=True)
        checkpoint = tmp_path / (kind + '.pt')
        torch.save(dict(schema_version=1, method_id=bt.METHOD_ID, condition=condition, labels=LABELS,
            synthetic=True, binding=binding, transform_config=bt.method_config(), selected_epoch=1,
            validation_macro_f1=0., model_state={}), checkpoint)
        rows = []
        for item, label in zip(validation['items'], choices):
            errors = [.3 if c != label else .1 for c in range(3)]
            exponentials = [math.exp(-x/.05) for x in errors]
            scores = [x/sum(exponentials) for x in exponentials]
            row = {k:item[k] for k in ('image_id', 'dataset_id', 'group_id', 'image_sha256', 'split')}
            row.update(schema_version=1, method_id=bt.METHOD_ID, condition=condition, synthetic=True,
                       status='valid', predicted_label=LABELS[label], probabilities=scores)
            row.update({k: (None if kind == 'baseline' else
                [errors[:] for _ in range(16)] if 'tile' in k else errors[:])
                for k in ('class_errors','tile_errors','context_class_errors','context_tile_errors')})
            rows.append(row)
        predictions = tmp_path / (kind + '.jsonl')
        predictions.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        save(Path(str(predictions)+'.binding.json'), dict(schema_version=1, method_id=bt.METHOD_ID,
            condition=condition, synthetic=True, checkpoint_sha256=sha(checkpoint),
            manifest_sha256=sha(paths['prediction_manifest_path']), output_sha256=sha(predictions),
            code_sha256s=bt.code_hashes(), device='cpu'))
        paths[kind+'_checkpoint'] = checkpoint
        paths[kind+'_predictions'] = predictions
    return paths


def build(paths):
    return module().build_student_gate(**paths, synthetic=True)


def student_rows(paths):
    rows=[json.loads(line) for line in paths['teacher_predictions'].read_text().splitlines()]
    for row in rows:
        row.update(method_id='blindfold_student_v1',condition='blindfold_student')
        for k in ('class_errors','tile_errors','context_class_errors','context_tile_errors'): row.pop(k)
    return rows


def receipt_fixture(tmp_path, paths, *, skipped=False):
    import torch
    from experiments.leaf_reference import student_train as st
    from experiments.leaf_reference.train import _json_bytes
    gate=tmp_path/'gate.json'; save(gate,build(paths))
    root=tmp_path/'student'; root.mkdir()
    identity=dict(schema_version=1, method_id=st.METHOD_ID, condition=st.CONDITION, synthetic=True,
        gate_sha256=sha(gate), teacher_sha256=sha(paths['teacher_checkpoint']),
        source_manifest_sha256=sha(paths['manifest_path']), validation_manifest_sha256=sha(paths['prediction_manifest_path']),
        recipe=st.student_recipe(epochs=1,batch_size=2,synthetic=True),code_sha256s=st.code_hashes())
    if not skipped:
        binding=dict(identity,encoder_sha256=None,transform_config=st.method_config())
        train=[r for r in json.loads(paths['manifest_path'].read_text())['items'] if r['split']=='train']
        cache_rows=[dict({k:r[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
            flipped=f,scores=[1/3]*3) for r in train for f in (False,True)]
        save(root/'teacher_scores.json',dict(binding=binding, rows=cache_rows,
            rows_sha256=hashlib.sha256(_json_bytes(cache_rows)).hexdigest()))
        torch.save(dict(binding=dict(binding,cache_sha256=sha(root/'teacher_scores.json')),
            selected_epoch=1,validation_macro_f1=1.,model_state={}),root/'selected.pt')
        save(root/'history.json',dict(method_id=st.METHOD_ID,condition=st.CONDITION,synthetic=True,
            epochs_done=1,best_validation_macro_f1=1.,recipe=identity['recipe'],
            history=[dict(epoch=1,loss=.3,validation_macro_f1=1.)]))
        rows=student_rows(paths); p=root/'predictions.jsonl'
        p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
        pb={k:v for k,v in identity.items() if k!='validation_manifest_sha256'}
        pb.update(manifest_sha256=identity['validation_manifest_sha256'],checkpoint_sha256=sha(root/'selected.pt'),
                  output_sha256=sha(p))
        save(root/'predictions.jsonl.binding.json',pb)
    receipt=root/'receipt.json'
    save(receipt,dict(identity,status='skipped' if skipped else 'complete',
        artifacts={} if skipped else {n:sha(root/n) for n in st.ARTIFACTS}))
    return gate,receipt
