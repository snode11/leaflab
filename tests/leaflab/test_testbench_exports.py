"""Metadata-first exports and explicit authenticated, stripped image copies."""
import base64
import hashlib
import io
import json

import pytest

from leaflab.storage import Store, StorageError
from leaflab.testbench.records import TestBenchRecords
from test_app_storage import image_bytes
from test_testbench_records import request, valid_step, publish


@pytest.fixture
def completed(tmp_path):
    records = TestBenchRecords(Store(tmp_path/'bench',min_free_bytes=0))
    payload = request(records); payload['title'] = 'secret-person-photo.jpg'
    run = records.create('test',payload); token = records.claim(run['id'])
    for index in range(5): publish(records,run,token,valid_step(run,index))
    records.finish_after_reap(run['id'],'completed')
    return records, run['id']


def reconstruct(image,view):
    from PIL import Image, ImageOps, PngImagePlugin
    from leaflab.testbench.transforms import prepare_views
    prepared = next(p for p in prepare_views(image_bytes()) if p['view']['view_id'] == view['view_id'])
    pixels = ImageOps.exif_transpose(Image.open(io.BytesIO(prepared['data']))).convert('RGB')
    info = PngImagePlugin.PngInfo(); info.add_text('private','metadata must not ship')
    output = io.BytesIO(); pixels.save(output,format='PNG',pnginfo=info)
    return output.getvalue(),prepared['view']


@pytest.mark.parametrize('format',['json','html'])
def test_metadata_default_is_private_and_never_calls_reconstruction(completed,format):
    from leaflab.testbench.exports import export_run
    records,key = completed
    def forbidden(*args): raise AssertionError('default export read pixels')
    data,mime = export_run(records,key,format=format,reconstruct_view=forbidden)
    assert b'secret-person' not in data and b'private.jpg' not in data
    assert b'base64' not in data and b'Without the retained original' in data
    assert mime.startswith('application/json' if format == 'json' else 'text/html')
    if format == 'json':
        value = json.loads(data)
        assert value['run']['counts']['valid'] == 5 and 'title' not in value['request']
        assert value['request_sha256'] == records.snapshot(key)['request_sha256']


def test_opt_in_images_are_pixels_only_with_separate_export_identity(completed):
    from PIL import Image
    from leaflab.testbench.exports import export_run
    records,key = completed
    raw,mime = export_run(records,key,include_images=True,reconstruct_view=reconstruct)
    result = json.loads(raw)
    assert len(result['export_images']) == 5
    for item in result['export_images']:
        png = base64.b64decode(item['data_base64'])
        assert hashlib.sha256(png).hexdigest() == item['export_sha256']
        assert not Image.open(io.BytesIO(png)).info
        assert item['original_sha256'] == result['run']['images'][0]['original_sha256']
    assert b'metadata must not ship' not in raw


@pytest.mark.parametrize('kind',['identity','pixels','missing','cap'])
def test_image_export_refuses_unreproducible_or_excessive_output(completed,kind,monkeypatch):
    from leaflab.testbench import exports
    records,key = completed
    def bad(image,view):
        data,observed = reconstruct(image,view)
        if kind == 'identity': observed = dict(observed,pillow_version='wrong')
        if kind == 'pixels': data = image_bytes(color='blue')
        return data,observed
    if kind == 'cap': monkeypatch.setattr(exports,'MAX_EXPORT',100)
    with pytest.raises(StorageError):
        exports.export_run(records,key,include_images=True,
                           reconstruct_view=None if kind == 'missing' else bad)


def test_html_escapes_retained_raw_text(completed):
    from leaflab.testbench.exports import export_run
    records,key = completed
    # The renderer escapes all metadata, including user-provided command IDs
    # indirectly constrained by records. A harmless marker in model profile is
    # bound at creation and therefore cannot become executable markup.
    payload = request(records); payload['models'][0]['identity']['profile'] = '<script>x</script>'
    run = records.create('escaped',payload)
    data,_ = export_run(records,run['id'],format='html')
    assert b'<script>' not in data and b'&lt;script&gt;' in data


