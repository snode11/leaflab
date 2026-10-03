"""One in-memory inspection session with immutable, ordered outcomes."""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import math
import threading
import time
import uuid

from .adapter import crop_image, decode_image, image_uri, model_preview


class Session:
    def __init__(self, adapter, reference_bank=None):
        self.adapter = adapter
        self.bank = reference_bank
        self._lock = threading.RLock()
        self._work = threading.Lock()
        self.reset()

    def reset(self):
        with self._lock:
            self._upload_id = None
            self._image = None
            self._sha256 = None
            self._oriented_image = None
            self._group = None
            self._events = []
            self._previews = {}
            self._baseline = None
            self._active = None
            self._attempts = 0
            self._references = []
            self._reference_status = 'unavailable' if self.bank is None else 'not_requested'
        return {'reset': True}

    def upload(self, encoded, *, known_group=None):
        # known_group is supplied only by an authenticated local source resolver,
        # never accepted from a browser upload payload.
        image, digest = decode_image(encoded)
        previews = self.adapter.input_views(image)
        with self._lock:
            self.reset()
            self._upload_id = uuid.uuid4().hex
            self._image, self._sha256, self._group = image, digest, known_group
            self._oriented_image = {'mode': 'RGB', 'width': image.width, 'height': image.height,
                                    'pixel_sha256': hashlib.sha256(image.tobytes()).hexdigest()}
            return {'upload_id': self._upload_id, 'width': image.width, 'height': image.height,
                    'preview': image_uri(image), 'model_previews': previews,
                    'model_preview': previews[0]['image_data_url'] if len(previews) == 1 else None}

    def _check(self, upload_id):
        if self._upload_id is None or upload_id != self._upload_id:
            raise ValueError('Stale upload. Load an image first.')

    def predict_baseline(self, upload_id):
        with self._lock:
            self._check(upload_id)
            if self._baseline is not None:
                return deepcopy(self._baseline)
        return self._predict(upload_id, None, None)

    def predict_focus(self, upload_id, parent_event_id, box):
        return self._predict(upload_id, parent_event_id, box, focus=True)

    def _predict(self, upload_id, parent, box, *, focus=False):
        with self._lock:
            self._check(upload_id)
            if not focus and self._baseline is not None:
                return deepcopy(self._baseline)
            if focus:
                if self._baseline is None or not self._events or parent != self._events[-1]['event_id']:
                    raise ValueError('Stale parent event.')
                if self._attempts >= 2:
                    raise ValueError('Two focus attempts already used; reset to begin a new session.')
            if not self._work.acquire(blocking=False):
                raise ValueError('Busy: one prediction is already running.')
            started = time.monotonic_ns()
            started_at = datetime.now(timezone.utc).isoformat()
            if focus:
                self._attempts += 1
            image, digest, group = self._image.copy(), self._sha256, self._group
            event = {'event_id': uuid.uuid4().hex, 'sequence': len(self._events),
                     'kind': 'focus' if focus else 'baseline', 'parent_event_id': parent,
                     'status': 'pending', 'box': None, 'upload_id': upload_id,
                     'oriented_image': deepcopy(self._oriented_image),
                     'crop_bounds': None, 'crop_pixel_sha256': None,
                     'model_input_pixel_sha256': None,
                     'model_inputs': [],
                     'started_at_utc': started_at, 'duration_ms': None}
            self._events.append(event)
        result, failed = None, False
        references, reference_status = [], self._reference_status
        try:
            actual_image = image
            if focus:
                if (type(box) in (list, tuple) and len(box) == 4
                        and all(type(x) in (int, float) and math.isfinite(x) for x in box)):
                    event['box'] = list(box)
                actual_image = crop_image(image, box)
                left, top, right, bottom = box
                event['crop_bounds'] = [math.floor(left * image.width), math.floor(top * image.height),
                                        math.ceil(right * image.width), math.ceil(bottom * image.height)]
                event['crop_pixel_sha256'] = hashlib.sha256(actual_image.tobytes()).hexdigest()
            previews = self.adapter.input_views(actual_image)
            event['model_inputs'] = [{k: v for k, v in view.items() if k != 'image_data_url'} for view in previews]
            if len(previews) == 1:
                event['model_input_pixel_sha256'] = previews[0]['pixel_sha256']
            result = self.adapter.predict(image, mode='focus' if focus else 'automatic',
                                          focus_box=box if focus else None)
            if not focus and self.bank is not None:
                try:
                    references = self.bank.query(self.adapter.reference_features(image),
                        result['predicted_label'], query_group=group, query_sha256=digest)
                    reference_status = 'ready' if len(references) == 4 else 'incomplete'
                except Exception:
                    reference_status = 'error'
        except Exception:
            failed = True
        except BaseException:
            self._work.release()
            raise
        try:
            with self._lock:
                if self._upload_id != upload_id:
                    raise ValueError('Stale completion discarded.')
                event['duration_ms'] = (time.monotonic_ns() - started) / 1_000_000
                if failed:
                    event.update(status='failed', error='Prediction failed; check the image or crop and retry.')
                else:
                    event.update(status='complete', result=result)
                    self._previews[event['event_id']] = previews
                    if focus:
                        event['disagreement'] = result['predicted_label'] != self._baseline['result']['predicted_label']
                    else:
                        self._baseline = event
                        self._references, self._reference_status = references, reference_status
                    self._active = event['event_id']
                response = deepcopy(event)
        finally:
            self._work.release()
        if failed:
            raise ValueError('Prediction failed; check the image or crop and retry.')
        return response

    def undo(self, upload_id):
        with self._lock:
            self._check(upload_id)
            if self._work.locked():
                raise ValueError('Busy: wait or reset.')
            if self._baseline is None:
                raise ValueError('Analyze an image first.')
            started = time.monotonic_ns()
            event = {'event_id': uuid.uuid4().hex, 'sequence': len(self._events), 'kind': 'undo',
                     'status': 'complete', 'parent_event_id': self._events[-1]['event_id'],
                     'target_event_id': self._baseline['event_id'],
                     'started_at_utc': datetime.now(timezone.utc).isoformat()}
            self._events.append(event)
            self._active = self._baseline['event_id']
            event['duration_ms'] = (time.monotonic_ns() - started) / 1_000_000
            return deepcopy(event)

    def preview(self, event_id):
        return self.previews(event_id)[0]['image_data_url']

    def previews(self, event_id):
        with self._lock:
            event = next((e for e in self._events if e['event_id'] == event_id), None)
            if not event or event['status'] != 'complete' or event['kind'] not in ('baseline', 'focus'):
                raise ValueError('No completed input preview.')
            return deepcopy(self._previews[event_id])

    def export_record(self):
        with self._lock:
            return deepcopy({'schema_version': 1, 'upload_id': self._upload_id,
                'input_sha256': self._sha256, 'model': self.adapter.describe(),
                'oriented_image': self._oriented_image,
                'pixel_hash_encoding': 'SHA-256 of row-major uint8 RGB bytes; per-view dimensions recorded separately; normalized tensor hashes declare their encoding',
                'user_assisted': bool(self._references or self._attempts),
                'not_an_automatic_benchmark_result': bool(self._references or self._attempts),
                'input_transform': str(self.adapter.describe()['preprocess_identity']),
                'crop_transform': 'normalized original coordinates; floor left/top; ceil right/bottom; no fusion',
                'baseline': self._baseline, 'events': self._events,
                'active_event_id': self._active, 'focus_attempts': self._attempts,
                'references': self._references, 'reference_status': self._reference_status,
                'reference_identity': self.bank.identity if self.bank else None,
                'claims': 'Uncalibrated three-class research scores. Focus is human-assisted; references are illustrative.'})
