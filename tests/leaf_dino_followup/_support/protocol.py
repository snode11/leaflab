import copy
import hashlib
import math

from experiments.leaf_adaptation.protocol import FIELDS, LABELS, RECIPE
from experiments.leaf_refinement.assets import digest, json_bytes


def source_fixture():
    records = []
    for source in ('plantvillage', 'plantseg'):
        for label in LABELS:
            for fold in range(3):
                for group, size in enumerate((1, 3)):
                    for image in range(size):
                        key = f'{source}-{label}-{fold}-{group}-{image}'
                        records.append(dict(image_id=key, dataset_id=source, label_id=label,
                            group_id=f'{source}-{label}-{fold}-{group}', fold=fold,
                            split='train', image_sha256=hashlib.sha256(key.encode()).hexdigest(),
                            image_path=key+'.png', eligibility='leaf'))
    records.sort(key=lambda r: r['image_id'])
    return dict(schema_version=1, synthetic=True, records=records, labels=list(LABELS),
        source_manifest_sha256='a'*64,
        fold_map_sha256=digest({r['image_id']: r['fold'] for r in records}))


def streams_fixture(authority):
    streams = {}
    for arm in ('B', 'R'):
        for seed in (20260926, 20261026, 20261126):
            rows = []
            for record in authority['records']:
                prediction = record['label_id']
                if arm == 'B' and record['group_id'].endswith('-0'):
                    prediction = LABELS[(LABELS.index(prediction)+1) % 3]
                rows.append(dict(record, arm=arm, base_seed=seed, actual_seed=seed+record['fold'],
                    labels=list(LABELS), status='valid', predicted_label=prediction,
                    probabilities=[float(x == prediction) for x in LABELS]))
            streams[f'{arm}-{seed}'] = rows
    return streams


def historical_fixture(authority, streams):
    members = {}
    for fold in range(3):
        for arm in ('B', 'R'):
            prefix = f'jobs/fold-{fold}-{arm}/'
            rows = [{k:v for k,v in r.items() if k not in ('arm','base_seed','actual_seed')}
                for r in streams[f'{arm}-20260926'] if r['fold'] == fold]
            raw = b''.join(json_bytes(r)+b'\n' for r in rows)
            fitting = [r for r in authority['records'] if r['fold'] != fold]
            held = [r for r in authority['records'] if r['fold'] == fold]
            receipt = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm,
                fold=fold, base_seed=20260926, actual_seed=20260926+fold, epochs=50,
                optimizer_steps=50*math.ceil(len(fitting)/12), labels=list(LABELS),
                engineering=True, recipe=copy.deepcopy(RECIPE), complete=True,
                authority_sha256=digest(authority), fit_image_ids=[r['image_id'] for r in fitting],
                held_image_ids=[r['image_id'] for r in held],
                fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fitting]),
                held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]),
                initialization_sha256='b'*64, batch_schedule_sha256='c'*64,
                anchor_sha256='d'*64, frozen_prefix_sha256='e'*64,
                encoder_identity={'fixture':'not-a-model'}, admission_sha256='f'*64,
                preprocess_identity={'fixture':'no-pixels'}, producer_sha256={'fixture.py':'a'*64},
                trainable_encoder_names=['blocks.8.fixture', 'norm.weight'], device='cpu',
                training_losses=[1.0]*50, adapted_bytes=123,
                outputs={'adapted.pt':'9'*64, 'held_predictions.jsonl':hashlib.sha256(raw).hexdigest()})
            members[prefix+'receipt.json'] = json_bytes(receipt)
            members[prefix+'held_predictions.jsonl'] = raw
    return members, {name:hashlib.sha256(raw).hexdigest() for name,raw in members.items()}
