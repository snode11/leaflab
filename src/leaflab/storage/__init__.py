"""Local saved-case persistence. Importing the library loads no image or ML runtime."""
from .errors import StorageError
from .store import Store

__all__ = ['Store', 'StorageError']
