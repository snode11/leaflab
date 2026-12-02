import json
import pytest
from leaflab.storage import Store,StorageError
from leaflab.testbench.records import TestBenchRecords
from leaflab.selective.records import SelectiveRecords
from leaflab.selective.runtime import check_image
from test_app_storage import image_bytes
from selective_generated import generated_policy,policy_document,Scope,Specialist


def setup(tmp_path,policy=True):
    store=Store(tmp_path/'workspace',min_free_bytes=0);bench=TestBenchRecords(store)
    upload=bench.admit_upload('upload','batch',image_bytes(),'generated.png')
    records=SelectiveRecords(store)
    job=records.create('check',upload['image']['image_id'],policy=policy_document() if policy else None)
    return records,upload,job


def result(records,job,score=.6):
    return check_image(records.read_image(job['image']['image_id']),policy=generated_policy(),legacy_root=records.store.root,
        scope_factory=lambda root:Scope(root,score=score),specialist_factory=Specialist)


def test_missing_policy_is_saved_unavailable(tmp_path):
    records,u,j=setup(tmp_path,False)
    assert j['status']=='completed' and j['result']['status']=='unavailable'
    assert records.create('check',u['image']['image_id'],policy=None)==j
    assert records.store.health()['reserved_bytes']==0
    assert 'predicted_label' not in j['result']


def test_cv_i1_unmeasured_unavailable_total_stays_null_on_reopen_and_export(tmp_path):
    records,u,created=setup(tmp_path,False)
    reopened=records.get(created['id'])
    exported=json.loads(records.export(created['id'],'json'))['job']
    for job in (created,reopened,exported):
        assert job['result']['status']=='unavailable'
        assert job['result']['timings']['total'] is None
        assert not any(job['result']['counts'].values())
        assert 'predicted_label' not in job['result']
    assert '&quot;total&quot;: null' in records.export(created['id'],'html').decode()


def test_immutable_command_and_terminal_publication(tmp_path):
    records,u,j=setup(tmp_path);token=records.claim(j['id']);r=result(records,j)
    records.stage_result(j['id'],token,r)
    assert records.get(j['id'])['result'] is None
    assert records.store.health()['reserved_bytes']==1024**2
    done=records.finish_after_reap(j['id'],'completed')
    assert done['result']==r and done['result']['predicted_label']=='late_blight'
    assert records.create('check',u['image']['image_id'],policy=policy_document())==done
    assert records.get_by_command('check')==done and records.list_jobs()['total']==1
    with pytest.raises(StorageError):records.stage_result(j['id'],token,r)
    assert records.store.health()['reserved_bytes']==0


def test_changed_policy_conflicts(tmp_path):
    records,u,j=setup(tmp_path);d=policy_document();d['policy_id']='other'
    with pytest.raises(StorageError):records.create('check',u['image']['image_id'],policy=d)


def test_cancel_fences_publication_and_preserves_slot_reservation(tmp_path):
    records,u,j=setup(tmp_path);token=records.claim(j['id']);r=result(records,j)
    records.request_stop(j['id'],'cancelled')
    with pytest.raises(StorageError):records.stage_result(j['id'],token,r)
    assert records.store.health()['reserved_bytes']==1024**2
    done=records.finish_after_reap(j['id'],'cancelled','cancelled')
    assert done['status']=='cancelled' and done['result'] is None


def test_staged_success_crash_never_exposes_label(tmp_path):
    records,u,j=setup(tmp_path);t=records.claim(j['id']);records.stage_result(j['id'],t,result(records,j))
    done=records.finish_after_reap(j['id'],'interrupted','process_interrupted')
    assert done['result']['status']=='interrupted' and 'predicted_label' not in done['result']


def test_exports_and_active_case_guard(tmp_path):
    records,u,j=setup(tmp_path);t=records.claim(j['id']);records.stage_result(j['id'],t,result(records,j,-.9))
    with pytest.raises(StorageError):records.store.trash_case(u['case_id'])
    records.finish_after_reap(j['id'],'completed')
    doc=json.loads(records.export(j['id'],'json'))
    assert doc['job']['result']['status']=='withheld_scope' and 'predicted_label' not in doc['job']['result']
    assert b'not a diagnosis' in records.export(j['id'],'html')
    records.store.trash_case(u['case_id']);records.store.purge_case(u['case_id'],'DELETE')
    assert records.read_image(j['image']['image_id'])==image_bytes()


@pytest.mark.parametrize('boundary',['stage','saved'])
def test_review_i1_impossible_count_evidence_refuses_at_persistence_boundary(tmp_path,boundary):
    from leaflab.selective.contracts import canonical
    records,u,j=setup(tmp_path);token=records.claim(j['id']);candidate=result(records,j)
    if boundary=='saved':
        records.stage_result(j['id'],token,candidate);records.finish_after_reap(j['id'],'completed')
    candidate['counts']={key:0 for key in candidate['counts']}
    if boundary=='stage':
        with pytest.raises(StorageError):records.stage_result(j['id'],token,candidate)
        assert records.get(j['id'])['result'] is None
    else:
        with records.store._mutation(None) as db:
            db.execute('UPDATE selective_runs SET result_json=? WHERE id=?',(canonical(candidate),j['id']))
        with pytest.raises(StorageError):records.get(j['id'])
