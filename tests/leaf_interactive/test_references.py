import copy
import hashlib
import json

import pytest

from experiments.leaf_interactive.references import ReferenceBank


def fixtures():
    rows = []
    for label in ('early_blight', 'late_blight', 'leaf_mold'):
        for index in range(4):
            rows.append(dict(image_id=f'{label}-{index}', group_id=f'{label}-{index}',
                             label=label, source='plantvillage', split='train',
                             content_sha256=f'{len(rows):064x}'))
    vectors = {row['image_id']: [1.0] + [0.0] * 767 for row in rows}
    return rows, vectors


def test_rank_by_class_group_and_image_id_not_input_order():
    rows, vectors = fixtures()
    bank = ReferenceBank(rows[::-1], vectors, identity={'recipe': 'fixed', 'encoder': 'sha'})
    cards = bank.query([1.0] + [0.0] * 767, 'early_blight',
                      query_group='early_blight-0', query_sha256=rows[1]['content_sha256'])
    assert [x['image_id'] for x in cards] == ['early_blight-2', 'early_blight-3', 'late_blight-0', 'leaf_mold-0']
    assert all(x['split'] == 'train' for x in cards)
    assert not any('embedding' in x or 'path' in x for x in cards)


def test_one_per_group_and_bank_owns_input_copy():
    rows, vectors = fixtures()
    rows[1]['group_id'] = rows[0]['group_id']
    bank = ReferenceBank(rows, vectors, identity={'recipe': 'fixed'})
    rows[0]['split'] = 'test'
    cards = bank.query(vectors[rows[0]['image_id']], 'early_blight')
    assert [c['image_id'] for c in cards[:2]] == ['early_blight-0', 'early_blight-2']


def test_exact_known_upload_excludes_its_entire_group():
    rows, vectors = fixtures()
    rows[1]['group_id'] = rows[0]['group_id']
    bank = ReferenceBank(rows, vectors, identity={'recipe': 'fixed'})
    cards = bank.query(vectors[rows[0]['image_id']], 'early_blight', query_sha256=rows[0]['content_sha256'])
    assert [c['image_id'] for c in cards[:2]] == ['early_blight-2', 'early_blight-3']


@pytest.mark.parametrize('corruption', ['split', 'duplicate', 'missing', 'nan', 'zero', 'dimension'])
def test_bad_bank_refused(corruption):
    rows, vectors = fixtures()
    if corruption == 'split':
        rows[0]['split'] = 'validation'
    elif corruption == 'duplicate':
        rows.append(copy.deepcopy(rows[0]))
    elif corruption == 'missing':
        vectors.pop(rows[0]['image_id'])
    else:
        vectors[rows[0]['image_id']] = {'nan': [float('nan')] * 768, 'zero': [0.] * 768,
                                        'dimension': [1.]}[corruption]
    with pytest.raises(ValueError):
        ReferenceBank(rows, vectors, identity={'recipe': 'fixed'})


def test_production_bank_joins_digest_bound_training_authority(tmp_path):
    from experiments.leaf_interactive.references import load_reference_bank
    rows = [dict(image_id=f'id-{i}', group_id=f'group-{i}',
                 label_id=('early_blight', 'late_blight', 'leaf_mold')[i % 3],
                 dataset_id='plantvillage', split='train', image_sha256=f'{i:064x}', eligibility='leaf')
            for i in range(580)]
    manifest = tmp_path / 'source.json'
    manifest.write_text(json.dumps({'schema_version': 1, 'synthetic': False,
        'labels': ['early_blight', 'late_blight', 'leaf_mold'], 'items': rows}))
    source_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    index = tmp_path / 'references.json'
    data = dict(schema_version=1, source_manifest_sha256=source_sha, encoder_identity={'sha': 'a'},
                preprocess_identity={'recipe': 'fixed'}, embedding_recipe='normalized-cls-and-mean-patch-v1',
                embeddings={r['image_id']: [1.] + [0.] * 767 for r in rows})
    index.write_text(json.dumps(data))
    index_sha = hashlib.sha256(index.read_bytes()).hexdigest()
    bank = load_reference_bank(manifest, index, source_sha256=source_sha, index_sha256=index_sha,
        encoder_identity={'sha': 'a'}, preprocess_identity={'recipe': 'fixed'})
    assert len(bank.query([1.] + [0.] * 767, 'early_blight')) == 4
    # Index author cannot replace training membership with arbitrary self-labelled rows.
    data['embeddings']['unknown-test-image'] = data['embeddings'].pop('id-0')
    index.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_reference_bank(manifest, index, source_sha256=source_sha,
            index_sha256=hashlib.sha256(index.read_bytes()).hexdigest(),
            encoder_identity={'sha': 'a'}, preprocess_identity={'recipe': 'fixed'})
    with pytest.raises(ValueError):
        load_reference_bank(manifest, index, source_sha256='f'*64, index_sha256=index_sha,
            encoder_identity={'sha': 'a'}, preprocess_identity={'recipe': 'fixed'})
