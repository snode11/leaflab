"""Generated upload/record contracts; no native inference."""
import copy
import io
import pytest
from leaflab.storage import Store, StorageError
from leaflab.descriptions.records import DescriptionRecords
from leaflab.descriptions.contracts import current_profile
from test_app_storage import image_bytes


def setup_records(tmp_path):
    records = DescriptionRecords(Store(tmp_path/'workspace', min_free_bytes=0))
    image = records.admit_upload('upload', image_bytes())['image']
    job = records.create('describe', image['image_id'], profile=current_profile())
    return records, image, job


def fake_result(snapshot):
    profile = snapshot['profile']
    keys = ('model_id', 'model_revision', 'device', 'precision', 'attention',
            'max_pixels', 'max_input_tokens', 'max_new_tokens', 'do_sample',
            'num_beams', 'prompt_sha256', 'weights_sha256')
    identity = {key: profile[key] for key in keys}
    identity.update(torch_version='0.0.0+test', transformers_version='0.0.0+test',
                    input_tokens=12, output_tokens=2)
    return dict(schema_version=1, kind='describe',
        input_sha256=snapshot['image']['input_sha256'], text=' A cup.\n',
        identity=identity, completion_reason='eos', elapsed_seconds=0.01,
        limitations=['Generated visible content is unverified, not a diagnosis or treatment recommendation.'])


def test_import_storage_only_idempotent_deduplicated(tmp_path):
    records = DescriptionRecords(Store(tmp_path/'w', min_free_bytes=0))
    first = records.admit_upload('u1', image_bytes())
    assert records.admit_upload('u1', image_bytes()) == first
    assert records.get_import_by_command('u1') == first
    other = records.admit_upload('u2', image_bytes())
    assert first['image']['image_id'] != other['image']['image_id']
    assert len(list((records.store.root/'blobs').iterdir())) == 1
    assert records.read_original(first['image']['image_id']) == image_bytes()
    assert records.list_jobs()['total'] == 0
    assert records.store.health()['reserved_bytes'] == 0
    with records.store.connect() as db:
        assert db.execute('SELECT count(*) FROM observations').fetchone()[0] == 0
    with pytest.raises(StorageError, match='conflict'):
        records.admit_upload('u1', image_bytes('red'))
    from PIL import Image
    with Image.open(io.BytesIO(records.read_preview(first['image']['image_id']))) as preview:
        assert not preview.getexif()


@pytest.mark.parametrize('data', [b'', b'not image', b'x'*(8*1024**2+1)])
def test_bad_image_leaves_no_import(tmp_path, data):
    records = DescriptionRecords(Store(tmp_path/'w', min_free_bytes=0))
    with pytest.raises(StorageError):
        records.admit_upload('bad', data)
    assert records.get_import_by_command('bad') is None


def test_candidate_waits_for_parent_and_keeps_exact_text(tmp_path):
    records, image, job = setup_records(tmp_path)
    token = records.claim(job['id'])
    result = fake_result(records.snapshot(job['id']))
    records.stage_result(job['id'], token, result)
    assert records.get(job['id'])['result'] is None
    assert records.store.health()['reserved_bytes'] == 1024**2
    done = records.finish_after_reap(job['id'], 'completed')
    assert done['result'] == result and done['error'] is None
    assert records.store.health()['reserved_bytes'] == 0
    assert records.create('describe', image['image_id'], profile=None) == done
    assert records.list_jobs()['jobs'] == [done]
    assert set(done) == {'id','command_id','kind','status','phase','cancel_requested',
        'request','request_sha256','image','profile','created_at','started_at',
        'finished_at','result','error'}


@pytest.mark.parametrize('field', ['input','model','bool_tokens','nan','text','extra'])
def test_invalid_candidate_refuses(tmp_path, field):
    records, _, job = setup_records(tmp_path)
    token = records.claim(job['id'])
    result = copy.deepcopy(fake_result(records.snapshot(job['id'])))
    if field == 'input': result['input_sha256'] = '0'*64
    if field == 'model': result['identity']['model_revision'] = '0'*40
    if field == 'bool_tokens': result['identity']['input_tokens'] = True
    if field == 'nan': result['elapsed_seconds'] = float('nan')
    if field == 'text': result['text'] = ' '*3
    if field == 'extra': result['private_path'] = '/secret'
    with pytest.raises(StorageError):
        records.stage_result(job['id'], token, result)
    assert records.get(job['id'])['result'] is None


def test_cancel_fences_late_write_and_retains_reservation(tmp_path):
    records, _, job = setup_records(tmp_path)
    token = records.claim(job['id'])
    result = fake_result(records.snapshot(job['id']))
    records.request_stop(job['id'], 'cancelled')
    with pytest.raises(StorageError):
        records.stage_result(job['id'], token, result)
    with pytest.raises(StorageError): records.claim(job['id'])
    assert records.store.health()['reserved_bytes'] == 1024**2
    done = records.finish_after_reap(job['id'], 'cancelled', 'cancelled')
    assert done['result'] is None and done['cancel_requested']


def test_identity_tamper_conflict_and_active_case_guard(tmp_path):
    records, image, job = setup_records(tmp_path)
    other = records.admit_upload('other', image_bytes('red'))['image']
    with pytest.raises(StorageError):
        records.create('describe', other['image_id'], profile=current_profile())
    with records.store.connect() as db:
        case = db.execute('SELECT case_id FROM description_images WHERE image_id=?',
                          (image['image_id'],)).fetchone()[0]
    with pytest.raises(StorageError): records.store.trash_case(case)
    token = records.claim(job['id'])
    path = records.store.root/'blobs'/(image['input_sha256']+'.bin')
    path.write_bytes(b'changed')
    with pytest.raises(StorageError):
        records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))


def test_quota_and_partial_schema_refuse(tmp_path):
    records = DescriptionRecords(Store(tmp_path/'w', min_free_bytes=0))
    image = records.admit_upload('u', image_bytes())['image']
    records.store.quota_bytes = records.store.health()['used_bytes'] + 1024
    with pytest.raises(StorageError):
        records.create('j', image['image_id'], profile=current_profile())
    assert records.get_by_command('j') is None
    with records.store._mutation(None) as db: db.execute('DROP TABLE description_imports')
    with pytest.raises(StorageError): DescriptionRecords(records.store)


def test_single_frame_and_pixel_limit(tmp_path):
    from PIL import Image
    records = DescriptionRecords(Store(tmp_path/'w', min_free_bytes=0))
    stream = io.BytesIO()
    Image.new('RGB', (12,12), 'red').save(stream, format='PNG', save_all=True,
        append_images=[Image.new('RGB',(12,12),'blue')])
    with pytest.raises(StorageError): records.admit_upload('frames', stream.getvalue())
    stream = io.BytesIO()
    Image.new('1',(5000,4001)).save(stream, format='PNG')
    with pytest.raises(StorageError): records.admit_upload('pixels', stream.getvalue())


def test_history_ignores_current_producer_and_input_unavailability(tmp_path, monkeypatch):
    records, image, job = setup_records(tmp_path)
    token = records.claim(job['id'])
    records.stage_result(job['id'], token, fake_result(records.snapshot(job['id'])))
    done = records.finish_after_reap(job['id'], 'completed')
    monkeypatch.setattr('leaflab.descriptions.records.current_profile', lambda: pytest.fail('new profile'))
    monkeypatch.setattr('leaflab.descriptions.records.read_bytes', lambda *a: pytest.fail('input read'))
    assert records.get(job['id']) == done
    assert records.create('describe', image['image_id'], profile=None) == done
