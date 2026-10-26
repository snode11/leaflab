"""Serial injected runtime. No production policy is admitted by this milestone."""
import hashlib
import math
import time
from .contracts import (BANK_ID,TASK_TEXTS,CONTRAST_TEXTS,COUNT_KEYS,require,
                        validate_result,canonical)
from .policy import Policy,decide,score_scope

# A future accepted policy needs explicit code-owned calibration/native admission.
# Neither a generated policy nor a user file/threshold can populate this mapping.
ADMITTED_POLICIES = {}


def load_admitted_policy(legacy_root):
    # Do not discover files or trust self-declared JSON approvals.
    return None


def selective_readiness(legacy_root):
    return dict(can_check=False,status='policy_unavailable',
        reason='No checkpoint-matched operational calibration and native acceptance admitted.',
        verification='not_verified',runtime_verified=False)


def blank_result(data,policy=None):
    return dict(schema_version=1,kind='leaf_selective_v1',input_sha256=hashlib.sha256(data).hexdigest(),
        status='unavailable',verification=policy.to_dict()['verification'] if policy else 'not_verified',
        policy=policy.to_dict() if policy else None,bank_id=BANK_ID,stage='admission',
        scope_identity=None,specialist_identity=None,cosines=None,probabilities=None,
        signals=dict(s=None,m=None,scope_percentile=None,msp_percentile=None,q=None,
            scope_failed=None,uncertainty_failed=None,specialist_evidence='not_run'),
        counts={k:0 for k in COUNT_KEYS},timings={k:None for k in ('preparation','scope','specialist','total')},
        error='policy_unavailable')


def _vector(value):
    require(type(value) is list and len(value)==512 and
        all(type(x) in (int,float) and math.isfinite(x) for x in value))
    length=math.sqrt(math.fsum(x*x for x in value))
    require(abs(length-1)<=1e-5)
    return value


def _original(value,data,identity):
    from leaflab.inference.contracts import PredictionResult
    require(type(value) is dict)
    original=PredictionResult(value['model'],value['image_sha256'],value['status'],
        tuple(value['probabilities']) if value['probabilities'] is not None else None,
        value['predicted_label'],canonical(value['identity']) if value['identity'] is not None else None,
        value['error'])
    require(original.to_dict()==value and value['model']=='compact'
        and value['image_sha256']==hashlib.sha256(data).hexdigest())
    if original.status=='success':require(value['identity']==identity)
    return original


def check_image(data,*,policy,legacy_root,scope_factory,specialist_factory,cancelled=lambda:False):
    require(type(data) is bytes and type(policy) is Policy)
    result=blank_result(data,policy);counts=result['counts'];started=time.monotonic()
    def stop():
        if cancelled():
            result.update(status='cancelled',error='cancelled')
            return True
        return False
    def finish():
        result['timings']['total']=time.monotonic()-started
        return validate_result(result)
    if stop():return finish()
    result['stage']='preparing';phase=time.monotonic()
    try:
        from leaflab.storage.images import inspect_image
        inspect_image(data)
    except Exception:
        result.update(status='invalid_image',error='invalid_image')
        result['timings']['preparation']=time.monotonic()-phase
        return finish()
    result['timings']['preparation']=time.monotonic()-phase
    if stop():return finish()
    profile=policy.to_dict();result['stage']='scope';phase=time.monotonic()
    try:
        counts['scope_load_attempts']+=1
        with scope_factory(legacy_root) as scope:
            counts['scope_loads']+=1
            require(scope.identity()==profile['scope_identity'])
            if stop():return finish()
            texts=[];counts['text_cache_misses']+=1
            for text in (*TASK_TEXTS,*CONTRAST_TEXTS):
                if stop():return finish()
                texts.append(_vector(scope.encode_text(text)));counts['text_encodes']+=1
            if stop():return finish()
            counts['image_attempts']+=1
            image=_vector(scope.encode_image(data));counts['image_completed']+=1
            require(scope.identity()==profile['scope_identity'])
            cosines=tuple(math.fsum(x*y for x,y in zip(image,t)) for t in texts)
            result['cosines']=list(cosines);result['scope_identity']=scope.identity()
        result['timings']['scope']=time.monotonic()-phase
        first=decide(policy,cosines,None)
        result['signals'].update({k:v for k,v in first.items() if k!='status'},s=score_scope(cosines))
        if first['status']=='withheld_scope':
            counts['specialist_skipped']=1
            result.update(status='withheld_scope',stage='finished',error=None)
            return finish()
        if stop():return finish()
        result['stage']='specialist';phase=time.monotonic()
        with specialist_factory('compact',legacy_root=legacy_root) as specialist:
            if stop():return finish()
            counts['specialist_attempts']+=1
            original=_original(specialist.predict(data).to_dict(),data,profile['specialist_identity'])
            counts['specialist_completed']+=1
            # Session entry is not a load: Compact decodes before its lazy backend.
            # A canonical success witnesses a load; invalid input does not.
            if original.status=='success':
                counts['specialist_load_attempts']+=1
                counts['specialist_loads']+=1
        result['timings']['specialist']=time.monotonic()-phase
        if original.status=='invalid_image':
            result.update(status='invalid_image',stage='finished',error='invalid_image')
            return finish()
        result['probabilities']=list(original.probabilities)
        result['specialist_identity']=profile['specialist_identity']
        decision=decide(policy,cosines,original.probabilities)
        result['signals'].update({k:v for k,v in decision.items() if k!='status'},m=max(original.probabilities))
        if stop():return finish()
        result.update(status=decision['status'],stage='finished',error=None)
        if decision['status']=='predicted':result['predicted_label']=original.predicted_label
    except Exception:
        # No raw exception or context is persisted; process-control exceptions propagate.
        if result['stage']=='scope':
            counts['image_failed']=counts['image_attempts']-counts['image_completed']
        else:counts['specialist_failed']=counts['specialist_attempts']-counts['specialist_completed']
        result.update(status='failed',error='runtime_failure')
    return finish()


def run_selective_worker(workspace,quota,min_free,legacy_root,job_id):
    """Child stages evidence only; the owning parent publishes after reaping."""
    from pathlib import Path
    from leaflab.storage import Store
    from .records import SelectiveRecords
    records=SelectiveRecords(Store(Path(workspace),quota_bytes=quota,min_free_bytes=min_free))
    token=records.claim(job_id);safe=None
    try:
        saved=records.snapshot(job_id)
        policy=load_admitted_policy(Path(legacy_root))
        if policy is None or policy.to_dict()!=saved['policy']:
            safe='policy_unavailable'
        else:
            data=records.read_image(saved['image']['image_id'])
            records.set_phase(job_id,token,'processing')
            from leaflab.assistant.retrieval import RetrievalSession
            from leaflab.inference.session import PredictionSession
            result=check_image(data,policy=policy,legacy_root=Path(legacy_root),
                scope_factory=RetrievalSession,specialist_factory=PredictionSession,
                cancelled=lambda:records.get(job_id)['phase']=='stopping')
            records.stage_result(job_id,token,result)
    except Exception:
        safe='runtime_failure'
    data=result=None
    if safe is not None:records.stage_error(job_id,token,safe)
