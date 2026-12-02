import hashlib

from experiments.leaf_adaptation.protocol import BASE_SEED, FIELDS, LABELS, RECIPE
from experiments.leaf_refinement.assets import digest, json_bytes


def population():
    records = []
    for fold in range(3):
        for source in ('plantvillage', 'plantseg'):
            for label in ('early_blight', 'late_blight', 'leaf_mold'):
                key = f'{fold}-{source}-{label}'
                records.append(dict(image_id=key, dataset_id=source, label_id=label,
                    group_id=key, image_sha256=hashlib.sha256(key.encode()).hexdigest(),
                    split='train', fold=fold))
    from experiments.leaf_refinement.assets import digest
    return dict(schema_version=1, synthetic=True,
        labels=['early_blight','late_blight','leaf_mold'],
        source_manifest_sha256='f'*64,
        fold_map_sha256=digest({r['image_id']:r['fold'] for r in records}), records=records)


def predictions(authority):
    return [dict(r, labels=authority['labels'], status='valid',
        predicted_label=r['label_id'],
        probabilities=[float(label == r['label_id']) for label in authority['labels']])
        for r in authority['records']]


def stub(job, directory, context):
    directory.mkdir()
    a = context['authority']; fold, arm = job
    fit = sorted((r for r in a['records'] if r['fold'] != fold), key=lambda r:r['image_id'])
    held = sorted((r for r in a['records'] if r['fold'] == fold), key=lambda r:r['image_id'])
    raw = b''.join(json_bytes(r)+b'\n' for r in predictions(dict(a, records=held)))
    (directory/'adapted.pt').write_bytes(b'generated-state-not-a-model')
    (directory/'held_predictions.jsonl').write_bytes(raw)
    r = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm, fold=fold,
        base_seed=BASE_SEED, actual_seed=BASE_SEED+fold, epochs=50, optimizer_steps=50,
        labels=list(LABELS), engineering=True, recipe=RECIPE, authority_sha256=digest(a),
        fit_image_ids=[r['image_id'] for r in fit], held_image_ids=[r['image_id'] for r in held],
        fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fit]),
        held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]),
        trainable_encoder_names=['norm.weight'], initialization_sha256=digest(fold),
        batch_schedule_sha256=digest(fold), anchor_sha256='a'*64, frozen_prefix_sha256='b'*64,
        encoder_identity=context['encoder_identity'], admission_sha256=context['config']['admission_sha256'],
        preprocess_identity=context['preprocess_identity'], producer_sha256=context['trainer_hashes'],
        device='cpu', training_losses=[1.]*50, outputs={name:hashlib.sha256((directory/name).read_bytes()).hexdigest()
            for name in ('adapted.pt','held_predictions.jsonl')}, adapted_bytes=27, complete=True)
    r['adapted_bytes'] = (directory/'adapted.pt').stat().st_size
    (directory/'receipt.json').write_bytes(json_bytes(r))


def config(tmp_path):
    return dict(schema_version=1, execution_authorized=False,
        prepared_root=str(tmp_path/'prepared'), inventory_sha256='a'*64,
        admission_path=str(tmp_path/'admission.json'), admission_sha256='b'*64,
        image_root=str(tmp_path/'images'), output_root=str(tmp_path/'run'),
        device='cpu', producer_sha256='c'*64,
        resource=dict(started_at=1000, deadline=2000, max_campaign_seconds=1000,
            fit_seconds=100, evaluation_seconds=100, preservation_seconds=100,
            cumulative_ceiling='300', observed_spend='20', outstanding='0',
            reserve='120', hourly_rate='1', storage_transfer='1'))
