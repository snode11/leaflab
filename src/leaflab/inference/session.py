"""Single serial CPU session around unchanged compact/DINO byte adapters."""
import importlib
import json
import platform
import threading

from .contracts import (ConfigurationError, BackendError, OutputError, canonical,
    bounded_bytes, validate_model, invalid_result, success_result)
from leaflab.models.legacy import LegacyScope, DECODERS, backend_identity

_ACTIVE = threading.Lock()


class PredictionSession:
    """Use as a context manager on one thread; no overlapping process-global settings."""
    def __init__(self,model,*,legacy_root):
        validate_model(model)
        self.model=model
        self._scope=LegacyScope(legacy_root)
        self._entered=False
        self._used=False
        self._owner=None
        self._torch=None
        self._previous_threads=None
        self._backend=None
        self._identity=None

    def __enter__(self):
        if self._used or not _ACTIVE.acquire(blocking=False):
            raise ConfigurationError('One fresh serial prediction session per process required.')
        try:
            self._scope.__enter__()
        except BaseException:
            _ACTIVE.release()
            raise
        self._used=self._entered=True
        self._owner=threading.get_ident()
        return self

    def _check(self):
        if not self._entered or self._owner!=threading.get_ident():
            raise ConfigurationError('Use an active prediction session on its owning thread.')

    def close(self):
        if not self._entered:return
        self._check()
        try:
            if self._torch is not None and self._previous_threads is not None:
                self._torch.set_num_threads(self._previous_threads)
        finally:
            self._backend=None
            self._scope.__exit__()
            self._entered=False
            _ACTIVE.release()

    def __exit__(self,*args):
        self.close()

    def predict(self,data):
        self._check()
        try:
            return self._predict(data)
        except BaseException:
            self.close()
            raise

    def _predict(self,data):
        if not bounded_bytes(data):return invalid_result(self.model,data)
        try:
            original=self._scope.backends()
        except ConfigurationError:raise
        except Exception:
            raise ConfigurationError('Legacy prediction interface unavailable.') from None
        try:
            original.decode_input(self.model,data)
        except ValueError:
            return invalid_result(self.model,data)
        except Exception:
            raise BackendError('Legacy decoder runtime failed.') from None
        self._scope.check()
        if self._backend is None:
            try:
                self._torch=importlib.import_module('torch')
                self._previous_threads=self._torch.get_num_threads()
                self._torch.set_num_threads(2)
                self._backend=original.create_backend(self.model,self._scope.root)
            except Exception:
                raise BackendError('Pinned backend could not be loaded.') from None
            self._identity=backend_identity(self.model,self._backend)
        if backend_identity(self.model,self._backend)!=self._identity:
            raise OutputError('Loaded backend identity changed.')
        try:
            output=self._backend.predict_bytes(data)
        except Exception:
            raise BackendError('Pinned backend prediction failed.') from None
        if backend_identity(self.model,self._backend)!=self._identity:
            raise OutputError('Loaded backend identity changed.')
        loaded=json.loads(self._identity)
        if type(output) is dict and any(canonical(output[k])!=canonical(v)
                for k,v in loaded.items() if k in output):
            raise OutputError('Returned lineage contradicts the loaded backend.')
        identity=dict(model=self.model,backend=json.loads(self._identity),
            decoder=DECODERS[self.model],producer=self._scope.producer(),
            legacy_origin=str(self._scope.root),score_semantics='uncalibrated_closed_set',
            runtime=dict(python=platform.python_version(),torch=str(self._torch.__version__),
                         device='cpu',dtype='float32',threads=2))
        return success_result(self.model,data,output,identity)
