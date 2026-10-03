"""Lazy, explicit local prediction interfaces; no model or image operations on import."""
from .contracts import PredictionResult, PredictionError, ConfigurationError, BackendError, OutputError


def __getattr__(name):
    if name == 'PredictionSession':
        from .session import PredictionSession
        return PredictionSession
    raise AttributeError(name)
