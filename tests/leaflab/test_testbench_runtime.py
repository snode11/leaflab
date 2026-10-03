"""Generated pixels only: fixed suite and truthful comparison accounting."""
import hashlib
import io

import pytest
from PIL import Image


def photo():
    stream = io.BytesIO()
    Image.new('RGB', (48, 24), (90, 160, 60)).save(stream, format='JPEG')
    return stream.getvalue()


def test_fixed_views_preserve_original_and_control_pixels():
    from leaflab.testbench.transforms import prepare_views
    data = photo()
    views = prepare_views(data)
    assert [v['view']['view_id'] for v in views] == [
        'original', 'encoding_control', 'darker', 'brighter', 'mild_blur']
    assert views[0]['data'] == data
    assert views[0]['view']['rgb_sha256'] == views[1]['view']['rgb_sha256']
    for item in views:
        view = item['view']
        assert view['encoded_sha256'] == hashlib.sha256(item['data']).hexdigest()
        assert view['original_sha256'] == hashlib.sha256(data).hexdigest()
        assert (view['width'], view['height']) == (48, 24)
    assert views[2]['view']['parameters'] == {'factor': .85}
    assert views[3]['view']['parameters'] == {'factor': 1.15}
    assert views[4]['view']['parameters'] == {'radius': .25}
    with Image.open(io.BytesIO(views[1]['data'])) as image:
        assert image.format == 'PNG' and not image.getexif()


@pytest.mark.parametrize('data', [b'', b'not an image', b'x' * (8 * 2**20 + 1)], ids=['empty', 'malformed', 'oversize'])
def test_invalid_images_refuse(data):
    from leaflab.testbench.transforms import prepare_views
    with pytest.raises(ValueError):
        prepare_views(data)


def test_preview_matches_recorded_identity_or_refuses():
    from leaflab.testbench.transforms import prepare_views, preview_view
    data = photo()
    view = prepare_views(data)[2]['view']
    preview = preview_view(data, view)
    assert preview.startswith(b'\xff\xd8') and len(preview) <= 256 * 1024
    with pytest.raises(ValueError):
        preview_view(data, dict(view, encoded_sha256='0' * 64))


def test_summary_uses_control_not_original_and_missing_is_unavailable():
    from leaflab.testbench.contracts import summarize
    steps = [dict(image_id='i', model_id='compact', view_id=view, status='valid',
                  prediction={'predicted_label': label}) for view, label in [
        ('original', 'early_blight'), ('encoding_control', 'late_blight'),
        ('darker', 'late_blight'), ('brighter', 'early_blight')]]
    result = summarize(steps, ['i'], ['compact'])
    assert result['i']['models']['compact'] == dict(
        encoding_changed=True, changed=1, valid=2, requested=3, unavailable=1)
    assert result['i']['agreement'] is None


def request():
    return dict(schema_version=1, suite_id='leaf_upload_checks_v1', kind='specialist',
                parent_run_id=None, title='Photo', case_id='case', image_ids=['image'],
                models=[dict(model_id='compact', identity={'checkpoint_sha256': 'a' * 64})])


def test_closed_request_rejects_ambiguous_selection_and_is_detached():
    from leaflab.testbench.contracts import validate_request
    value = request()
    assert validate_request(value) == value and validate_request(value) is not value
    for change in [{'image_ids': ['image'] * 2}, {'image_ids': []},
                   {'schema_version': True}, {'models': []}, {'secret': 'no'}]:
        with pytest.raises(ValueError):
            validate_request(dict(value, **change))


def test_step_canonical_prediction_and_binding():
    from leaflab.inference.contracts import success_result
    from leaflab.testbench.contracts import validate_step, validate_binding
    from leaflab.testbench.transforms import prepare_views
    item = prepare_views(photo())[0]
    prediction = success_result('compact', item['data'], dict(labels=['early_blight', 'late_blight', 'leaf_mold'],
        probabilities=[.8, .1, .1], predicted_label='early_blight'),
        {'model': 'compact', 'backend': {'checkpoint_sha256': 'a' * 64}}).to_dict()
    step = dict(image_id='image', model_id='compact', view_id='original', status='valid',
                prediction=prediction, view=item['view'], error=None, elapsed_seconds=.1)
    assert validate_step(step) == step
    images = [dict(image_id='image', original_sha256=item['view']['original_sha256'])]
    validate_binding(step, request(), images)
    with pytest.raises(ValueError):
        validate_binding(dict(step, image_id='other'), request(), images)
    for change in [{'elapsed_seconds': float('nan')}, {'status': 'failed'},
                   {'view': dict(item['view'], encoded_sha256='0'*64)},
                   {'view': dict(item['view'], parameters={'factor': 12})}]:
        with pytest.raises(ValueError):
            validate_step(dict(step, **change))


