"""Generated originals and real SQLite; no models or private workspace."""
import hashlib
import copy

import pytest

from leaflab.storage import Store, StorageError
from test_app_storage import image_bytes


@pytest.fixture
def records(tmp_path):
    from leaflab.testbench.records import TestBenchRecords
    return TestBenchRecords(Store(tmp_path/'bench', min_free_bytes=0))


def test_upload_replay_is_exact_and_does_not_duplicate_original(records):
    data = image_bytes()
    admitted = records.admit_upload('upload-one', 'batch', data, 'private.jpg')
    image = admitted['image']
    assert records.admit_upload('upload-one', 'batch', data, 'private.jpg') == admitted
    assert image['origin'] == 'user_upload' and image['source_item_id'] is None
    assert image['original_sha256'] == hashlib.sha256(data).hexdigest()
    assert records.get_image(image['image_id']) == image
    assert records.store.get_case(admitted['case_id'])['title'].startswith('private.jpg · ')
    assert len(list((records.store.root/'blobs').iterdir())) == 1
    with pytest.raises(StorageError):
        records.admit_upload('upload-one', 'batch', data, 'renamed.jpg')


def test_sample_provenance_is_distinct_with_shared_original(records):
    data = image_bytes()
    upload = records.admit_upload('u', 'batch', data, 'photo.jpg')['image']
    samples = [dict(source_item_id='source-item', data=data, source_sha256=hashlib.sha256(data).hexdigest())]
    sample = records.admit_samples('s', 'batch', samples)['images'][0]
    assert sample['origin'] == 'source_sample' and sample['source_item_id'] == 'source-item'
    assert upload['image_id'] != sample['image_id']
    assert upload['original_sha256'] == sample['original_sha256']
    assert len(list((records.store.root/'blobs').iterdir())) == 1
    with pytest.raises(StorageError):
        records.admit_samples('bad-source', 'batch', [dict(samples[0], source_sha256='0'*64)])


def test_admitted_original_survives_legacy_case_purge(records):
    data = image_bytes()
    image = records.admit_upload('retain', 'batch', data, 'secret.jpg')['image']
    case = records.store.list_cases()[0]
    records.store.trash_case(case['id'])
    records.store.purge_case(case['id'], 'DELETE')
    assert records.get_image(image['image_id']) == image
    assert (records.store.root/'blobs'/(image['original_sha256']+'.bin')).read_bytes() == data


def test_replay_reads_work_when_new_capacity_is_unavailable(records):
    data = image_bytes()
    image = records.admit_upload('repeat', 'batch', data, 'photo.jpg')
    records.store.quota_bytes = 1
    assert records.admit_upload('repeat', 'batch', data, 'photo.jpg') == image
    with pytest.raises(StorageError):
        records.admit_upload('new', 'batch', data, 'photo.jpg')


def test_batch_has_eight_admission_limit_and_one_case(records):
    data = image_bytes()
    images = [records.admit_upload('u'+str(i), 'batch', data, str(i)+'.jpg') for i in range(8)]
    assert len({i['case_id'] for i in images}) == 1
    with pytest.raises(StorageError):
        records.admit_upload('ninth', 'batch', data, 'nine.jpg')
    assert records.admit_upload('u0', 'batch', data, '0.jpg') == images[0]


def request(records, models=('compact',)):
    admitted = records.admit_upload('input', 'batch', image_bytes(), 'private.jpg')
    return dict(schema_version=1, suite_id='leaf_upload_checks_v1', kind='specialist',
                parent_run_id=None, title='Test', case_id=admitted['case_id'],
                image_ids=[admitted['image']['image_id']], models=[dict(model_id=m,
                identity=dict(model=m, checkpoint_sha256='a'*64, profile='generated')) for m in models])


def test_create_exact_replay_selection_and_shared_reservation(records):
    payload = request(records, ('compact','dino'))
    run = records.create('run', payload)
    assert records.create('run', payload) == run
    assert records.get_by_command('run') == run
    assert run['status'] == 'queued' and run['counts']['requested'] == 10
    assert records.store.health()['reserved_bytes'] == 8*1024**2
    changed = copy.deepcopy(payload); changed['models'].pop()
    with pytest.raises(StorageError): records.create('run', changed)
    assert records.list_runs()['total'] == 1
    payload['models'].clear()
    assert len(records.get(run['id'])['models']) == 2


def test_cancel_preserves_reservation_until_reaping_and_refuses_stale_token(records):
    run = records.create('run', request(records))
    token = records.claim(run['id'])
    key = (run['images'][0]['image_id'], 'compact', 'original')
    records.begin_step(run['id'], token, key)
    records.request_cancel(run['id'])
    assert records.is_cancel_requested(run['id'], token)
    assert records.store.health()['reserved_bytes'] == 8*1024**2
    with pytest.raises(StorageError): records.begin_step(run['id'], token, key)
    finished = records.finish_after_reap(run['id'], 'cancelled')
    assert finished['counts'] == dict(requested=5,attempted=1,valid=0,failed=0,cancelled=1,unattempted=4)
    assert records.store.health()['reserved_bytes'] == 0
    with pytest.raises(StorageError): records.set_phase(run['id'], token, 'predicting')


