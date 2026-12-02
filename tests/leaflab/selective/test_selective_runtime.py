import json
import subprocess
import sys
from pathlib import Path
import pytest
from test_app_storage import image_bytes
from selective_generated import Scope,Specialist,generated_policy
from leaflab.selective.runtime import check_image,selective_readiness,load_admitted_policy
from leaflab.selective.contracts import validate_result


def test_production_absent_before_any_runtime(tmp_path):
    assert load_admitted_policy(tmp_path) is None
    assert selective_readiness(tmp_path)['status']=='policy_unavailable'
    assert selective_readiness(tmp_path)['can_check'] is False


def test_import_and_readiness_are_model_free():
    code="import sys; from pathlib import Path; from leaflab.selective.runtime import selective_readiness; selective_readiness(Path('.')); assert not {'torch','open_clip','transformers'} & set(sys.modules)"
    r=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True)
    assert r.returncode==0,r.stderr


def run(tmp_path,*,score=.6,probs=(.1,.8,.1),cancelled=lambda:False):
    scope=Scope(tmp_path,score=score); specialist=Specialist('compact',legacy_root=tmp_path,probs=probs)
    def spec(*a,**k):
        assert scope.closed,'scope and specialist must be serial'
        return specialist
    result=check_image(image_bytes(),policy=generated_policy(),legacy_root=tmp_path,
        scope_factory=lambda root:scope,specialist_factory=spec,cancelled=cancelled)
    return result,scope,specialist


def test_scope_short_circuit_and_exact_evidence(tmp_path):
    r,s,m=run(tmp_path,score=-.9)
    assert r['status']=='withheld_scope' and 'predicted_label' not in r
    assert r['signals']['specialist_evidence']=='not_run_scope_withheld'
    assert r['probabilities'] is None and m.calls==0 and s.closed
    assert r['counts']['specialist_skipped']==1 and r['counts']['specialist_loads']==0
    assert len(r['cosines'])==10 and s.calls.count('text')==10 and s.calls.count('image')==1
    assert validate_result(r)==r


def test_accepted_original_argmax_and_counters(tmp_path):
    r,s,m=run(tmp_path)
    assert r['status']=='predicted' and r['predicted_label']=='late_blight'
    assert r['counts']['scope_loads']==r['counts']['specialist_loads']==1
    assert r['counts']['image_completed']==r['counts']['specialist_completed']==1
    assert m.closed and s.closed and r['verification']=='generated_fixture'
    assert validate_result(r)==r


def test_uncertainty_has_no_label(tmp_path):
    r,_,_=run(tmp_path,probs=(.34,.33,.33))
    assert r['status']=='withheld_uncertainty' and 'predicted_label' not in r
    assert r['probabilities']==[.34,.33,.33]


def test_cancel_before_factory_and_invalid_image(tmp_path):
    forbidden=lambda *a,**k:pytest.fail('must not enter factory')
    kwargs=dict(policy=generated_policy(),legacy_root=tmp_path,scope_factory=forbidden,specialist_factory=forbidden)
    assert check_image(image_bytes(),cancelled=lambda:True,**kwargs)['status']=='cancelled'
    assert check_image(b'not-image',**kwargs)['status']=='invalid_image'


def test_cancel_after_specialist_entry_does_not_count_model_load(tmp_path):
    scope=Scope(tmp_path); specialist=Specialist('compact',legacy_root=tmp_path)
    entered=False
    class EnterThenCancel(Specialist):
        def __enter__(self):
            nonlocal entered
            entered=True
            return super().__enter__()
    specialist=EnterThenCancel('compact',legacy_root=tmp_path)
    result=check_image(image_bytes(),policy=generated_policy(),legacy_root=tmp_path,
        scope_factory=lambda root:scope,specialist_factory=lambda *a,**k:specialist,
        cancelled=lambda:entered)
    assert result['status']=='cancelled' and 'predicted_label' not in result
    assert result['counts']['specialist_loads']==0
    assert result['counts']['specialist_load_attempts']==0
    assert result['counts']['specialist_attempts']==0
    assert specialist.calls==0 and specialist.closed and scope.closed


def test_compact_decoder_invalid_image_is_retained_without_model_load(tmp_path):
    from leaflab.inference.contracts import invalid_result
    scope=Scope(tmp_path)
    class DecoderRejects(Specialist):
        def predict(self,data):
            self.calls+=1
            return invalid_result('compact',data)
    specialist=DecoderRejects('compact',legacy_root=tmp_path)
    result=check_image(image_bytes(),policy=generated_policy(),legacy_root=tmp_path,
        scope_factory=lambda root:scope,specialist_factory=lambda *a,**k:specialist)
    assert result['status']=='invalid_image' and result['error']=='invalid_image'
    assert 'predicted_label' not in result and result['probabilities'] is None
    assert result['counts']['specialist_loads']==0
    assert result['counts']['specialist_attempts']==1
    assert result['counts']['specialist_completed']==1
    assert result['counts']['specialist_failed']==0
    assert specialist.closed and scope.closed and validate_result(result)==result


@pytest.mark.parametrize('problem',['exception','identity','nonfinite','bad_probs'])
def test_failures_are_sanitized_and_nonreusable(tmp_path,problem):
    s=Scope(tmp_path);m=Specialist('compact',legacy_root=tmp_path)
    if problem=='exception':s.encode_image=lambda data:(_ for _ in ()).throw(RuntimeError('/secret/token'))
    if problem=='identity':s.identity=lambda:{'fixture':'changed'}
    if problem=='nonfinite':s.encode_image=lambda data:[float('nan')]*512
    if problem=='bad_probs':m.probs=(.8,.8,.8)
    r=check_image(image_bytes(),policy=generated_policy(),legacy_root=tmp_path,
        scope_factory=lambda root:s,specialist_factory=lambda *a,**k:m)
    assert r['status']=='failed' and 'predicted_label' not in r and s.closed
    assert 'secret' not in json.dumps(r) and 'token' not in json.dumps(r)


@pytest.mark.parametrize('boundary',['text','scope_complete','specialist_complete','specialist_fatal'])
def test_review_i1_valid_partial_and_unknown_load_evidence_is_preserved(tmp_path,boundary):
    scope=Scope(tmp_path);specialist=Specialist('compact',legacy_root=tmp_path)
    def cancelled():
        return (boundary=='text' and len(scope.calls)>=1 or
                boundary=='scope_complete' and 'image' in scope.calls or
                boundary=='specialist_complete' and specialist.calls==1)
    if boundary=='specialist_fatal':
        def fatal(data):
            specialist.calls+=1
            raise RuntimeError('unknown native work; no retained successful load evidence')
        specialist.predict=fatal
    result=check_image(image_bytes(),policy=generated_policy(),legacy_root=tmp_path,
        scope_factory=lambda _:scope,specialist_factory=lambda *a,**k:specialist,cancelled=cancelled)
    assert result['status']==('failed' if boundary=='specialist_fatal' else 'cancelled')
    assert 'predicted_label' not in result and validate_result(result)==result
    counts=result['counts']
    if boundary=='text':assert counts['text_encodes']==1 and counts['image_attempts']==0
    if boundary=='scope_complete':assert counts['image_completed']==1 and counts['specialist_attempts']==0
    if boundary=='specialist_complete':assert counts['specialist_completed']==counts['specialist_loads']==1
    if boundary=='specialist_fatal':
        assert counts['specialist_attempts']==counts['specialist_failed']==1
        assert counts['specialist_loads']==counts['specialist_load_attempts']==0
