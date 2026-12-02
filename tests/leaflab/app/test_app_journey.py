"""Generated application integration; never a scientific result or accuracy test."""
import hashlib
import io
import json
import time
from types import SimpleNamespace

import pytest
from PIL import Image

from leaflab.storage import Store, StorageError
from leaflab.app.worker import Controller


def picture(number=0, width=40):
    output=io.BytesIO()
    Image.new('RGB',(width,40),(number%256,(number//256)%256,80)).save(output,format='PNG')
    return output.getvalue()


class GeneratedPredictor:
    def __init__(self,model,*,legacy_root):self.model=model
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def predict(self,data):
        invalid=Image.open(io.BytesIO(data)).width<32
        record=dict(schema_version=1,model=self.model,image_sha256=hashlib.sha256(data).hexdigest(),
                    status='invalid_image' if invalid else 'success',
                    labels=['early_blight','late_blight','leaf_mold'],
                    probabilities=None if invalid else [.6,.3,.1],
                    predicted_label=None if invalid else 'early_blight',
                    error='invalid_image' if invalid else None,
                    identity=None if invalid else {'model':self.model,'generated_engineering_fixture':True})
        return SimpleNamespace(to_dict=lambda:record)


def until_done(controller,job_id):
    deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        controller.tick()
        job=controller.jobs.get(job_id)
        if job['status'] not in ('queued','running'):return job
        time.sleep(.02)
    pytest.fail('Bounded generated batch timed out')


def test_saved_case_serial_compare_reports_snapshot_and_fresh_restore(tmp_path):
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    case=store.create_case('Generated case','Plant QA','Test plot')
    image=store.import_image(case['id'],picture(),filename='private-filename.png')
    store.add_observation(case['id'],'=not a spreadsheet formula <script>no()</script>',uncertain=True)
    controller=Controller(store,tmp_path,predictor_factory=GeneratedPredictor)
    try:
        job=controller.jobs.enqueue('same-command',case['id'],[image['id']],['compact','dino'])
        assert controller.jobs.enqueue('same-command',case['id'],[image['id']],['compact','dino'])['id']==job['id']
        assert until_done(controller,job['id'])['status']=='completed'
    finally:controller.shutdown()
    reopened=Store(store.root,min_free_bytes=0)
    record=reopened.get_case(case['id'])
    assert len(record['runs'])==2 and record['observations'][0]['uncertain']
    for fmt in ('json','csv','html'):
        data=reopened.export_case(case['id'],format=fmt)
        assert b'private-filename.png' not in data
        assert str(store.root).encode() not in data
        if fmt=='html':assert b'<script>no()' not in data
    archive=reopened.backup()
    verified=reopened.verify_backup(archive)
    assert verified
    restored=reopened.restore_backup(archive,tmp_path/'fresh',min_free_bytes=0)
    assert restored
    after=Store(tmp_path/'fresh',min_free_bytes=0).get_case(case['id'])
    assert after['runs']==record['runs'] and after['observations']==record['observations']
    assert Store(tmp_path/'fresh',min_free_bytes=0).read_image(image['id'])==picture()
    with pytest.raises(StorageError):reopened.restore_backup(archive,tmp_path/'fresh',min_free_bytes=0)


def test_200_item_accounting_and_malformed_import_no_partial_record(tmp_path):
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    case=store.create_case('Generated 200-image batch')
    ids=[]
    for n in range(200):
        ids.append(store.import_image(case['id'],picture(n,width=16 if n==0 else 40))['id'])
    with pytest.raises(StorageError):store.import_image(case['id'],b'not an image',filename='broken.jpg')
    assert len(store.get_case(case['id'])['images'])==200
    controller=Controller(store,tmp_path,predictor_factory=GeneratedPredictor)
    try:
        job=controller.jobs.enqueue('batch-200',case['id'],ids,['compact'])
        result=until_done(controller,job['id'])
    finally:controller.shutdown()
    assert result['status']=='completed_with_errors'
    assert len(result['items'])==200 and all(i['result_id'] for i in result['items'])
    records=store.get_case(case['id'])['runs']
    assert len(records)==200 and sum(r['result']['status']=='invalid_image' for r in records)==1
    assert store.health()['reserved_bytes']==0
