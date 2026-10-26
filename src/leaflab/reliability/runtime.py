"""Synthetic-only NumPy inference. No teacher, edited views, labels, torch or app."""
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile
import numpy as np

from .contracts import ReferenceProfile, ReliabilityError, SpecialistOutput, finite
from .features import CONVENTIONS, FeatureTransform

SCHEMA = 'synthetic-reliability-error-path-v1'
WEIGHT_SHAPES = {'body.0.weight': (64, 72), 'body.0.bias': (64,),
                 'body.2.weight': (32, 64), 'body.2.bias': (32,),
                 'error_head.weight': (1, 32), 'error_head.bias': (1,)}


def write_json(path, document):
    """Private no-clobber canonical publication of a small generated artifact."""
    path = Path(path)
    data = (json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    fd, temporary = tempfile.mkstemp(prefix='.reliability-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)  # refuses replacement, including an existing symlink
        os.unlink(temporary)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except OSError:
        raise ReliabilityError('generated artifact publication failed') from None
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def runtime_document(model, transform, profiles, threshold, *, arm):
    """Build the same NumPy path used for synthetic calibration and export."""
    finite(threshold)
    if not 0 <= threshold <= 1 or arm not in ('P', 'C2') or not profiles:
        raise ReliabilityError('invalid synthetic export configuration')
    if any(p.profile_id != key for key, p in profiles.items()):
        raise ReliabilityError('profile registry identity mismatch')
    weights = {}
    state = model.state_dict()
    for key, shape in WEIGHT_SHAPES.items():
        tensor = state[key]
        if tensor.device.type != 'cpu':
            raise ReliabilityError('export requires CPU parameters')
        a = tensor.detach().numpy()
        if a.shape != shape or not np.isfinite(a).all():
            raise ReliabilityError('invalid error-path weights')
        weights[key] = a.tolist()
    return {'schema': SCHEMA, 'synthetic': True, 'feature_conventions': CONVENTIONS,
            'transform': transform.to_dict(), 'profiles': {k: asdict(p) for k, p in profiles.items()},
            'weights': weights, 'threshold': float(threshold), 'arm': arm,
            'training': dict(model.provenance)}


def export_runtime(path, model, transform, profiles, threshold, *, arm):
    write_json(path, runtime_document(model, transform, profiles, threshold, arm=arm))


@dataclass(frozen=True)
class RuntimeResult:
    status: str
    specialist_decision: int | None
    issued_decision: int | None = None
    error_score: float | None = None
    synthetic: bool = True


class SyntheticRuntime:
    """There is deliberately no production registry or admission method."""
    def __init__(self, document=None, status='unavailable'):
        self.status = status
        if document is None:
            return
        if type(document) is not dict or set(document) != {
                'schema', 'synthetic', 'feature_conventions', 'transform', 'profiles',
                'weights', 'threshold', 'arm', 'training'}:
            raise ReliabilityError('invalid synthetic artifact fields')
        if document['schema'] != SCHEMA or document['synthetic'] is not True or document['arm'] not in ('P', 'C2'):
            raise ReliabilityError('non-synthetic or unknown artifact')
        if document['feature_conventions'] != CONVENTIONS:
            raise ReliabilityError('feature convention mismatch')
        finite(document['threshold'])
        if not 0 <= document['threshold'] <= 1:
            raise ReliabilityError('invalid synthetic threshold')
        self.threshold = document['threshold']
        self.transform = FeatureTransform.from_dict(document['transform'])
        self.profiles = {}
        if type(document['profiles']) is not dict or not document['profiles']:
            raise ReliabilityError('missing synthetic profiles')
        for key, fields in document['profiles'].items():
            if type(fields) is not dict or set(fields) != set(ReferenceProfile.__dataclass_fields__):
                raise ReliabilityError('invalid reference profile fields')
            fields = {k: tuple(v) if k in ('bank_groups', 'score_groups', 'normal_scores') else v
                      for k, v in fields.items()}
            p = ReferenceProfile(**fields)
            if key != p.profile_id:
                raise ReliabilityError('profile identity mismatch')
            self.profiles[key] = p
        if type(document['weights']) is not dict or set(document['weights']) != set(WEIGHT_SHAPES):
            raise ReliabilityError('invalid exported error-path fields')
        self.weights = {}
        for key, shape in WEIGHT_SHAPES.items():
            a = np.asarray(document['weights'][key], dtype=np.float64)
            if a.shape != shape or not np.isfinite(a).all():
                raise ReliabilityError('invalid exported error-path dimensions')
            a.setflags(write=False)
            self.weights[key] = a
        provenance = document['training']
        if type(provenance) is not dict or set(provenance) != {'seed', 'best_epoch', 'fit_rows'}:
            raise ReliabilityError('invalid training provenance')
        if any(type(v) is not int for v in provenance.values()) or provenance['seed'] not in (17, 29, 43):
            raise ReliabilityError('invalid training provenance values')
        if not 1 <= provenance['best_epoch'] <= 200 or provenance['fit_rows'] != len(self.transform.fit_ids):
            raise ReliabilityError('training/fitting identity mismatch')
        self.status = 'ready'

    def predict(self, output):
        if type(output) is not SpecialistOutput:
            return RuntimeResult('invalid', None)
        if self.status != 'ready':
            return RuntimeResult(self.status, output.decision)
        if output.profile_id not in self.profiles:
            return RuntimeResult('unavailable', output.decision)
        try:
            x = self.transform.transform((output,), self.profiles)[0]
            w = self.weights
            with np.errstate(over='raise', invalid='raise'):
                x = np.maximum(x @ w['body.0.weight'].T + w['body.0.bias'], 0)
                x = np.maximum(x @ w['body.2.weight'].T + w['body.2.bias'], 0)
                logit = float((x @ w['error_head.weight'].T + w['error_head.bias'])[0])
            finite(logit)
            score = 1 / (1 + math.exp(-max(-709., min(709., logit))))
        except (ReliabilityError, ValueError, FloatingPointError, OverflowError):
            return RuntimeResult('invalid', output.decision)
        accept = score <= self.threshold
        return RuntimeResult('answer' if accept else 'abstain', output.decision,
                             output.decision if accept else None, score)


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReliabilityError('duplicate artifact field')
        result[key] = value
    return result


def load_runtime(path):
    try:
        with Path(path).open('rb') as stream:
            data = stream.read(10 * 1024 * 1024 + 1)
        if len(data) > 10 * 1024 * 1024:
            raise ReliabilityError('synthetic artifact too large')
        return SyntheticRuntime(json.loads(data, object_pairs_hook=_unique_fields))
    except FileNotFoundError:
        return SyntheticRuntime(status='unavailable')
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return SyntheticRuntime(status='invalid')
