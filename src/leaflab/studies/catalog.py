"""Small, source-bound research history, never a pooled leaderboard or predictor.

The authored catalog preserves report precision and interpretation. Exact source
bytes are verified on every read; missing or changed evidence has no fallback.
The original three-study register and its full exports remain independent.
"""
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes
from .completed import closed, text, digest, integer, number, relative, strict_json, cell, require

SCHEMA = 'leaflab_research_catalog_v1'
SOURCE_PATH = 'catalog/research-studies.json'
MAX_CATALOG_BYTES = 512 * 1024
MAX_REPORT_BYTES = 1024**2
MAX_REPORT_TOTAL_BYTES = 8 * 1024**2
STATUSES = {'completed_positive', 'completed_negative', 'completed_mixed',
            'completed_descriptive', 'failed_attempt', 'resolved'}
LINKS = {'tomato_case': 'tomato', 'flowers_fixed': 'flowers', 'flowers_adaptive': 'flowers'}


class ResearchCatalogError(ValueError):
    def __init__(self, message='Research history is unavailable. Saved scientific evidence is unchanged.', status=503):
        super().__init__(message)
        self.status = status


def identifier(value):
    text(value)
    require(re.fullmatch(r'[a-z][a-z0-9_]{0,79}', value) is not None)


def validate_catalog(value):
    closed(value, 'schema title scope live_inference pooled_leaderboard studies')
    require(value['schema'] == SCHEMA and value['live_inference'] is False
            and value['pooled_leaderboard'] is False)
    text(value['title']); text(value['scope'])
    require(type(value['studies']) is list and 0 < len(value['studies']) <= 100)
    seen = set()
    pins = {}
    for study in value['studies']:
        closed(study, 'id title task date stage status population claim limitations metrics sources linked_study_id')
        identifier(study['id']); require(study['id'] not in seen); seen.add(study['id'])
        for key in ('title', 'stage', 'population', 'claim'): text(study[key])
        require(study['task'] in ('tomato', 'flowers', 'historical') and study['status'] in STATUSES)
        text(study['date']); require(date.fromisoformat(study['date']).isoformat() == study['date'])
        link = study['linked_study_id']
        require(link is None or (link in LINKS and LINKS[link] == study['task']))
        require(type(study['limitations']) is list and 0 < len(study['limitations']) <= 20)
        for limitation in study['limitations']: text(limitation)
        sources = study['sources']
        require(type(sources) is list and 0 <= len(sources) <= 8)
        source_ids = set()
        for source in sources:
            require(type(source) is dict and set(source) in ({'id', 'path'}, {'id', 'path', 'bytes', 'sha256'}))
            identifier(source['id']); require(source['id'] not in source_ids); source_ids.add(source['id'])
            relative(source['path'])
            require(PurePosixPath(source['path']).suffix in ('.md', '.json', '.csv'))
            if 'bytes' in source:
                integer(source['bytes'], 1, MAX_REPORT_BYTES); digest(source['sha256'])
                pin = (source['bytes'], source['sha256'])
                require(source['path'] not in pins or pins[source['path']] == pin)
                pins[source['path']] = pin
        require(type(study['metrics']) is list and len(study['metrics']) <= 200)
        metric_ids = set()
        for metric in study['metrics']:
            closed(metric, 'id label value unit arm split population source_id locator')
            identifier(metric['id']); require(metric['id'] not in metric_ids); metric_ids.add(metric['id'])
            for key in ('label', 'arm', 'split', 'population', 'locator'): text(metric[key])
            identifier(metric['source_id'])
            if source_ids:
                require(metric['source_id'] in source_ids)
            require(metric['unit'] in ('%', 'percentage_points', 'count', 'ms', 'seconds'))
            number(metric['value'])
            if metric['unit'] == '%': number(metric['value'], 0, 100)
            elif metric['unit'] == 'percentage_points': number(metric['value'], -100, 100)
            elif metric['unit'] == 'count': integer(metric['value'])
            else: number(metric['value'], 0)
    require(sum(size for size, _ in pins.values()) <= MAX_REPORT_TOTAL_BYTES)
    return value, pins


