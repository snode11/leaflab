"""Fixed study contracts; metadata only, with no model or image imports."""
import math

from experiments.leaf_refinement.assets import digest
from experiments.leaf_refinement.evaluate import validate_authority as _validate_original

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
SOURCES = ('plantvillage', 'plantseg')
CELLS = tuple((s, label) for s in SOURCES for label in LABELS)
ARMS = ('B', 'R')
BASE_SEED = 20260926
FIELDS = ('image_id', 'dataset_id', 'group_id', 'image_sha256', 'label_id', 'split', 'fold')
SOURCE_SHA256 = '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f'
FOLD_MAP_SHA256 = '2142334115a5849f4ba8a4beeb377141a34e149ba05d77bada3b5bbff9aca0b5'
# Derived once from the authenticated seven retained members, sorted by image ID.
# Includes original image paths/eligibility as well as labels, groups and folds.
RECORDS_SHA256 = '9e7fbc153eb58c95135d43ac495aa7144dff7fdc1ea43aff12a79288e9f7d14a'
RECIPE = dict(schema_version=1, epochs=50, batch_size=12, optimizer='AdamW',
    encoder_learning_rate=0.00001, head_learning_rate=0.001,
    encoder_weight_decay=0.0, head_weight_decay=0.0001,
    anchor_lambda=0.001, anchor_reduction='half-sum-squared-distance',
    anchor_scope='trainable-pretrained-encoder-only', trainable_blocks=[8,9,10,11],
    trainable_final_norm=True, stochastic_encoder_layers=False,
    feature_recipe='normalized-cls-plus-normalized-mean-of-normalized-patches',
    head='linear-768-to-3', image_size=280, dtype='float32', tf32=False,
    terminal=True, scheduler=None, augmentation=None, loss='mean-cross-entropy',
    sampler='uniform-cell-then-group-then-image-v1')


def validate_authority(authority):
    """Validate inherited supports plus exact fold-map and group/content identity."""
    if type(authority) is not dict or type(authority.get('schema_version')) is not int:
        raise ValueError('integer authority schema version required')
    by_id = _validate_original(authority)
    if digest({key: row['fold'] for key, row in by_id.items()}) != authority['fold_map_sha256']:
        raise ValueError('fold-map digest conflicts with authoritative records')
    if not authority['synthetic'] and (authority['source_manifest_sha256'] != SOURCE_SHA256
                                      or authority['fold_map_sha256'] != FOLD_MAP_SHA256):
        raise ValueError('original source and fold-map pins required')
    if not authority['synthetic'] and digest([by_id[key] for key in sorted(by_id)]) != RECORDS_SHA256:
        raise ValueError('original complete source records required')
    groups, contents = {}, {}
    for row in by_id.values():
        signature = (row['dataset_id'], row['label_id'], row['fold'])
        if groups.setdefault(row['group_id'], signature) != signature:
            raise ValueError('group crosses source/class/fold boundary')
        group = (row['dataset_id'], row['group_id'])
        if contents.setdefault(row['image_sha256'], group) != group:
            raise ValueError('image content crosses recorded groups')
    return by_id


def validate_prediction_rows(rows, authority, *, fold=None):
    """Validate complete source OOF rows or one exact held fold.

    Invalid predictions are explicit records, not silently dropped observations.
    Absent rows, wrong authority, malformed scores and mixed folds fail closed.
    """
    by_id = validate_authority(authority)
    if fold is not None:
        if type(fold) is not int or fold not in (0,1,2):
            raise ValueError('exact held fold integer required')
        by_id = {key: row for key,row in by_id.items() if row['fold'] == fold}
    if type(rows) is not list or len(rows) != len(by_id):
        raise ValueError('complete prediction denominator required')
    result = {}
    for row in rows:
        if type(row) is not dict or type(row.get('image_id')) is not str:
            raise ValueError('prediction row required')
        key = row['image_id']
        if key not in by_id or key in result or type(row.get('fold')) is not int:
            raise ValueError('duplicate/unknown/fold-conflicting prediction')
        if any(row.get(field) != by_id[key][field] for field in FIELDS):
            raise ValueError('prediction authority conflict')
        if row.get('labels') != list(LABELS):
            raise ValueError('ordered prediction labels required')
        status = row.get('status')
        if status == 'invalid':
            if ('predicted_label' not in row or 'probabilities' not in row
                    or row['predicted_label'] is not None or row['probabilities'] is not None
                    or type(row.get('invalid_reason')) is not str or not row['invalid_reason'].strip()):
                raise ValueError('explicit invalid reason and null prediction required')
        elif status == 'valid':
            values = row.get('probabilities')
            if (type(values) is not list or len(values) != 3
                    or any(type(x) not in (int,float) or not math.isfinite(x) or not 0 <= x <= 1
                           for x in values) or abs(sum(values)-1) > 1e-6):
                raise ValueError('finite normalized three-class probabilities required')
            if row.get('predicted_label') != LABELS[max(range(3), key=values.__getitem__)]:
                raise ValueError('prediction argmax and ordered label conflict')
            if row.get('invalid_reason') not in (None, ''):
                raise ValueError('valid prediction cannot carry an invalid reason')
        else:
            raise ValueError('explicit valid/invalid prediction status required')
        result[key] = row
    return result