def test_startup_interrupts_once_without_resume(records):
    run = records.create('run', request(records))
    token = records.claim(run['id'])
    records.interrupt_on_startup()
    interrupted = records.get(run['id'])
    assert interrupted['status'] == 'interrupted'
    assert interrupted['counts']['unattempted'] == 5
    assert records.store.health()['reserved_bytes'] == 0
    records.interrupt_on_startup()
    assert records.get(run['id']) == interrupted
    with pytest.raises(StorageError): records.claim(run['id'])
    with pytest.raises(StorageError): records.set_phase(run['id'], token, 'loading')


def test_changed_original_refuses_create_without_reservation(records):
    payload = request(records)
    image = records.get_image(payload['image_ids'][0])
    path = records.store.root/'blobs'/(image['original_sha256']+'.bin')
    path.write_bytes(b'changed')
    with pytest.raises(StorageError): records.create('bad', payload)
    assert records.store.health()['reserved_bytes'] == 0


def test_pending_cannot_be_marked_success(records):
    run = records.create('run', request(records))
    with pytest.raises(StorageError): records.finish_after_reap(run['id'], 'completed')


def test_request_order_case_and_child_authority(records):
    payload = request(records)
    parent = records.create('run', payload)
    child = dict(payload, kind='qwen',parent_run_id=parent['id'],
                 models=[dict(model_id='qwen',identity=dict(model='qwen',profile='generated'))])
    created = records.create('qwen', child)
    assert created['counts']['requested'] == 1
    assert records.get(parent['id'])['children'][0]['id'] == created['id']
    assert records.store.health()['reserved_bytes'] == 9*1024**2
    with pytest.raises(StorageError): records.create('bad-parent', dict(child,parent_run_id='0'*32))


def test_create_low_disk_refuses_but_replay_reads(records):
    payload = request(records); saved = records.create('run', payload)
    records.store.quota_bytes = 1
    assert records.create('run',payload) == saved
    with pytest.raises(StorageError): records.create('other',payload)


def valid_step(run, view_index=0, model='compact'):
    from leaflab.testbench.transforms import prepare_views
    from leaflab.inference.contracts import PredictionResult, canonical
    view = prepare_views(image_bytes())[view_index]['view']
    identity = dict(model=model,checkpoint_sha256='a'*64,profile='generated')
    prediction = PredictionResult(model,view['encoded_sha256'],'success',(.8,.1,.1),
                                  'early_blight',canonical(identity)).to_dict()
    return dict(image_id=run['images'][0]['image_id'],model_id=model,view_id=view['view_id'],
                status='valid',prediction=prediction,view=view,error=None,elapsed_seconds=.01)


def publish(records, run, token, step):
    key = tuple(step[k] for k in ('image_id','model_id','view_id'))
    records.begin_step(run['id'],token,key)
    records.append_step(run['id'],token,key,step)


def test_immutable_step_exact_replay_and_complete_result(records):
    run = records.create('run',request(records)); token = records.claim(run['id'])
    for i in range(5): publish(records,run,token,valid_step(run,i))
    step = valid_step(run); key = (step['image_id'],'compact','original')
    records.append_step(run['id'],token,key,step)
    changed = dict(step,elapsed_seconds=.2)
    with pytest.raises(StorageError): records.append_step(run['id'],token,key,changed)
    completed = records.finish_after_reap(run['id'],'completed')
    assert completed['counts'] == dict(requested=5,attempted=5,valid=5,failed=0,cancelled=0,unattempted=0)
    with pytest.raises(StorageError): records.append_step(run['id'],token,key,step)


@pytest.mark.parametrize('mutation',['original','model','nan','cancel','unbegun','changed_blob'])
def test_publication_authority_refuses(records,mutation):
    run = records.create('run',request(records)); token = records.claim(run['id'])
    step = valid_step(run); key = (step['image_id'],'compact','original')
    if mutation != 'unbegun': records.begin_step(run['id'],token,key)
    if mutation == 'original': step['view']['original_sha256'] = '0'*64
    if mutation == 'model': step['prediction']['identity']['checkpoint_sha256'] = '0'*64
    if mutation == 'nan': step['elapsed_seconds'] = float('nan')
    if mutation == 'cancel': records.request_cancel(run['id'])
    if mutation == 'changed_blob':
        (records.store.root/'blobs'/(run['images'][0]['original_sha256']+'.bin')).write_bytes(b'changed')
    with pytest.raises(StorageError): records.append_step(run['id'],token,key,step)
    assert records.get(run['id'])['counts']['valid'] == 0


