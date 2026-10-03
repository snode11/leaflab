"""Read-only historical evidence and immutable reports; never enqueues jobs."""
from pathlib import Path

from leaflab.storage import StorageError
from leaflab.storage.errors import require
from leaflab.inspector.records import InspectorRecords
from leaflab.inspector.previews import InspectorPreviews
from .evidence import EvidenceError, _fields


class InspectorService:
    def __init__(self, store, legacy_root, *, evidence=None, records=None, image_root=None):
        self.root = Path(legacy_root)
        self._evidence = evidence
        self.records = records or InspectorRecords(store)
        self.image_root = Path(image_root) if image_root is not None else self.root

    @property
    def evidence(self):
        if self._evidence is None:
            from leaflab.inspector.evidence import PairEvidence
            self._evidence = PairEvidence(self.root)
        return self._evidence

    def preview(self, image_id):
        return InspectorPreviews(self.evidence, self.image_root).get(image_id)

    def handle(self, method, path, query, body):
        parts = path.strip('/').split('/')[2:]
        mime = 'application/json'
        try:
            if method == 'GET' and parts == ['comparison']:
                _fields(query, ())
                return 200, self.evidence.snapshot(), mime
            if method == 'GET' and len(parts) == 2 and parts[0] == 'preview':
                _fields(query, ())
                return 200, self.preview(parts[1]), 'image/jpeg'
            if parts == ['reports']:
                _fields(query, ())
                if method == 'GET':
                    return 200, dict(reports=self.records.list()), mime
                if method == 'POST':
                    _fields(body, ('command_id', 'title', 'view'), ('command_id',))
                    request = dict(title=body.get('title', ''), view=body.get('view'))
                    try:
                        self.records.get_by_command(body['command_id'])
                    except StorageError as exc:
                        if exc.code != 'not_found': raise
                    else:
                        return 201, self.records.save(body['command_id'], None, **request), mime
                    return 201, self.records.save(body['command_id'], self.evidence.snapshot(), **request), mime
            if method == 'GET' and len(parts) == 3 and parts[:2] == ['reports', 'by-command']:
                _fields(query, ())
                return 200, self.records.get_by_command(parts[2]), mime
            if method == 'GET' and len(parts) == 2 and parts[0] == 'reports':
                _fields(query, ())
                return 200, self.records.get(parts[1]), mime
            if method == 'GET' and len(parts) == 3 and parts[0] == 'reports' and parts[2] == 'export':
                _fields(query, ('format', 'include_images'))
                fmt, include = query.get('format', 'html'), query.get('include_images', '0')
                require(fmt in ('html', 'csv', 'json') and include in ('0', '1')
                        and (include == '0' or fmt == 'html'), 'Unsupported report export.')
                report = self.records.get(parts[1]); previews = None
                if include == '1':
                    previews = {}
                    for image_id in report['view']['selected_ids']:
                        try:
                            previews[image_id] = self.preview(image_id)
                        except (StorageError, OSError, ValueError):
                            continue
                from leaflab.inspector.exports import export_report
                data = export_report(report, format=fmt, previews=previews)
                return 200, data, {'html': 'text/html; charset=utf-8', 'csv': 'text/csv; charset=utf-8', 'json': mime}[fmt]
        except StorageError as exc:
            if exc.code == 'not_found':
                raise EvidenceError('Report or preview not found.', 404) from None
            raise
        raise EvidenceError('Not found.', 404)