@pytest.mark.parametrize('image_count',[1,8])
def test_serial_runtime_five_views_one_session_per_model(tmp_path,image_count):
    from leaflab.testbench.runtime import run_specialists
    from leaflab.inference.contracts import success_result
    events = []
    data = photo()

    class Records:
        def __init__(self): self.steps = [];self.timings={}
        def record_timing(self,run,token,phase,seconds):self.timings[phase]=seconds
        def claim(self, run_id): return 'token'
        def snapshot(self, run_id):
            value = request()
            value['image_ids']=['image'+str(i) for i in range(image_count)]
            value['models'].append(dict(model_id='dino', identity={'checkpoint_sha256': 'a'*64}))
            return dict(request=value, run=dict(images=[dict(image_id=image_id,
                original_sha256=hashlib.sha256(data).hexdigest()) for image_id in value['image_ids']]))
        def set_phase(self, *args): pass
        def is_cancel_requested(self, *args): return False
        def begin_step(self, *args): pass
        def append_step(self, run, token, key, result): self.steps.append(result)

    class Session:
        def __init__(self, model, **kwargs): self.model = model
        def __enter__(self): events.append(('load', self.model)); return self
        def __exit__(self, *args): events.append(('close', self.model))
        def predict(self, raw):
            events.append(('predict', self.model))
            return success_result(self.model, raw, dict(labels=['early_blight','late_blight','leaf_mold'],
                probabilities=[.8,.1,.1], predicted_label='early_blight'),
                {'model': self.model, 'checkpoint_sha256': 'a'*64})

    records = Records()
    run_specialists(records, 'run', read_image=lambda image_id: data,
                    legacy_root=tmp_path, session_factory=Session)
    assert len(records.steps) == 10*image_count
    assert set(records.timings)=={'preparation','compact_setup','dino_setup'}
    assert all(s['status'] == 'valid' for s in records.steps)
    assert events == [(action, model) for model in ['compact','dino']
                      for action in ['load', *(['predict']*(5*image_count)), 'close']]


def test_qwen_invalid_is_committed_once_and_reservation_held(tmp_path):
    from leaflab.storage import Store
    from leaflab.testbench.records import TestBenchRecords
    from leaflab.testbench.runtime import run_qwen
    from leaflab.testbench.qwen import classify_output, PROFILE_ID
    records=TestBenchRecords(Store(tmp_path/'workspace',min_free_bytes=0))
    admitted=records.admit_upload('u','batch',photo(),'photo.jpg')
    value=request();value.update(case_id=admitted['case_id'], image_ids=[admitted['image']['image_id']])
    parent=records.create('parent',value)
    value.update(kind='qwen',parent_run_id=parent['id'],models=[dict(model_id='qwen',identity={'profile_id':PROFILE_ID})])
    child=records.create('qwen',value)
    calls=[]
    def classifier(data,**kwargs):
        calls.append(data)
        return classify_output('early_blight\n', original_sha256=hashlib.sha256(data).hexdigest(),
                               prepared_sha256='b'*64,input_tokens=146,output_tokens=4)
    run_qwen(records,child['id'],read_image=records.read_original,legacy_root=tmp_path,classifier=classifier)
    saved=records.get(child['id'])
    assert len(calls)==1 and saved['status']=='running'
    assert saved['steps'][0]['prediction']['raw_text']=='early_blight\n'
    assert saved['steps'][0]['status']=='failed'
    assert records.store.health()['reserved_bytes']==9*1024**2
    assert records.finish_after_reap(child['id'],'completed_with_errors')['counts']['failed']==1


