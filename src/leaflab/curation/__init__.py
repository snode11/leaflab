"""Pure, offline image-collection selection; no encoder or image imports."""
from .contracts import CurationError
from .selection import build_pool, select_collection

__all__ = ['CurationError', 'build_pool', 'select_collection']
