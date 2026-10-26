"""Same-descriptor byte checks with injected fixture state/model only."""
from dataclasses import dataclass
import io
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from .local_inputs import KIND, verified_fixture, FixtureReceipt


@dataclass(frozen=True)
class LoadedFixtureState:
    receipt: FixtureReceipt
    model: object
    schema_keys: tuple
    evidence_kind: str = KIND


def _callback(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception:
        raise ReliabilityError('fixture checkpoint callback failed') from None


def load_checkpoint_fixture(path, receipt, spec, *, read_state, model_factory):
    if (type(spec) is not n.ProfileSpec or type(receipt) is not FixtureReceipt
            or spec.checkpoint_sha256 != receipt.sha256
            or spec.checkpoint_record_id != receipt.fixture_id):
        raise ReliabilityError('fixture checkpoint binding mismatch')
    if not callable(read_state) or not callable(model_factory):
        raise ReliabilityError('native loader unavailable; fixture callbacks required')
    import numpy as np
    try:
        with verified_fixture(path, receipt) as value:
            state = _callback(read_state, io.BytesIO(value.payload), map_location='cpu', weights_only=True)
            model = _callback(model_factory, backbone='wide_resnet50_2', weights=None)
            expected = _callback(lambda: model.state_dict())
            if type(state) is not dict or not state or type(expected) is not dict or set(state) != set(expected):
                raise ReliabilityError('fixture state keys mismatch')
            copied = {}
            for key, array in state.items():
                target = expected[key]
                if (type(key) is not str or type(array) is not np.ndarray or type(target) is not np.ndarray
                        or array.dtype.kind not in 'fi' or array.shape != target.shape
                        or not np.isfinite(array).all()):
                    raise ReliabilityError('fixture state shape/type mismatch')
                copied[key] = array.copy()
            _callback(lambda: model.load_state_dict(copied, strict=True))
            result = LoadedFixtureState(receipt, model, tuple(sorted(copied)))
        return result
    except ReliabilityError:
        raise
    except Exception:
        raise ReliabilityError('fixture checkpoint load failed') from None
