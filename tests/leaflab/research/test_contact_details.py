"""CONTACT's supplemental numbers come from pinned retained reports only."""
import importlib
import importlib.util
import csv
import io
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def api():
    name = 'leaflab.studies.contact_details'
    assert importlib.util.find_spec(name), 'CONTACT pinned-details service is missing'
    return importlib.import_module(name)


def test_retained_details_preserve_class_counts_missing_dino_and_direction():
    value = api().ContactDetailsService(ROOT).handle('GET', '/api/contact-details', {}, None)[1]
    assert value['schema'] == 'leaflab_contact_details_v1' and value['status'] == 'complete'
    assert value['live_inference'] is False and value['pooled_leaderboard'] is False
    assert [(r['id'], r['images'], r['compact_correct'], r['qwen43_correct'])
            for r in value['tomato']['classes']] == [
        ('early_blight', 14, 14, 10), ('late_blight', 101, 99, 94), ('leaf_mold', 23, 20, 17)]
    assert value['tomato']['dino']['available'] == 0
    assert value['tomato']['dino']['correct'] is None
    assert value['tomato']['dino']['accuracy'] is None
    assert value['fixed']['population'] == 'canonical'
    assert value['fixed']['class_direction'][2] == dict(contrast='C-B', improved=41, worsened=28, tied=33)
    assert all(len(s['sha256']) == 64 and s['bytes'] > 0 for s in value['sources'])


@pytest.mark.parametrize('index', [0, 1, 2])
def test_changed_or_missing_details_never_fall_back(tmp_path, index):
    module = api()
    for pin in module.SOURCES:
        target = tmp_path / pin['path']; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / pin['path']).read_bytes())
    target = tmp_path / module.SOURCES[index]['path']
    target.write_bytes(target.read_bytes() + b'changed')
    with pytest.raises(module.ContactDetailsError) as caught:
        module.ContactDetailsService(tmp_path).read()
    assert caught.value.status == 503


@pytest.mark.parametrize('method,path,query,body,status', [
    ('POST', '/api/contact-details', {}, None, 405),
    ('GET', '/api/contact-details/other', {}, None, 404),
    ('GET', '/api/contact-details', {'path': '/private'}, None, 400),
    ('GET', '/api/contact-details', {}, {}, 400),
])
def test_details_closed_read_only_interface(method, path, query, body, status):
    module = api()
    with pytest.raises(module.ContactDetailsError) as caught:
        module.ContactDetailsService(ROOT).handle(method, path, query, body)
    assert caught.value.status == status


def test_tomato_records_recount_exact_pinned_membership_without_pixels():
    value = api().ContactDetailsService(ROOT).read()['tomato']
    audit = value['audit']
    assert audit['schema'] == 'leaflab_tomato_records_v1'
    assert audit['canonical_labels'] == list(api().CLASSES)
    rows = audit['records']
    assert len(rows) == len({r['id'] for r in rows}) == 138
    assert [r['id'] for r in rows] == sorted(r['id'] for r in rows)
    assert [r['alias'] for r in rows] == [f'T{i:03}' for i in range(1, 139)]
    assert Counter(r['reference'] for r in rows) == dict(early_blight=14, late_blight=101, leaf_mold=23)
    assert Counter(r['source'] for r in rows) == dict(PlantVillage=119, PlantSeg=19)
    assert Counter(r['outcome'] for r in rows) == {'both-correct':119,'compact-only':14,'qwen-only':2,'both-wrong':3}
    assert sum(r['shared_error'] for r in rows) == 16
    assert all(type(r['shared_error']) is bool and r['predictions']['dino'] is None for r in rows)
    assert all(not any(r['overlap'].values()) and r['dino_status'] == 'missing_record' for r in rows)
    assert sum(r['predictions']['compact'] == r['reference'] for r in rows) == 133
    assert sum(r['predictions']['qwen43'] == r['reference'] for r in rows) == 121
    assert [(r['id'],r['images'],r['qwen43_correct'],r['compact_correct']) for r in value['sources']] == [
        ('PlantVillage',119,107,118),('PlantSeg',19,14,15)]
    assert [(r['qwen17_correct'],r['qwen29_correct']) for r in value['classes']] == [(9,9),(93,94),(14,13)]
    assert all(len(r['original_sha256']) == len(r['prepared_sha256']) == 64 for r in rows)
    assert all(not any(k in r for k in ('path','url','image_url','filename')) for r in rows)


@pytest.mark.parametrize('change', ['duplicate','label','boolean','sha','missing','source','dino','outcome'])
def test_tomato_csv_semantic_gate_rejects_invalid_saved_rows(change):
    module = api()
    rows = list(csv.DictReader(io.StringIO((ROOT / module.RECORD_SOURCE['path']).read_text())))
    if change == 'duplicate': rows[1]['image_id'] = rows[0]['image_id']
    if change == 'label': rows[0]['qwen43'] = 'healthy'
    if change == 'boolean': rows[0]['shared_error'] = 'false-ish'
    if change == 'sha': rows[0]['original_sha256'] = '/private/photo.jpg'
    if change == 'missing': rows.pop()
    if change == 'source': rows[0]['source'] = 'unknown'
    if change == 'dino': rows[0]['dino_prediction'] = 'early_blight'
    if change == 'outcome': rows[0]['compact_prediction'] = 'leaf_mold'
    stream = io.StringIO(); writer = csv.DictWriter(stream, fieldnames=rows[0].keys()); writer.writeheader(); writer.writerows(rows)
    summary = module.strict_json((ROOT / module.SOURCES[0]['path']).read_bytes())
    with pytest.raises(ValueError): module.tomato_audit(stream.getvalue().encode(), summary)


def test_missing_record_source_disables_only_record_and_source_performance(tmp_path):
    module = api()
    for pin in module.SOURCES:
        target=tmp_path / pin['path']; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / pin['path']).read_bytes())
    tomato = module.ContactDetailsService(tmp_path).read()['tomato']
    assert tomato['audit'] is None and tomato['sources'] == []
    assert tomato['images'] == 138 and len(tomato['classes']) == 3