def test_failed_control_is_not_a_valid_comparison(records):
    from leaflab.testbench.contracts import summarize
    run = records.create('run',request(records)); token = records.claim(run['id'])
    for i in range(5):
        step = valid_step(run,i)
        if i == 1: step.update(status='failed',prediction=None,error='prediction_failed')
        publish(records,run,token,step)
    final = records.finish_after_reap(run['id'],'completed_with_errors')
    assert final['counts']['valid'] == 4 and final['counts']['failed'] == 1
    summary = summarize(final['steps'],[final['images'][0]['image_id']],final['models'])
    assert summary[final['images'][0]['image_id']]['models']['compact']['valid'] == 0


def test_control_rgb_mismatch_and_within_model_identity_change_refuse(records):
    run = records.create('run',request(records)); token = records.claim(run['id'])
    publish(records,run,token,valid_step(run))
    step = valid_step(run,1); key = (step['image_id'],'compact',step['view_id'])
    records.begin_step(run['id'],token,key)
    step['view']['rgb_sha256'] = 'f'*64
    with pytest.raises(StorageError): records.append_step(run['id'],token,key,step)
    step = valid_step(run,1); step['prediction']['identity']['runtime_extra'] = 'changed'
    with pytest.raises(StorageError): records.append_step(run['id'],token,key,step)


def test_active_bench_blocks_case_trash(records):
    payload = request(records); records.create('run',payload)
    with pytest.raises(StorageError): records.store.trash_case(payload['case_id'])


def test_import_lookup_and_private_title_edit_do_not_change_request(records):
    payload = request(records); run = records.create('run',payload)
    assert records.get_import_by_command('input')['image']['image_id'] == payload['image_ids'][0]
    assert records.get_import_by_command('missing') is None
    before = records.snapshot(run['id'])['request_sha256']
    records.update_title(run['id'],'Private filename.jpg')
    assert records.get(run['id'])['title'] == 'Private filename.jpg'
    assert records.snapshot(run['id'])['request_sha256'] == before


def test_concurrent_admission_and_enqueue_publish_only_once(records):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: records.admit_upload('same','batch',image_bytes(),'same.jpg'),range(2)))
    assert results[0] == results[1]
    assert len(records.store.list_cases()) == 1
    payload = request(records)
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs = list(pool.map(lambda _: records.create('same-run',payload),range(2)))
    assert runs[0] == runs[1] and records.list_runs()['total'] == 1


def test_qwen_invalid_is_retained_failed_not_a_label(records):
    from leaflab.testbench.qwen import classify_output
    payload = request(records); parent = records.create('parent',payload)
    child = dict(payload,kind='qwen',parent_run_id=parent['id'],
                 models=[dict(model_id='qwen',identity={'profile_id':'qwen_leaf_mps_fp16_eager_v1'})])
    run = records.create('child',child); token = records.claim(run['id'])
    step = valid_step(run)
    pred = classify_output(' early_blight',original_sha256=run['images'][0]['original_sha256'],
                           prepared_sha256='f'*64,input_tokens=144,output_tokens=3)
    step.update(model_id='qwen',status='failed',prediction=pred,error='invalid_output')
    publish(records,run,token,step)
    final = records.finish_after_reap(run['id'],'completed_with_errors')
    assert final['counts'] == dict(requested=1,attempted=1,valid=0,failed=1,cancelled=0,unattempted=0)
    assert final['steps'][0]['prediction']['raw_text'] == ' early_blight'
    assert final['steps'][0]['prediction']['label'] is None


def test_second_parent_original_can_be_selected_for_qwen(records):
    payload = request(records)
    second = records.admit_upload('second','batch',image_bytes('blue'),'second.jpg')['image']
    payload['image_ids'].append(second['image_id'])
    parent = records.create('parent',payload)
    child = dict(payload,kind='qwen',parent_run_id=parent['id'],image_ids=[second['image_id']],
                 models=[dict(model_id='qwen',identity={'profile_id':'qwen_leaf_mps_fp16_eager_v1'})])
    assert records.create('child',child)['images'][0]['position'] == 0


def test_admission_capacity_counts_only_new_blob_bytes(records,monkeypatch):
    data = image_bytes()
    records.admit_upload('first','batch',data,'first.jpg')
    amounts = []
    real = records.store._capacity
    def capture(db,amount):
        amounts.append(amount); return real(db,amount)
    monkeypatch.setattr(records.store,'_capacity',capture)
    records.admit_upload('second','batch',data,'second.jpg')
    from leaflab.storage.store import DB_MARGIN
    assert amounts == [DB_MARGIN]


def test_timings_are_immutable_bounded_and_loading_semantics_explicit(records):
    run = records.create('run',request(records)); token = records.claim(run['id'])
    records.record_timing(run['id'],token,'preparation',.125)
    records.record_timing(run['id'],token,'preparation',.125)
    assert records.get(run['id'])['timings'] == {'preparation':.125}
    assert records.get(run['id'])['timing_note'] == 'first_call_includes_model_load'
    for phase,value in [('preparation',.2),('invented',1),('compact_setup',float('nan')),('compact_setup',True)]:
        with pytest.raises(StorageError): records.record_timing(run['id'],token,phase,value)
