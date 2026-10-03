"""One worker, serial model sessions, durable per-view publication; no retry."""
import hashlib
import time

from .contracts import VIEW_IDS, canonical, validate_binding
from .transforms import prepare_original, prepare_views


def run_specialists(records, run_id, *, read_image, legacy_root, session_factory=None):
    if session_factory is None:
        from leaflab.inference import PredictionSession
        session_factory = PredictionSession
    token = records.claim(run_id)
    snapshot = records.snapshot(run_id)
    request, images = snapshot['request'], snapshot['run']['images']
    prepared = {}
    preparation_started=time.monotonic()
    records.set_phase(run_id, token, 'preparing')
    for image in images:
        if records.is_cancel_requested(run_id, token): return
        try:
            data = read_image(image['image_id'])
            if hashlib.sha256(data).hexdigest() != image['original_sha256']:
                raise ValueError('Changed original.')
            prepared[image['image_id']] = prepare_views(data)
        except Exception:
            prepared[image['image_id']] = None
    records.record_timing(run_id,token,'preparation',time.monotonic()-preparation_started)
    for model in request['models']:
        if records.is_cancel_requested(run_id, token): return
        records.set_phase(run_id, token, 'loading')
        session = None
        model_identity = None
        setup_started=time.monotonic()
        try:
            session = session_factory(model['model_id'], legacy_root=legacy_root)
            session.__enter__()
        except Exception:
            session = None
        records.record_timing(run_id,token,model['model_id']+'_setup',time.monotonic()-setup_started)
        try:
            for image in images:
                views = prepared[image['image_id']]
                for position, view_id in enumerate(VIEW_IDS):
                    if records.is_cancel_requested(run_id, token): return
                    key = (image['image_id'], model['model_id'], view_id)
                    records.set_phase(run_id, token, 'predicting')
                    records.begin_step(run_id, token, key)
                    started = time.monotonic()
                    step = dict(image_id=key[0], model_id=key[1], view_id=key[2], status='failed',
                                prediction=None, view=views[position]['view'] if views else None,
                                error='preparation_failed' if views is None else 'model_unavailable',
                                elapsed_seconds=0.)
                    if views is not None and session is not None:
                        try:
                            prediction = session.predict(views[position]['data']).to_dict()
                            step.update(prediction=prediction,
                                status='valid' if prediction['status'] == 'success' else 'failed',
                                error=None if prediction['status'] == 'success' else 'invalid_image')
                            validate_binding(step, request, images)
                            # Invalid-image results legitimately carry no model identity.
                            # They neither establish nor replace successful-session identity.
                            if prediction['status'] == 'success':
                                identity = canonical(prediction['identity'])
                                if model_identity is not None and identity != model_identity:
                                    raise ValueError('Changed model identity.')
                                model_identity = identity
                        except Exception:
                            step.update(prediction=None, status='failed', error='prediction_failed')
                    step['elapsed_seconds'] = min(300., time.monotonic() - started)
                    records.append_step(run_id, token, key, step)
        finally:
            if session is not None:
                session.__exit__(None, None, None)
    records.set_phase(run_id, token, 'finalizing')


def run_qwen(records, run_id, *, read_image, legacy_root, classifier=None):
    from .qwen import ClassifierError
    if classifier is None:
        from .qwen import classify_image
        classifier=classify_image
    token=records.claim(run_id)
    snapshot=records.snapshot(run_id)
    image=snapshot['run']['images'][0]
    key=(image['image_id'],'qwen','original')
    if records.is_cancel_requested(run_id,token):return
    records.set_phase(run_id,token,'preparing')
    records.begin_step(run_id,token,key)
    started=time.monotonic()
    step=dict(image_id=key[0],model_id='qwen',view_id='original',status='failed',prediction=None,
              view=None,error='prediction_failed',elapsed_seconds=0.)
    try:
        data=read_image(key[0])
        if hashlib.sha256(data).hexdigest()!=image['original_sha256']:
            raise ValueError('Changed original.')
        step['view']=prepare_original(data)['view']
        records.set_phase(run_id,token,'loading')
        result=classifier(data,legacy_root=legacy_root)
        step.update(prediction=result,status='valid' if result['parse_status']=='valid' else 'failed',
                    error=result['error'])
        validate_binding(step,snapshot['request'],snapshot['run']['images'])
    except ClassifierError as exc:
        step.update(prediction=None,status='failed',error=exc.code)
    except Exception:
        step.update(prediction=None,status='failed',error='prediction_failed')
    step['elapsed_seconds']=min(300.,time.monotonic()-started)
    if records.is_cancel_requested(run_id,token):return
    records.append_step(run_id,token,key,step)
    records.set_phase(run_id,token,'finalizing')


def reconstruct_view(records, image, view):
    """Export pixels stripped of metadata; original file bytes remain private."""
    import io
    from PIL import Image
    from leaflab.evidence.robustness import _decode_preview
    data = records.read_original(image['image_id'])
    item = (prepare_original(data) if view['view_id']=='original' else
            next(v for v in prepare_views(data) if v['view']['view_id'] == view['view_id']))
    if canonical(item['view']) != canonical(view):
        raise ValueError('View cannot be reproduced.')
    pixels = _decode_preview(item['data'])
    pixels = Image.frombytes('RGB', pixels.size, pixels.tobytes())
    stream = io.BytesIO()
    pixels.save(stream, format='PNG')
    return stream.getvalue(), item['view']
