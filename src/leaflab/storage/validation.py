"""Validate data-only SQLite snapshots against trusted code-owned schema."""
import json
import re
import sqlite3

from .errors import require, StorageError
from .schema import SCHEMA
from .store import case_fields, identifier, text, LABELS


def strict_json(raw):
    require(type(raw) is str and len(raw.encode()) <= 1024**2, 'JSON record is too large.', 'invalid_backup')
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON key.', 'invalid_backup')
            result[key] = value
        return result
    def nonfinite(value):
        raise StorageError('Non-finite JSON value.', 'invalid_backup')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def sha(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), 'Invalid content identity.', 'invalid_backup')
    return value


def schema_rows(connection):
    return {r['name']: tuple(r) for r in connection.execute(
        'SELECT name,type,tbl_name,sql FROM sqlite_master ORDER BY name')}


def validate_database(connection):
    """No SQL from the file is executed; only fixed SELECTs after exact schema match."""
    actual = schema_rows(connection)
    memory = sqlite3.connect(':memory:')
    memory.row_factory = sqlite3.Row
    try:
        memory.executescript(SCHEMA)
        required = schema_rows(memory)
        require(all(actual.get(name) == row for name, row in required.items()),
                'Backup storage schema does not match this application.', 'invalid_backup')
        if 'jobs' in actual:
            try:
                from leaflab.app.schema import TABLES, INDEXES
            except ImportError as exc:
                raise StorageError('Job schema is unavailable for this backup.', 'invalid_backup') from exc
            for sql in (*TABLES.values(), *INDEXES.values()):
                memory.execute(sql)
        if 'evidence_runs' in actual:
            from leaflab.evidence.persistence import TABLES as EVIDENCE_TABLES
            for sql in EVIDENCE_TABLES.values():
                memory.execute(sql)
        if 'robust_runs' in actual:
            from leaflab.evidence.robustness_store import TABLES as ROBUST_TABLES
            for sql in ROBUST_TABLES.values():
                memory.execute(sql)
        if 'assistant_jobs' in actual:
            from leaflab.assistant.records import TABLES as ASSISTANT_TABLES
            for sql in ASSISTANT_TABLES.values():
                memory.execute(sql)
        if 'curation_jobs' in actual:
            from leaflab.curation.records import TABLES as CURATION_TABLES
            for sql in CURATION_TABLES.values():
                memory.execute(sql)
        if 'inspector_reports' in actual:
            from leaflab.inspector.records import TABLES as INSPECTOR_TABLES
            for sql in INSPECTOR_TABLES.values():
                memory.execute(sql)
        if 'bench_batches' in actual:
            from leaflab.testbench.schema import TABLES as BENCH_TABLES
            for sql in BENCH_TABLES.values():
                memory.execute(sql)
        if any(name.startswith('description_') for name in actual):
            from leaflab.descriptions.records import TABLES as DESCRIPTION_TABLES
            for sql in DESCRIPTION_TABLES.values():
                memory.execute(sql)
        if any(name.startswith('selective_') for name in actual):
            from leaflab.selective.records import TABLES as SELECTIVE_TABLES
            for sql in SELECTIVE_TABLES.values():memory.execute(sql)
        require(actual == schema_rows(memory),
                'Unexpected tables, indexes, views or triggers in backup.', 'invalid_backup')
    finally:
        memory.close()
    require(connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            and not connection.execute('PRAGMA foreign_key_check').fetchall(),
            'Backup database integrity check failed.', 'invalid_backup')
    cases = {}
    for row in connection.execute('SELECT * FROM cases'):
        identifier(row['id'])
        case_fields({key: row[key] for key in ('title','plant','plot','observed_on')})
        require(row['trashed'] in (0,1), 'Invalid trash state.', 'invalid_backup')
        cases[row['id']] = row
    images, required_files = {}, {}
    for row in connection.execute('SELECT * FROM images'):
        identifier(row['id']); sha(row['sha256'])
        require(row['case_id'] in cases and row['retained_original'] in (0,1)
                and row['media_type'] in ('image/jpeg','image/png','image/webp')
                and type(row['width']) is int and type(row['height']) is int
                and row['width'] > 0 and row['height'] > 0 and row['width']*row['height'] <= 20_000_000,
                'Invalid image metadata.', 'invalid_backup')
        if row['retained_original']:
            sha(row['preview_sha256'])
            required_files['blobs/'+row['sha256']+'.bin'] = row['sha256']
            required_files['previews/'+row['preview_sha256']+'.jpg'] = row['preview_sha256']
        else:
            require(row['preview_sha256'] is None, 'Metadata-only image contains retained media.', 'invalid_backup')
        images[row['id']] = row
    for row in connection.execute('SELECT * FROM observations'):
        identifier(row['id']); text(row['note'],8192,False); text(row['author'],200,False)
        require(row['case_id'] in cases and row['uncertain'] in (0,1)
                and (row['suggested_label'] is None or row['suggested_label'] in LABELS),
                'Invalid human observation.', 'invalid_backup')
    if 'jobs' in actual:
        validate_jobs(connection, cases, images)
    if 'evidence_runs' in actual:
        from leaflab.evidence.persistence import validate_evidence
        validate_evidence(connection)
    if 'robust_runs' in actual:
        from leaflab.evidence.robustness_store import validate_robustness
        validate_robustness(connection)
    if 'assistant_jobs' in actual:
        from leaflab.assistant.records import validate_assistant
        validate_assistant(connection)
    if 'curation_jobs' in actual:
        from leaflab.curation.records import validate_curation
        validate_curation(connection)
    if 'inspector_reports' in actual:
        from leaflab.inspector.records import validate_inspector
        validate_inspector(connection)
    if 'bench_batches' in actual:
        from leaflab.testbench.records import validate_testbench
        required_files.update(validate_testbench(connection))
    if 'description_jobs' in actual:
        from leaflab.descriptions.records import validate_descriptions
        required_files.update(validate_descriptions(connection))
    if 'selective_runs' in actual:
        from leaflab.selective.records import validate_selective
        validate_selective(connection)
    return required_files


