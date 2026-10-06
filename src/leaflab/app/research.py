"""Authenticated GET-only bridge; no Store, controller or model dependency."""
import json
from pathlib import Path

from .evidence import EvidenceError
from leaflab.research.catalog import DOCUMENTS
from leaflab.research.snapshot import build_research_snapshot, read_research_document


class ResearchService:
    def __init__(self, legacy_root):
        self.root = Path(legacy_root)

    def handle(self, method, path, query, body):
        if method != 'GET':
            raise EvidenceError('Research is read-only.',405)
        if query or body is not None:
            raise EvidenceError('Research request has no parameters.',400)
        if path == '/api/research/snapshot':
            value = build_research_snapshot(self.root)
            raw = json.dumps(value,allow_nan=False,separators=(',',':')).encode()
            if len(raw) > 512*1024:
                raise EvidenceError('Research evidence unavailable.',409)
            return 200,value,'application/json',{}
        prefix = '/api/research/documents/'
        document_id = path[len(prefix):] if path.startswith(prefix) else ''
        if document_id not in DOCUMENTS:
            raise EvidenceError('Research document not found.',404)
        failure = None
        try:
            data,mime,filename = read_research_document(self.root,document_id)
        except FileNotFoundError:
            failure = ('Research document unavailable.',404)
        except (OSError,ValueError,TypeError,KeyError,UnicodeError):
            failure = ('Research document unavailable.',409)
        # Do not retain third-party exception context in the public failure.
        if failure is not None:
            raise EvidenceError(*failure)
        return 200,data,mime,{'Content-Disposition':f'attachment; filename="{filename}"'}
