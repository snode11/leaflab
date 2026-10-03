"""Metadata-only admission; generated populations never constitute disease results."""
import copy
import hashlib
import importlib
import json
from pathlib import Path

import pytest


def api():
    return importlib.import_module('experiments.leaf_adaptation.protocol')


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


def test_fold_digest_bound_to_records_and_canonical_membership():
    a = population()
    assert len(api().validate_authority(a)) == 18
    a['fold_map_sha256'] = 'e'*64
    with pytest.raises(ValueError, match='fold'):
        api().validate_authority(a)


@pytest.mark.parametrize('bad', ['split', 'bool_fold', 'cross_group', 'cross_content', 'duplicate'])
def test_authority_conflicts_refuse(bad):
    a = population()
    if bad == 'split': a['records'][0]['split'] = 'test'
    if bad == 'bool_fold': a['records'][0]['fold'] = False
    if bad == 'cross_group': a['records'][0]['group_id'] = a['records'][-1]['group_id']
    if bad == 'cross_content': a['records'][0]['image_sha256'] = a['records'][-1]['image_sha256']
    if bad == 'duplicate': a['records'].append(copy.deepcopy(a['records'][0]))
    with pytest.raises(ValueError): api().validate_authority(a)


def test_valid_invalid_and_fold_predictions_keep_exact_denominator():
    a = population(); rows = predictions(a)
    rows[0].update(status='invalid', predicted_label=None, probabilities=None,
                   invalid_reason='nonfinite model output')
    out = api().validate_prediction_rows(rows, a)
    assert len(out) == 18 and out[rows[0]['image_id']]['status'] == 'invalid'
    fold_rows = [r for r in rows if r['fold'] == 0]
    assert len(api().validate_prediction_rows(fold_rows, a, fold=0)) == 6
    with pytest.raises(ValueError): api().validate_prediction_rows(rows[:-1], a)
    with pytest.raises(ValueError): api().validate_prediction_rows(rows, a, fold=False)


@pytest.mark.parametrize('bad', ['argmax','missing_status','missing','duplicate','bool_fold',
    'nan','negative','labels','truth','invalid_value','invalid_reason','partial_invalid','bool_probability'])
def test_prediction_conflicts_refuse(bad):
    a = population(); rows = predictions(a); row = rows[0]
    if bad == 'argmax': row['predicted_label'] = 'late_blight'
    if bad == 'missing_status': row.pop('status')
    if bad == 'missing': rows.pop()
    if bad == 'duplicate': rows.append(copy.deepcopy(row))
    if bad == 'bool_fold': row['fold'] = False
    if bad == 'nan': row['probabilities'][0] = float('nan')
    if bad == 'negative': row['probabilities'] = [-1.,1.,1.]
    if bad == 'labels': row['labels'] = list(reversed(row['labels']))
    if bad == 'truth': row['label_id'] = 'late_blight'
    if bad == 'invalid_value': row['status'] = 'invalid'; row['invalid_reason'] = 'failure'
    if bad == 'invalid_reason': row.update(status='invalid', predicted_label=None, probabilities=None)
    if bad == 'partial_invalid':
        row.update(status='invalid', invalid_reason='failed')
        row.pop('predicted_label'); row.pop('probabilities')
    if bad == 'bool_probability': row['probabilities'] = [True, False, False]
    with pytest.raises(ValueError): api().validate_prediction_rows(rows, a)


def test_retained_real_seven_members_admit_without_model_import():
    module = importlib.import_module('experiments.leaf_adaptation.admission')
    root = Path(__file__).resolve().parents[2]/'outputs/leaf_refinement/prepared_20260924'
    if not root.is_dir(): pytest.skip('local retained seven-member metadata absent')
    prepared = module.load_prepared(root, '7e88f9fd057855a1405ac606546f3e220e60cb5fdd84f32cd0d00fa6bb2813fa')
    a = prepared['authority']
    assert len(a['records']) == 580
    assert len({r['group_id'] for r in a['records']}) == 452
    assert [sum(r['fold']==f for r in a['records']) for f in range(3)] == [197,193,190]
    assert a['synthetic'] is False
    assert set(prepared) == {'authority','incumbent','incumbent_identity'}
    modified = copy.deepcopy(a)
    modified['records'][0]['image_path'] = 'images/different.jpg'
    with pytest.raises(ValueError): api().validate_authority(modified)
    with pytest.raises(ValueError): module.load_prepared(root, '0'*64)


def test_bool_schema_is_not_an_integer_version():
    a = population(); a['schema_version'] = True
    with pytest.raises(ValueError): api().validate_authority(a)


def test_bad_inventory_and_symlink_refuse_before_member_reads(tmp_path):
    module = importlib.import_module('experiments.leaf_adaptation.admission')
    raw = json.dumps({'../outside': '0'*64}).encode()
    (tmp_path/'incumbent_inventory.json').write_bytes(raw)
    with pytest.raises(ValueError): module.load_prepared(tmp_path, hashlib.sha256(raw).hexdigest())
    alias = tmp_path/'alias'; alias.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError): module.load_prepared(alias, '0'*64)
