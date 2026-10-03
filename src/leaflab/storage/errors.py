"""Stable messages safe to expose through the local HTTP boundary."""
from functools import wraps
import sqlite3


class StorageError(RuntimeError):
    def __init__(self, message='Local storage operation failed.', code='storage_error'):
        super().__init__(message)
        self.code = code


def require(condition, message, code='invalid_request'):
    if not condition:
        raise StorageError(message, code)


def sanitized(function):
    @wraps(function)
    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except StorageError:
            raise
        except (OSError, sqlite3.Error, ValueError, TypeError, UnicodeError) as exc:
            raise StorageError() from exc
    return call