CSV_COLUMNS = ('row_type', 'study_id', 'title', 'task', 'date', 'stage', 'status',
    'study_population', 'claim', 'limitations', 'linked_study_id', 'metric_id', 'metric',
    'value', 'unit', 'arm', 'split', 'population', 'source_id', 'source_path',
    'source_bytes', 'source_sha256', 'locator', 'catalog_sha256')


def csv_projection(value):
    """Full catalog projection: retain studies with no numeric summary as well."""
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, CSV_COLUMNS, quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for study in value['studies']:
        context = {key: study[key] for key in ('title', 'task', 'date', 'stage', 'status', 'claim',
                                               'limitations', 'linked_study_id')}
        context.update(study_id=study['id'], study_population=study['population'],
                       catalog_sha256=value['source']['sha256'])

        def emit(**values):
            row = dict(context, **values)
            writer.writerow({key: cell(row.get(key)) for key in CSV_COLUMNS})

        emit(row_type='study')
        sources = {source['id']: source for source in study['sources']}
        for source in sources.values():
            emit(row_type='source', source_id=source['id'], source_path=source['path'],
                 source_bytes=source.get('bytes'), source_sha256=source.get('sha256'))
        for metric in study['metrics']:
            source = sources.get(metric['source_id'])
            emit(row_type='metric', metric_id=metric['id'], metric=metric['label'],
                 value=metric['value'], unit=metric['unit'], arm=metric['arm'],
                 split=metric['split'], population=metric['population'], locator=metric['locator'],
                 source_id=metric['source_id'],
                 source_path=source['path'] if source else None,
                 source_bytes=source.get('bytes') if source else None,
                 source_sha256=source.get('sha256') if source else None)
    return stream.getvalue().encode('utf-8')


class ResearchCatalogService:
    def __init__(self, root, *, test_pin=None):
        self.root = Path(root).absolute()
        self.expected_sha256 = test_pin
        if self.expected_sha256 is not None:
            digest(self.expected_sha256)
        self.evidence_kind = 'retained' if test_pin is None else 'generated'

    def read(self):
        try:
            raw = read_bytes(self.root/SOURCE_PATH, MAX_CATALOG_BYTES, expected=self.expected_sha256)
            value, pins = validate_catalog(strict_json(raw))
            for path, (size, pin) in pins.items():
                report = read_bytes(self.root/path, MAX_REPORT_BYTES, expected=pin)
                require(len(report) == size)
        except (OSError, ValueError, TypeError, KeyError, StorageError, RecursionError, OverflowError):
            raise ResearchCatalogError() from None
        return dict(value, status='complete', evidence_kind=self.evidence_kind,
            source=dict(path=SOURCE_PATH, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))

    def handle(self, method, path, query, body):
        if method != 'GET': raise ResearchCatalogError('Research history is read-only.', 405)
        if path not in ('/api/research-catalog', '/api/research-catalog/export'):
            raise ResearchCatalogError('Research history route not found.', 404)
        exporting = path.endswith('/export')
        if (body is not None or type(query) is not dict
                or not set(query) <= ({'format'} if exporting else set())):
            raise ResearchCatalogError('Unknown research history request.', 400)
        fmt = query.get('format', 'json')
        if type(fmt) is not str or fmt not in ('json', 'csv'):
            raise ResearchCatalogError('Unknown research history export format.', 400)
        value = self.read()
        if not exporting: return 200, value, 'application/json', {}
        raw = (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
               if fmt == 'json' else csv_projection(value))
        return 200, raw, 'application/json' if fmt == 'json' else 'text/csv; charset=utf-8', {
            'Content-Disposition': f'attachment; filename="leaflab-research-catalog.{fmt}"'}