@pytest.mark.parametrize('invalid_call',[0,2])
def test_invalid_input_does_not_poison_later_durable_success(tmp_path,invalid_call):
    from leaflab.storage import Store
    from leaflab.testbench.records import TestBenchRecords
    from leaflab.testbench.runtime import run_specialists
    from leaflab.testbench.contracts import summarize
    from leaflab.inference.contracts import success_result,invalid_result
    records=TestBenchRecords(Store(tmp_path/'workspace',min_free_bytes=0))
    admitted=[records.admit_upload('u'+str(i),'batch',photo(),'photo.jpg') for i in range(2)]
    value=request();value.update(case_id=admitted[0]['case_id'],
                               image_ids=[v['image']['image_id'] for v in admitted])
    saved=records.create('run',value)
    calls=[]
    class Session:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def predict(self,data):
            position=len(calls);calls.append(data)
            if position==invalid_call:return invalid_result('compact',data)
            return success_result('compact',data,dict(labels=['early_blight','late_blight','leaf_mold'],
                probabilities=[.8,.1,.1],predicted_label='early_blight'),
                {'model':'compact','checkpoint_sha256':'a'*64})
    run_specialists(records,saved['id'],read_image=records.read_original,legacy_root=tmp_path,session_factory=Session)
    result=records.finish_after_reap(saved['id'],'completed_with_errors')
    assert len(calls)==10 and result['counts']['valid']==9 and result['counts']['failed']==1
    failure=result['steps'][invalid_call]
    assert failure['error']=='invalid_image' and failure['prediction']['identity'] is None
    assert failure['prediction']['status']=='invalid_image'
    summaries=summarize(result['steps'],value['image_ids'],['compact'])
    assert summaries[value['image_ids'][1]]['models']['compact']['valid']==3
    assert summaries[value['image_ids'][0]]['models']['compact']['valid']==(3 if invalid_call==0 else 2)


def test_changed_success_identity_is_still_refused_durably(tmp_path):
    from leaflab.storage import Store
    from leaflab.testbench.records import TestBenchRecords
    from leaflab.testbench.runtime import run_specialists
    from leaflab.inference.contracts import success_result
    records=TestBenchRecords(Store(tmp_path/'workspace',min_free_bytes=0))
    admitted=records.admit_upload('u','batch',photo(),'photo.jpg')
    value=request();value.update(case_id=admitted['case_id'],image_ids=[admitted['image']['image_id']])
    saved=records.create('run',value)
    class Session:
        def __init__(self,*args,**kwargs):self.calls=0
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def predict(self,data):
            self.calls+=1
            return success_result('compact',data,dict(labels=['early_blight','late_blight','leaf_mold'],
                probabilities=[.8,.1,.1],predicted_label='early_blight'),
                {'model':'compact','checkpoint_sha256':'a'*64,'producer':'first' if self.calls==1 else 'changed'})
    run_specialists(records,saved['id'],read_image=records.read_original,legacy_root=tmp_path,session_factory=Session)
    result=records.finish_after_reap(saved['id'],'completed_with_errors')
    assert result['counts']['valid']==1 and result['counts']['failed']==4
    assert all(s['prediction'] is None and s['error']=='prediction_failed' for s in result['steps'][1:])


def test_large_lossless_control_does_not_block_original_qwen_preview_or_reconstruction(tmp_path):
    import random
    from leaflab.storage import Store
    from leaflab.storage.images import inspect_image
    from leaflab.testbench.records import TestBenchRecords
    from leaflab.testbench.runtime import run_qwen,reconstruct_view
    from leaflab.testbench.transforms import prepare_views,preview_view
    from leaflab.testbench.qwen import classify_output,PROFILE_ID
    pixels=random.Random(20261003).randbytes(2000*2000*3)
    stream=io.BytesIO();Image.frombytes('RGB',(2000,2000),pixels).save(stream,format='JPEG',quality=75)
    data=stream.getvalue()
    assert len(data)<8*2**20 and inspect_image(data,make_preview=False)[1:3]==(2000,2000)
    with pytest.raises(ValueError,match='8 MiB'):
        prepare_views(data)
    records=TestBenchRecords(Store(tmp_path/'workspace',min_free_bytes=0))
    admitted=records.admit_upload('u','batch',data,'generated.jpg')
    value=request();value.update(case_id=admitted['case_id'],image_ids=[admitted['image']['image_id']])
    parent=records.create('parent',value)
    value.update(kind='qwen',parent_run_id=parent['id'],models=[dict(model_id='qwen',identity={'profile_id':PROFILE_ID})])
    child=records.create('child',value);calls=[]
    def classifier(raw,**kwargs):
        calls.append(raw)
        return classify_output('leaf_mold',original_sha256=hashlib.sha256(raw).hexdigest(),
                               prepared_sha256='b'*64,input_tokens=146,output_tokens=3)
    run_qwen(records,child['id'],read_image=records.read_original,legacy_root=tmp_path,classifier=classifier)
    result=records.get(child['id'])
    assert len(calls)==1 and calls[0]==data
    assert result['steps'][0]['status']=='valid'
    view=result['steps'][0]['view']
    assert view['original_sha256']==hashlib.sha256(data).hexdigest()
    assert preview_view(data,view).startswith(b'\xff\xd8')
    png,observed=reconstruct_view(records,result['images'][0],view)
    assert observed==view and len(png)>8*2**20
    with Image.open(io.BytesIO(png)) as image:
        assert hashlib.sha256(image.tobytes()).hexdigest()==view['rgb_sha256']