def validate_jobs(connection, cases, images):
    from leaflab.app.schema import MODELS, JOB_STATES
    from leaflab.inference.contracts import PredictionResult, canonical
    jobs, items = {}, {}
    for row in connection.execute('SELECT * FROM jobs'):
        identifier(row['id'])
        require(type(row['command_id']) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}',row['command_id'])
                and row['case_id'] in cases and row['status'] in JOB_STATES
                and row['phase'] in ('queued','loading','processing','finished')
                and row['cancel_requested'] in (0,1) and type(row['reserved_bytes']) is int
                and 0 <= row['reserved_bytes'] <= 400*1024**2, 'Invalid saved job.', 'invalid_backup')
        request = strict_json(row['request_json'])
        require(type(request) is dict and set(request) == {'case_id','image_ids','models'}
                and request['case_id'] == row['case_id'] and type(request['models']) is list
                and request['models'] in ([MODELS[0]],[MODELS[1]],list(MODELS))
                and type(request['image_ids']) is list and 1 <= len(request['image_ids']) <= 200
                and all(type(key) is str and key in images and images[key]['case_id'] == row['case_id']
                        and images[key]['retained_original'] for key in request['image_ids'])
                and len(set(request['image_ids'])) == len(request['image_ids']),
                'Saved job request is not an admitted application command.', 'invalid_backup')
        jobs[row['id']] = (row, request)
    for row in connection.execute('SELECT * FROM job_items'):
        identifier(row['id']); sha(row['image_sha256'])
        require(row['job_id'] in jobs and row['image_id'] in images and row['model'] in MODELS
                and row['image_sha256'] == images[row['image_id']]['sha256']
                and row['status'] in ('pending','running','completed','failed','interrupted','cancelled')
                and type(row['position']) is int and row['position'] >= 0
                and type(row['attempt']) is int and row['attempt'] >= 0,
                'Invalid saved job item.', 'invalid_backup')
        items[row['id']] = row
    for job_id, (_, request) in jobs.items():
        expected = [(image, model) for model in request['models'] for image in request['image_ids']]
        actual = sorted((row for row in items.values() if row['job_id'] == job_id), key=lambda row: row['position'])
        require([(row['image_id'],row['model']) for row in actual] == expected
                and [row['position'] for row in actual] == list(range(len(expected))),
                'Saved job workload does not match its request.', 'invalid_backup')
    results = {}
    for row in connection.execute('SELECT * FROM analysis_runs'):
        identifier(row['id'])
        require(row['job_id'] in jobs and row['case_id'] == jobs[row['job_id']][0]['case_id']
                and row['image_id'] in images and images[row['image_id']]['case_id'] == row['case_id']
                and type(row['attempt']) is int and row['attempt'] > 0,
                'Invalid result association.', 'invalid_backup')
        result = strict_json(row['result_json'])
        require(type(result) is dict and set(result) == {'schema_version','model','image_sha256','status','labels',
                'probabilities','predicted_label','identity','error'}, 'Invalid saved result.', 'invalid_backup')
        try:
            checked = PredictionResult(result['model'], result['image_sha256'], result['status'],
                tuple(result['probabilities']) if type(result['probabilities']) is list else None,
                result['predicted_label'], canonical(result['identity']) if result['identity'] is not None else None,
                result['error'])
        except (ValueError, TypeError, RuntimeError) as exc:
            raise StorageError('Invalid saved prediction.', 'invalid_backup') from exc
        require(checked.to_dict() == result and result['image_sha256'] == images[row['image_id']]['sha256'],
                'Saved prediction identity differs.', 'invalid_backup')
        results[row['id']] = (row,result)
    referenced = set()
    for item in items.values():
        if item['result_id'] is not None:
            require(item['result_id'] in results, 'Missing committed result.', 'invalid_backup')
            row, result = results[item['result_id']]
            require(item['status'] == 'completed' and row['job_id'] == item['job_id']
                    and row['image_id'] == item['image_id'] and row['attempt'] == item['attempt']
                    and result['model'] == item['model'], 'Conflicting committed result.', 'invalid_backup')
            referenced.add(item['result_id'])
        else:
            require(item['status'] != 'completed', 'Completed item lacks result.', 'invalid_backup')
    require(referenced == set(results), 'Orphan committed results.', 'invalid_backup')
    for row in connection.execute('SELECT * FROM job_attempts'):
        require(row['item_id'] in items and type(row['attempt']) is int
                and 1 <= row['attempt'] <= items[row['item_id']]['attempt']
                and row['status'] in ('running','completed','failed','interrupted','cancelled'),
                'Invalid saved attempt.', 'invalid_backup')
    for row in connection.execute('SELECT * FROM app_backups'):
        identifier(row['id']); sha(row['sha256'])
        require(type(row['filename']) is str and re.fullmatch(r'[A-Za-z0-9_-]+\.zip',row['filename']),
                'Unsafe saved backup filename.', 'invalid_backup')
