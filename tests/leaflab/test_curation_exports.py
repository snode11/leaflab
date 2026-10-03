"""Portable collection exports use snapshots, never images/models by default."""
import copy
import json
from unittest.mock import patch

import pytest

from leaflab.storage import StorageError
from test_curation_records import env, completed


@pytest.mark.parametrize('format', ['html', 'csv', 'json'])
def test_exports_escape_and_strip_private_data(env, format):
    from leaflab.curation.exports import export_collection
    _, _, records = env
    job, _, _ = completed(env)
    saved = records.save('save', job, title='=SUM(1,2) <script> /Users/private/key sk-abcdefghijk')
    with patch('socket.socket', side_effect=AssertionError('Network forbidden')):
        raw = export_collection(saved, format=format)
    assert b'/Users/private' not in raw and b'sk-abcdefghijk' not in raw
    if format == 'html': assert b'<script>' not in raw
    if format == 'csv': assert b"'=SUM" in raw
    if format == 'json':
        doc = json.loads(raw)
        assert 'features' not in doc['saved']['result']
        assert doc['saved']['result']['selection']['selected_ids'] == saved['result']['selection']['selected_ids']


def test_no_vectors_originals_or_arbitrary_fields_in_scientific_export(env):
    from leaflab.curation.exports import export_collection
    _, _, records = env
    job, _, _ = completed(env, 'C5')
    saved = records.save('save', job)
    saved['untrusted'] = {'password': 'do-not-export'}
    raw = export_collection(saved, format='json')
    assert b'original"' not in raw and b'reflected"' not in raw and b'do-not-export' not in raw
    assert b'checkpoint_sha256' in raw


def test_bad_preview_identity_and_bounds_refuse_before_decode(env):
    from leaflab.curation.exports import export_collection
    _, _, records = env
    job, _, _ = completed(env)
    saved = records.save('save', job)
    with pytest.raises(StorageError): export_collection(saved, thumbnails={'unknown': b'bad'})
    with pytest.raises(StorageError): export_collection(saved, thumbnails={saved['result']['items'][0]['item_id']: b'x' * (8*1024**2+1)})
    with pytest.raises(StorageError): export_collection(saved, format='exe')


def test_generated_preview_is_sanitized_and_selected_only(env):
    from leaflab.curation.exports import export_collection
    from test_app_storage import image_bytes
    _, _, records = env
    job, _, _ = completed(env)
    saved = records.save('save', job)
    raw = export_collection(saved, thumbnails={saved['result']['items'][0]['item_id']: image_bytes()})
    assert b'data:image/jpeg;base64,' in raw
    assert b'private original annotation' not in raw


def test_export_item_count_and_total_thumbnail_budget(env):
    from leaflab.curation.exports import export_collection
    _, _, records = env
    job, _, _ = completed(env)
    saved = records.save('save', job)
    forged = copy.deepcopy(saved)
    forged['result']['items'] = forged['result']['items'] * 17
    forged['result']['selection']['selected_ids'] = [r['item_id'] for r in forged['result']['items']]
    with pytest.raises(StorageError): export_collection(forged)
    keys = saved['result']['selection']['selected_ids'][:2]
    with patch('leaflab.curation.exports.inspect_image', side_effect=AssertionError('Over-budget decode')):
        with pytest.raises(StorageError):
            export_collection(saved, thumbnails={x: b'x'*(5*1024**2) for x in keys})