def test_large_original_png_exports_from_reopened_durable_qwen_child(tmp_path):
    """Upload/model bound is 8 MiB; a lossless export has the 64 MiB budget."""
    import random
    from PIL import Image
    from leaflab.testbench.exports import export_run, MAX_EXPORT
    from leaflab.testbench.runtime import run_qwen, reconstruct_view
    from leaflab.testbench.transforms import prepare_views
    from leaflab.testbench.qwen import classify_output, PROFILE_ID
    pixels = random.Random(20261003).randbytes(2000*2000*3)
    stream = io.BytesIO()
    Image.frombytes('RGB',(2000,2000),pixels).save(stream,format='JPEG',quality=75)
    original = stream.getvalue()
    assert len(original) < 8*1024**2
    with pytest.raises(ValueError,match='8 MiB'):
        prepare_views(original)  # The specialist limit must not be relaxed.
    records = TestBenchRecords(Store(tmp_path/'large-export',min_free_bytes=0))
    admitted = records.admit_upload('large','batch',original,'private-original.jpg')
    value = dict(schema_version=1,suite_id='leaf_upload_checks_v1',kind='specialist',
                 parent_run_id=None,title='Private title',case_id=admitted['case_id'],
                 image_ids=[admitted['image']['image_id']],models=[dict(model_id='compact',
                 identity={'model':'compact','profile':'generated'})])
    parent = records.create('parent',value)
    records.finish_after_reap(parent['id'],'failed','preparation_failed')
    value.update(kind='qwen',parent_run_id=parent['id'],
                 models=[dict(model_id='qwen',identity={'profile_id':PROFILE_ID})])
    child = records.create('child',value); calls = []
    def classifier(data,**kwargs):
        calls.append(hashlib.sha256(data).hexdigest())
        return classify_output('leaf_mold',original_sha256=calls[-1],prepared_sha256='b'*64,
                               input_tokens=146,output_tokens=3)
    run_qwen(records,child['id'],read_image=records.read_original,legacy_root=tmp_path,classifier=classifier)
    records.finish_after_reap(child['id'],'completed')
    reopened = TestBenchRecords(Store(records.store.root,min_free_bytes=0))
    data,mime = export_run(reopened,child['id'],include_images=True,
                          reconstruct_view=lambda image,view: reconstruct_view(reopened,image,view))
    assert len(calls) == 1 and len(data) <= MAX_EXPORT and mime.startswith('application/json')
    report = json.loads(data); item, = report['export_images']
    png = base64.b64decode(item['data_base64'])
    assert len(png) > 8*1024**2 and hashlib.sha256(png).hexdigest() == item['export_sha256']
    assert item['original_sha256'] == item['model_input_sha256'] == hashlib.sha256(original).hexdigest()
    with Image.open(io.BytesIO(png)) as image:
        assert image.size == (2000,2000) and not image.info
        assert hashlib.sha256(image.tobytes()).hexdigest() == item['rgb_sha256']
    assert report['run']['counts']['valid'] == 1 and b'private-original' not in data


def test_export_does_not_relax_specialist_variant_byte_bound(completed):
    from leaflab.testbench.exports import export_image
    records,key = completed
    run = records.get(key); view = run['steps'][1]['view']
    with pytest.raises(StorageError,match='byte bound'):
        export_image(run['images'][0],view,lambda *_: (b'x'*(8*1024**2+1),view))


@pytest.mark.parametrize('kind',['over_20mp','animated'])
def test_export_png_decoded_bounds_precede_pixel_processing(completed,kind):
    from PIL import Image
    from leaflab.testbench.exports import export_image
    records,key = completed
    run = records.get(key); view = run['steps'][0]['view']
    stream = io.BytesIO()
    if kind == 'over_20mp':
        Image.new('RGB',(5000,4001)).save(stream,format='PNG')
    else:
        Image.new('RGB',(2,2),'red').save(stream,format='PNG',save_all=True,
                                         append_images=[Image.new('RGB',(2,2),'blue')])
    with pytest.raises(StorageError,match='single PNG up to 20 megapixels'):
        export_image(run['images'][0],view,lambda *_: (stream.getvalue(),view))
