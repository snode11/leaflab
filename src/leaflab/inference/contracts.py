"""Immutable prediction records. Scores are retained, never calibrated or rewritten."""
from dataclasses import dataclass, field
import hashlib
import json
import math
import re

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
MAX_BYTES = 8 * 2**20


class PredictionError(RuntimeError):
    """Fatal prediction/configuration failure, not malformed image evidence."""


class ConfigurationError(PredictionError):
    pass


class BackendError(PredictionError):
    pass


class OutputError(PredictionError):
    pass


def validate_model(model):
    if type(model) is not str or model not in ('compact', 'dino'):
        raise ConfigurationError('Select exactly compact or dino; no fallback.')


def bounded_bytes(data):
    return type(data) is bytes and 0 < len(data) <= MAX_BYTES


def canonical(value):
    """Copy JSON-only identity; reject coercion of non-string mapping keys."""
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise OutputError('String identity keys required.')
        for v in value.values():canonical(v)
    elif type(value) is list:
        for v in value:canonical(v)
    elif type(value) not in (str, int, float, bool, type(None)):
        raise OutputError('JSON identity values required.')
    try:
        return json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=True, separators=(',', ':'))
    except (ValueError, TypeError):
        raise OutputError('Finite JSON identity required.') from None


@dataclass(frozen=True)
class PredictionResult:
    model: str
    image_sha256: str | None
    status: str
    probabilities: tuple | None = None
    predicted_label: str | None = None
    identity_json: str | None = None
    error: str | None = None
    schema_version: int = field(default=1, init=False)
    labels: tuple = field(default=LABELS, init=False)

    def __post_init__(self):
        validate_model(self.model)
        if self.image_sha256 is not None and (type(self.image_sha256) is not str
                or re.fullmatch('[0-9a-f]{64}',self.image_sha256) is None):
            raise OutputError('Image SHA256 required.')
        if self.status == 'invalid_image':
            if (self.probabilities, self.predicted_label, self.identity_json, self.error) != (None,None,None,'invalid_image'):
                raise OutputError('Invalid image cannot contain a prediction.')
            return
        scores=self.probabilities
        if (self.status != 'success' or self.image_sha256 is None or self.error is not None
                or type(scores) is not tuple or len(scores)!=3
                or any(type(p) not in (float,int) or not math.isfinite(p) or not 0<=p<=1 for p in scores)
                or abs(sum(scores)-1)>1e-5
                or self.predicted_label!=LABELS[max(range(3),key=scores.__getitem__)]):
            raise OutputError('Exact ordered finite normalized prediction required.')
        try:
            identity=json.loads(self.identity_json)
        except (TypeError,ValueError):
            raise OutputError('Canonical detached identity required.') from None
        if type(identity) is not dict or identity.get('model')!=self.model or canonical(identity)!=self.identity_json:
            raise OutputError('Canonical matching model identity required.')

    def to_dict(self):
        return dict(schema_version=1,model=self.model,image_sha256=self.image_sha256,
            status=self.status,labels=list(self.labels),
            probabilities=list(self.probabilities) if self.probabilities is not None else None,
            predicted_label=self.predicted_label,error=self.error,
            identity=json.loads(self.identity_json) if self.identity_json is not None else None)


def success_result(model,data,output,identity):
    if not bounded_bytes(data):raise OutputError('Successful result requires bounded bytes.')
    if (type(output) is not dict or type(output.get('labels')) is not list
            or output['labels']!=list(LABELS) or type(output.get('probabilities')) is not list):
        raise OutputError('Exact label/score lists required.')
    return PredictionResult(model,hashlib.sha256(data).hexdigest(),'success',
        tuple(output['probabilities']),output.get('predicted_label'),canonical(identity))


def invalid_result(model,data):
    sha=hashlib.sha256(data).hexdigest() if bounded_bytes(data) else None
    return PredictionResult(model,sha,'invalid_image',error='invalid_image')
