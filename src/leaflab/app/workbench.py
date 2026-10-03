"""Authenticated-workbench service: explicit pair attempts, read-only decisions."""
import html
import json
from pathlib import Path

from leaflab.storage.errors import require
from leaflab.storage.exports import MAX_EXPORT, private_free
from .evidence import _fields, _integer


def _run_robustness(workspace, quota, min_free, legacy_root, run_id):
    from leaflab.storage import Store
    from leaflab.evidence.collection import EvidenceCollection
    from leaflab.evidence.robustness_store import RobustnessStore, admit_source
    store = Store(Path(workspace), quota_bytes=quota, min_free_bytes=min_free)
    collection = EvidenceCollection(Path(legacy_root), store)
    records = RobustnessStore(store, collection)
    try:
        run = records.start_run(run_id)
        item, data = admit_source(collection, run['item_id'])
        if item['image_sha256'] != run['input_sha256']:
            records.fail_run(run_id, 'identity_changed'); return
        from leaflab.evidence.robustness import analyze_pair
        result = analyze_pair(data, model=run['model_id'], legacy_root=Path(legacy_root),
                              transform=run['transform'])
        records.finish_run(run_id, result)
    except Exception:
        # No exception message/body/path is persisted or returned. Startup exits
        # before this block are marked interrupted by the parent controller.
        if records.get_run(run_id)['status'] in ('queued', 'running'):
            records.fail_run(run_id, 'runtime_failure')


def export_run(records, run_id, format):
    require(format in ('html', 'json'), 'Choose html or json.')
    run = records.get_run(run_id)
    require(run['status'] in ('completed', 'failed', 'interrupted'), 'Attempt is not finished.')
    item = records.snapshot(run_id)
    value = private_free(dict(schema_version=1,
        notice='Source-training robustness demonstration, not accuracy or a diagnosis. Dataset labels are separate annotations. Scores are uncalibrated.',
        source_scope='source_training_only', dataset_label=item['dataset_label'],
        source=dict(item_id=item['id'], source=item['source'], split=item['split'],
                    provenance=item['provenance']), run=run))
    raw = json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False, indent=2)
    if format == 'html':
        raw = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>LeafLab robustness attempt</title>'
               '<h1>Recorded robustness attempt</h1><p>'+html.escape(value['notice'])+'</p><pre>'+
               html.escape(raw)+'</pre></html>')
    encoded = raw.encode('utf-8')
    require(len(encoded) <= MAX_EXPORT, 'Export exceeds local limit.', 'size_limit')
    return encoded


class WorkbenchService:
    def __init__(self, store, legacy_root, controller, *, collection=None, persistence=None):
        self.store, self.legacy_root, self.controller = store, Path(legacy_root), controller
        self.collection, self.records = collection, persistence
        if persistence is not None: controller.attach_robustness(persistence)

    def _records(self):
        # Decision viewing must work even when local source images are unavailable.
        with self.controller._lock:
            if self.records is None:
                from leaflab.evidence.robustness_store import RobustnessStore
                self.records = RobustnessStore(self.store, self.collection)
                self.controller.attach_robustness(self.records)
        return self.records

    def _source(self):
        with self.controller._lock:
            if self.collection is None:
                from leaflab.evidence.collection import EvidenceCollection
                self.collection = EvidenceCollection(self.legacy_root, self.store)
            self._records().collection = self.collection
        return self.collection

    def handle(self, method, path, query, body):
        if method == 'GET' and path in ('/api/workbench/decision', '/api/workbench/decision/export'):
            from leaflab.evidence.decision import build_decision_evidence, render_decision_report
            if path.endswith('/export'):
                _fields(query, {'dataset', 'format'}, {'dataset'})
                fmt = query.get('format', 'html')
                require(fmt in ('html','json'), 'Invalid export format.')
                result = render_decision_report(build_decision_evidence(self.legacy_root),
                                                 dataset_id=query['dataset'], format=fmt)
                return 200, result, 'text/html; charset=utf-8' if fmt=='html' else 'application/json'
            _fields(query, set())
            return 200, build_decision_evidence(self.legacy_root), 'application/json'
        if method == 'POST' and path in ('/api/workbench/preview', '/api/workbench/runs'):
            _fields(query, set())
            fields = {'item_id', 'transform'} if path.endswith('/preview') else {'command_id','item_id','model_id','transform'}
            _fields(body, fields, fields)
            from leaflab.evidence.robustness import validate_transform, preview_transform
            transform = validate_transform(body['transform'])
            if path.endswith('/preview'):
                from leaflab.evidence.robustness_store import admit_source
                _, data = admit_source(self._source(), body['item_id'])
                return 200, preview_transform(data, transform=transform), 'application/json'
            require(type(body['model_id']) is str and body['model_id'] in ('compact','dino'), 'Invalid model.')
            if self._records().find_command(body['command_id']) is None: self._source()
            return 202, private_free(self.controller.submit_robustness(dict(body, transform=transform))), 'application/json'
        if method == 'GET' and path == '/api/workbench/runs':
            _fields(query, {'item_id','offset','limit'})
            offset = _integer(query.get('offset','0'), 0, 1000000)
            limit = _integer(query.get('limit','50'), 1, 100)
            return 200, private_free(self._records().page_runs(query.get('item_id'), offset=offset, limit=limit)), 'application/json'
        parts = path.strip('/').split('/')
        if method == 'GET' and parts[:3] == ['api','workbench','runs']:
            if len(parts) == 4:
                _fields(query, set())
                return 200, private_free(self._records().get_run(parts[3])), 'application/json'
            if len(parts) == 5 and parts[4] == 'export':
                _fields(query, {'format'})
                fmt = query.get('format','html')
                result = export_run(self._records(), parts[3], fmt)
                return 200, result, 'text/html; charset=utf-8' if fmt=='html' else 'application/json'
        raise ValueError('Unknown workbench route.')
