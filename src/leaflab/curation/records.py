"""Data-only curation jobs, complete feature bundles and immutable revisions."""
import copy
from collections import OrderedDict
import json
import re
import threading
import uuid

from leaflab.assistant.records import _json, _parse, _digest, _members, _collection_id
from leaflab.storage.errors import require, sanitized
from leaflab.storage.store import identifier, text, now, DB_MARGIN
from .contracts import encoder_identity, vector, identities, validate_pool, sha256
from .selection import build_pool, select_collection

MAX_INDEX = 96 * 1024**2
MAX_RESULT = 16 * 1024**2
MAX_DERIVED = 256 * 1024**2
MAX_VALIDATION_CACHE_ENTRIES = 4
MAX_VALIDATION_CACHE_BYTES = 192 * 1024**2
RESERVATION = 128 * 1024**2
MAX_TOTAL = 12001
STATES = ('queued', 'running', 'completed', 'failed', 'cancelled', 'interrupted')
PHASES = ('queued', 'loading', 'indexing', 'searching', 'selecting', 'finished')
ERRORS = ('worker_failure', 'runtime_failure', 'invalid_image', 'identity_changed', 'unavailable',
          'deadline_exceeded', 'process_interrupted', 'cancelled', 'query_too_long', 'index_failure')
TABLES = {
    'curation_jobs': 'CREATE TABLE curation_jobs (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,kind TEXT NOT NULL,request_json TEXT NOT NULL,authority_json TEXT NOT NULL,status TEXT NOT NULL,done INTEGER NOT NULL,total INTEGER NOT NULL,phase TEXT NOT NULL,result_json TEXT,error TEXT,reserved_bytes INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)',
    'curation_attempts': 'CREATE TABLE curation_attempts (id TEXT PRIMARY KEY,job_id TEXT NOT NULL REFERENCES curation_jobs(id),status TEXT NOT NULL,done INTEGER NOT NULL,total INTEGER NOT NULL,phase TEXT NOT NULL,error TEXT,created_at TEXT NOT NULL)',
    'curation_indexes': 'CREATE TABLE curation_indexes (id TEXT PRIMARY KEY,collection_id TEXT NOT NULL,membership_json TEXT NOT NULL,encoder_json TEXT NOT NULL,features_json TEXT NOT NULL,provenance_json TEXT NOT NULL,created_at TEXT NOT NULL)',
    'curation_saved': 'CREATE TABLE curation_saved (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,job_id TEXT NOT NULL REFERENCES curation_jobs(id),parent_revision_id TEXT REFERENCES curation_saved(id),title TEXT NOT NULL,edits_json TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL)',
}


def _hash(value, maximum=MAX_INDEX):
    import hashlib
    return hashlib.sha256(_json(value, maximum).encode()).hexdigest()


def _command(value):
    require(type(value) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}', value), 'Invalid command identity.')


def _derived_capacity(c, amount):
    # Canonical payload bytes plus a conservative per-row metadata allowance.
    used = 0
    columns = {'curation_jobs': ('request_json', 'authority_json', 'result_json'),
               'curation_indexes': ('membership_json', 'encoder_json', 'features_json', 'provenance_json'),
               'curation_saved': ('edits_json', 'result_json'), 'curation_attempts': ()}
    for table, names in columns.items():
        expression = '512' + ''.join('+COALESCE(length(CAST('+name+' AS BLOB)),0)' for name in names)
        used += c.execute('SELECT COALESCE(SUM('+expression+'),0) FROM '+table).fetchone()[0]
    require(used + amount <= MAX_DERIVED, 'Collection derived-data budget exceeds 256 MiB.', 'size_limit')


def _request(request):
    require(type(request) is dict and set(request) in (
        {'collection_id', 'count', 'method_id', 'query_text'},
        {'collection_id', 'count', 'method_id', 'image_id'}), 'Use exactly one query and closed build fields.')
    _collection_id(request['collection_id'])
    require(type(request['count']) is int and request['count'] in (6, 12, 24), 'Use collection size 6, 12 or 24.')
    require(type(request['method_id']) is str and request['method_id'] in ('search_order', *[f'C{i}' for i in range(8)]),
            'Unknown collection method.')
    if 'query_text' in request:
        text(request['query_text'], 2048, False)
        require(len(request['query_text']) <= 512, 'Query is too long.', 'query_too_long')
    else:
        identifier(request['image_id'])
    _json(request)


def _authority(request, collections):
    membership = _members(request['collection_id'], collections.items(request['collection_id']))
    query = None
    if 'image_id' in request:
        item = collections.get_item(request['image_id'])
        query = {k: item[k] for k in ('id', 'image_sha256', 'group_id', 'collection_id')}
        _members(query['collection_id'], [query])
    return dict(membership=membership, query_item=query)


def _check_authority(request, authority):
    require(type(authority) is dict and set(authority) == {'membership', 'query_item'}, 'Invalid input authority.', 'integrity')
    _members(request['collection_id'], authority['membership'])
    query = authority['query_item']
    require((query is None) == ('query_text' in request), 'Query authority differs.', 'integrity')
    if query is not None:
        require(type(query) is dict and query.get('id') == request['image_id'], 'Query image differs.', 'integrity')
        _members(query['collection_id'], [query])


def _bundle(membership, encoders, features):
    require(type(encoders) is dict and set(encoders) in ({'vlm'}, {'vlm', 'specialist', 'initialization'}),
            'Exact basic or scientific encoder profile required.', 'integrity')
    require(type(features) is dict and set(features) == set(encoders), 'Incomplete feature bundle.', 'integrity')
    ids = {m['id'] for m in membership}
    for role, identity in encoders.items():
        encoder_identity(identity)
        feature = features[role]
        require(type(feature) is dict and set(feature) == {'identity', 'original', 'reflected'}
                and feature['identity'] == identity, 'Feature identity differs.', 'integrity')
        for view in ('original', 'reflected'):
            values = feature[view]
            if view == 'reflected' and set(encoders) == {'vlm'}:
                require(values is None, 'Basic index is original-view only.', 'integrity')
                continue
            require(type(values) is dict and set(values) == ids, 'Complete per-view membership required.', 'integrity')
            for value in values.values():
                vector(value, identity['dimensions'])
    if 'specialist' in encoders:
        s, i = encoders['specialist'], encoders['initialization']
        require(s['checkpoint_sha256'] != i['checkpoint_sha256'] and
                all(s[k] == i[k] for k in ('encoder_id', 'dimensions', 'preprocessing_id')),
                'Distinct corresponding initialization required.', 'integrity')
    _json(features, MAX_INDEX)


def _path_free(value):
    if type(value) is dict:
        for key, child in value.items():
            require(type(key) is str and not re.search('password|credential|api_key|access_token|secret', key, re.I),
                    'Private provenance field is not allowed.', 'integrity')
            _path_free(key); _path_free(child)
    elif type(value) is list:
        for child in value: _path_free(child)
    elif type(value) is str:
        require(not value.startswith(('/', '~')) and not re.search(r'[A-Za-z]:[\\/]|/(?:Users|home|root|private|tmp)/', value),
                'Provenance must be path-free.', 'integrity')


def _provenance(encoders, provenance):
    require(type(provenance) is dict and set(provenance) == set(encoders), 'Actual per-role provenance required.', 'integrity')
    _json(provenance, 256 * 1024); _path_free(provenance)
    names = {'schema_version', 'role', 'encoder_identity', 'preprocessing', 'views', 'native_identity', 'producer', 'runtime'}
    for role, evidence in provenance.items():
        require(type(evidence) is dict and set(evidence) == names and type(evidence['schema_version']) is int
                and evidence['schema_version'] == 1 and evidence['role'] == role
                and _json(evidence['encoder_identity']) == _json(encoders[role]), 'Role/encoder provenance differs.', 'integrity')
        require(type(evidence['preprocessing']) is dict and bool(evidence['preprocessing']), 'Preprocessing admission required.', 'integrity')
        views = evidence['views']
        require(type(views) is dict and set(views) == {'original', 'reflected'}, 'View recipe provenance required.', 'integrity')
        for view in views.values(): text(view, 2048, False)
        native = evidence['native_identity']
        require(type(native) is dict and bool(native), 'Native admission identity required.', 'integrity')
        pins = [native[k] for k in ('checkpoint_sha256', 'weights_sha256') if k in native]
        require(bool(pins) and all(pin == encoders[role]['checkpoint_sha256'] for pin in pins), 'Native checkpoint admission differs.', 'integrity')
        producer = evidence['producer']
        require(type(producer) is dict and set(producer) == {'adapter_version', 'adapter_sha256', 'native'}, 'Actual producer provenance required.', 'integrity')
        text(producer['adapter_version'], 512, False); sha256(producer['adapter_sha256'])
        require(type(producer['native']) is dict and bool(producer['native']), 'Native source provenance required.', 'integrity')
        runtime = evidence['runtime']
        require(type(runtime) is dict and set(runtime) == {'python', 'torch', 'device', 'dtype', 'threads', 'batch_size'}
                and runtime['device'] == 'cpu' and runtime['dtype'] == 'float32'
                and type(runtime['threads']) is int and runtime['threads'] == 2
                and type(runtime['batch_size']) is int and runtime['batch_size'] == 1, 'CPU runtime admission differs.', 'integrity')
        text(runtime['python'], 128, False); text(runtime['torch'], 128, False)


def _index(row):
    members = _parse(row['membership_json'])
    encoders = _parse(row['encoder_json'])
    features = _parse(row['features_json'], MAX_INDEX)
    provenance = _parse(row['provenance_json'], 256 * 1024)
    _members(row['collection_id'], members); _bundle(members, encoders, features)
    _provenance(encoders, provenance)
    expected = _hash(dict(collection_id=row['collection_id'], membership=members, encoders=encoders, features=features, provenance=provenance))[:32]
    require(row['id'] == expected, 'Feature index content identity differs.', 'integrity')
    return dict(id=row['id'], collection_id=row['collection_id'], membership=members, encoders=encoders,
                features=features, provenance=provenance, source_identity={'manifest_sha256': _digest(members)})


def _public_items(ids, membership):
    by_id = {m['id']: m for m in membership}
    return [dict(item_id=x, image_sha256=by_id[x]['image_sha256'], group_id=by_id[x]['group_id'],
                 collection_id=by_id[x]['collection_id'], preview_url='/api/assistant/items/' + x + '/preview') for x in ids]


def _pool_ids(ids, authority):
    require(type(ids) is list, 'Ranked representatives required.', 'integrity')
    identities(ids)
    members = authority['membership']; known = {m['id'] for m in members}
    require(set(ids) <= known and len(ids) <= 60, 'Pool membership differs.', 'integrity')
    # Complete captured membership preserves component bridges outside the retained pool.
    entries = [dict(item_id=m['id'], image_sha256=m['image_sha256'], group_id=m['group_id']) for m in members]
    query = authority['query_item']
    options = dict(exclude_ids=[query['id']] if query['id'] in known else [], exclude_hashes=[query['image_sha256']],
                   exclude_groups=[] if query['group_id'] is None else [query['group_id']]) if query else {}
    ranked = ids + sorted(known - set(ids))
    require(build_pool(entries, ranked, **options) == ids, 'Pool is incomplete or violates query/duplicate exclusions.', 'integrity')


def _edits(locked, excluded, ids, count):
    locked, excluded = identities(locked), identities(excluded)
    require(set(locked + excluded) <= set(ids) and not set(locked) & set(excluded) and len(locked) <= count,
            'Conflicting or out-of-pool manual edits.', 'conflict')
    return dict(locked_ids=[x for x in ids if x in locked], excluded_ids=[x for x in ids if x in excluded])


def _basic(selection, request, locked=(), excluded=()):
    ids = selection['pool_ids']; edits = _edits(locked, excluded, ids, request['count'])
    chosen = edits['locked_ids'] + [x for x in ids if x not in edits['locked_ids'] and x not in edits['excluded_ids']]
    chosen = chosen[:request['count']]
    return dict(schema_version=1, method_id='search_order', query_id=selection['query_id'], pool_ids=ids,
                selected_ids=chosen, automatic_selected_ids=ids[:request['count']],
                items=[dict(item_id=x, original_rank=ids.index(x)+1,
                            reason='manual_lock' if x in edits['locked_ids'] else 'search_order', selection_score=None) for x in chosen],
                requested_count=request['count'], returned_count=len(chosen), shortage=request['count']-len(chosen),
                user_modified=bool(locked or excluded), eligible_for_automatic_metrics=False, manual_edits=edits,
                config=dict(recipe_id='search_order', maximum_pool=60), diagnostics={},
                source_identity=selection['source_identity'], index_identity=selection['index_identity'])


def _result(request, authority, result, index, *, locked=(), excluded=()):
    require(type(result) is dict and set(result) == {'schema_version', 'kind', 'query', 'pool', 'selection', 'items', 'experimental', 'limitations'}
            and type(result['schema_version']) is int and result['schema_version'] == 1 and result['kind'] == 'curation'
            and _json(result['query']) == _json(request), 'Closed result/query contract differs.', 'integrity')
    require(index is not None and index['membership'] == authority['membership'], 'Missing or stale index.', 'integrity')
    selection = result['selection']
    require(type(selection) is dict, 'Missing selection.', 'integrity')
    text(selection.get('query_id'), 512, False)
    index_identity = dict(index_id=index['id'], source_manifest_sha256=index['source_identity']['manifest_sha256'], encoders=index['encoders'])
    require(selection.get('source_identity') == index['source_identity'] and selection.get('index_identity') == index_identity,
            'Selection source/index differs.', 'integrity')
    ids = selection.get('pool_ids'); _pool_ids(ids, authority)
    basic = request['method_id'] == 'search_order'
    if basic:
        require(result['pool'] is None and set(index['encoders']) == {'vlm'}, 'Basic must use real VLM-only profile.', 'integrity')
        expected = _basic(selection, request, locked, excluded)
    else:
        pool = result['pool']; validate_pool(pool)
        require(pool['query_id'] == selection['query_id'] and pool['ranked_ids'] == ids
                and pool['source_identity'] == index['source_identity'] and pool['index_identity'] == index_identity,
                'Scientific pool identity differs.', 'integrity')
        expected_members = [dict(item_id=m['id'], image_sha256=m['image_sha256'], group_id=m['group_id'])
                            for m in authority['membership'] if m['id'] in ids]
        require(pool['members'] == expected_members, 'Scientific pool image binding differs.', 'integrity')
        expected_features = {role: dict(identity=f['identity'], original={x: f['original'][x] for x in ids},
                                        reflected={x: f['reflected'][x] for x in ids}) for role, f in index['features'].items()}
        require(pool['features'] == expected_features, 'Scientific pool feature binding differs.', 'integrity')
        expected = select_collection(pool, method_id=request['method_id'], count=request['count'],
                                     locked_ids=locked, excluded_ids=excluded)
    require(_json(selection, MAX_RESULT) == _json(expected, MAX_RESULT) and type(result['experimental']) is bool and result['experimental'] == (not basic),
            'Selection is not the declared deterministic recipe.', 'integrity')
    require(result['items'] == _public_items(expected['selected_ids'], authority['membership']), 'Selected item authority differs.', 'integrity')
    require(type(result['limitations']) is list and len(result['limitations']) <= 20, 'Bounded limitations required.', 'integrity')
    for limitation in result['limitations']: text(limitation, 2048)
    return _json(result, MAX_RESULT)


def _revision(original, authority, edits):
    """Only selection/items change; every original input identity remains bound."""
    require(type(edits) is dict and set(edits) == {'locked_ids', 'excluded_ids'}, 'Invalid edits.', 'integrity')
    request = original['query']
    normalized = _edits(edits['locked_ids'], edits['excluded_ids'], original['selection']['pool_ids'], request['count'])
    require(_json(edits) == _json(normalized), 'Edit ordering differs.', 'integrity')
    result = copy.deepcopy(original)
    if request['method_id'] == 'search_order':
        selection = _basic(original['selection'], request, **dict(locked=edits['locked_ids'], excluded=edits['excluded_ids']))
    else:
        selection = select_collection(original['pool'], method_id=request['method_id'], count=request['count'], **edits)
    result['selection'] = selection
    result['items'] = _public_items(selection['selected_ids'], authority['membership'])
    return result


def _public(row):
    return dict(id=row['id'], command_id=row['command_id'], kind=row['kind'], request=_parse(row['request_json']),
                status=row['status'], done=row['done'], total=row['total'], phase=row['phase'], error=row['error'],
                result=_parse(row['result_json'], MAX_RESULT) if row['result_json'] is not None else None,
                created_at=row['created_at'], updated_at=row['updated_at'])


def _saved(row):
    return dict(id=row['id'], command_id=row['command_id'], job_id=row['job_id'], parent_revision_id=row['parent_revision_id'],
                title=row['title'], created_at=row['created_at'], result=_parse(row['result_json'], MAX_RESULT))


def _event(c, row, status, done, total, phase, error=None):
    c.execute('INSERT INTO curation_attempts VALUES(?,?,?,?,?,?,?,?)',
              (uuid.uuid4().hex, row['id'], status, done, total, phase, error, now()))


def interrupt_curation(c):
    rows = c.execute("SELECT * FROM curation_jobs WHERE status IN ('queued','running')").fetchall()
    for row in rows:
        c.execute("UPDATE curation_jobs SET status='interrupted',phase='finished',error='process_interrupted',reserved_bytes=0,updated_at=? WHERE id=?", (now(), row['id']))
        _event(c, row, 'interrupted', row['done'], row['total'], 'finished', 'process_interrupted')
    return len(rows)


class CurationRecords:
    @sanitized
    def __init__(self, store, collections):
        self.store, self.collections = store, collections
        # Process-local only: the exact current SQLite bytes remain the cache key.
        self._validation_cache = OrderedDict()
        self._validation_cache_bytes = 0
        self._validation_lock = threading.RLock()
        with store._mutation() as c:
            for name, sql in TABLES.items():
                row = c.execute('SELECT sql FROM sqlite_master WHERE name=?', (name,)).fetchone()
                if row is None: c.execute(sql)
                else: require(row['sql'] == sql, 'Curation schema conflicts.', 'schema_error')

    def _validated(self, key, validate):
        """Bounded exact-content memo; never return a mutable cached alias."""
        with self._validation_lock:
            self._trim_validation_cache()
            cached = self._validation_cache.get(key)
            if cached is not None:
                self._validation_cache.move_to_end(key)
                return copy.deepcopy(cached[0])
            value = validate()  # failed validation never enters the cache
            # Bound retained serialized payload, not a claim about Python RSS.
            size = len(json.dumps(key, ensure_ascii=True).encode())
            size += len(json.dumps(value, ensure_ascii=True, allow_nan=False).encode())
            if size <= MAX_VALIDATION_CACHE_BYTES and MAX_VALIDATION_CACHE_ENTRIES > 0:
                self._validation_cache[key] = (copy.deepcopy(value), size)
                self._validation_cache_bytes += size
                self._trim_validation_cache()
            return value

    def _trim_validation_cache(self):
        while self._validation_cache and (len(self._validation_cache) > MAX_VALIDATION_CACHE_ENTRIES
                or self._validation_cache_bytes > MAX_VALIDATION_CACHE_BYTES):
            _, (_, size) = self._validation_cache.popitem(last=False)
            self._validation_cache_bytes -= size

    def _row_key(self, row):
        return tuple((name, row[name]) for name in row.keys())

    def _validated_index(self, row):
        return self._validated(('index', self._row_key(row)), lambda: _index(row))

    def _read(self, sql, args=()):
        c = self.store.connect()
        try: return c.execute(sql, args).fetchall()
        finally: c.close()

    def _job(self, c, job_id):
        identifier(job_id)
        row = c.execute('SELECT * FROM curation_jobs WHERE id=?', (job_id,)).fetchone()
        require(row is not None, 'Collection job was not found.', 'not_found')
        return row

    @sanitized
    def enqueue(self, command_id, request):
        _command(command_id); _request(request); raw = _json(request)
        with self.store._mutation(None) as c:
            row = c.execute('SELECT * FROM curation_jobs WHERE command_id=?', (command_id,)).fetchone()
            if row is not None:
                require(row['request_json'] == raw, 'Build command conflicts.', 'conflict')
                return _public(row)
            authority = _authority(request, self.collections)
            _derived_capacity(c, len(raw.encode()) + len(_json(authority).encode()) + 1024)
            self.store._capacity(c, RESERVATION + DB_MARGIN)
            stamp = now(); job_id = uuid.uuid4().hex
            c.execute('INSERT INTO curation_jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                      (job_id, command_id, 'curation', raw, _json(authority), 'queued', 0,
                       len(authority['membership']), 'queued', None, None, RESERVATION, stamp, stamp))
            row = self._job(c, job_id); _event(c, row, 'queued', 0, row['total'], 'queued')
            return _public(row)

    @sanitized
    def get_job(self, job_id):
        identifier(job_id); rows = self._read('SELECT * FROM curation_jobs WHERE id=?', (job_id,))
        require(rows, 'Collection job was not found.', 'not_found')
        return _public(rows[0])

    @sanitized
    def list_jobs(self):
        return [_public(r) for r in self._read('SELECT * FROM curation_jobs ORDER BY rowid')]

    @sanitized
    def start_job(self, job_id):
        with self.store._mutation(None) as c:
            row = self._job(c, job_id)
            require(row['status'] == 'queued', 'Job is not queued.', 'conflict')
            require(_authority(_parse(row['request_json']), self.collections) == _parse(row['authority_json']),
                    'Inputs changed before execution.', 'identity_changed')
            c.execute("UPDATE curation_jobs SET status='running',phase='loading',updated_at=? WHERE id=?", (now(), job_id))
            _event(c, row, 'running', row['done'], row['total'], 'loading')
        return self.get_job(job_id)

    @sanitized
    def progress(self, job_id, done, total, phase):
        require(type(done) is int and type(total) is int and 0 <= done <= total <= MAX_TOTAL
                and phase in PHASES[1:-1], 'Invalid progress.')
        with self.store._mutation(None) as c:
            row = self._job(c, job_id); require(row['status'] == 'running', 'Job is not running.', 'conflict')
            require(phase != row['phase'] or (total == row['total'] and done >= row['done']), 'Progress regressed.', 'conflict')
            c.execute('UPDATE curation_jobs SET done=?,total=?,phase=?,updated_at=? WHERE id=?', (done, total, phase, now(), job_id))
            _event(c, row, 'running', done, total, phase)
        return self.get_job(job_id)

    def _result_index_row(self, c, result):
        require(type(result) is dict and type(result.get('selection')) is dict, 'Missing selection.', 'integrity')
        identity = result['selection'].get('index_identity')
        require(type(identity) is dict, 'Missing index identity.', 'integrity')
        row = c.execute('SELECT * FROM curation_indexes WHERE id=?', (identity.get('index_id'),)).fetchone()
        require(row is not None, 'Unpublished index.', 'integrity')
        return row

    def _result_index(self, c, result):
        return self._validated_index(self._result_index_row(c, result))

    def _checked_saved(self, c, row):
        job = self._job(c, row['job_id'])
        require(job['status'] == 'completed', 'Saved job is not complete.', 'integrity')
        original = _parse(job['result_json'], MAX_RESULT); authority = _parse(job['authority_json'])
        index_row = self._result_index_row(c, original)
        parent = None
        if row['parent_revision_id'] is not None:
            parent = c.execute('SELECT * FROM curation_saved WHERE id=?', (row['parent_revision_id'],)).fetchone()
            require(parent is not None and parent['job_id'] == row['job_id'], 'Saved parent differs.', 'integrity')
        key = ('saved', self._row_key(row), self._row_key(job), self._row_key(index_row),
               self._row_key(parent) if parent is not None else None)
        def validate():
            _result(_parse(job['request_json']), authority, original, self._validated_index(index_row))
            expected = _revision(original, authority, _parse(row['edits_json']))
            require(_json(expected, MAX_RESULT) == row['result_json'], 'Saved revision content differs.', 'integrity')
            return _saved(row)
        return self._validated(key, validate)

    @sanitized
    def finish_job(self, job_id, result):
        with self.store._mutation(None) as c:
            row = self._job(c, job_id)
            if row['status'] == 'completed':
                require(row['result_json'] == _json(result, MAX_RESULT), 'Completion conflicts.', 'conflict')
                return _public(row)
            require(row['status'] == 'running', 'Job is not running.', 'conflict')
            request = _parse(row['request_json']); authority = _parse(row['authority_json'])
            require(_authority(request, self.collections) == authority, 'Inputs changed before publication.', 'identity_changed')
            raw = _result(request, authority, result, self._result_index(c, result))
            _derived_capacity(c, len(raw.encode()) + 512)
            self.store._capacity(c, len(raw.encode()) * 3 + DB_MARGIN)
            c.execute("UPDATE curation_jobs SET status='completed',phase='finished',done=total,result_json=?,error=NULL,reserved_bytes=0,updated_at=? WHERE id=?", (raw, now(), job_id))
            _event(c, row, 'completed', row['total'], row['total'], 'finished')
        return self.get_job(job_id)

    def _terminal(self, job_id, status, error):
        with self.store._mutation(None) as c:
            row = self._job(c, job_id)
            if row['status'] == status and row['error'] == error: return _public(row)
            require(row['status'] in ('queued', 'running'), 'Job is already terminal.', 'conflict')
            c.execute('UPDATE curation_jobs SET status=?,phase=?,error=?,reserved_bytes=0,updated_at=? WHERE id=?',
                      (status, 'finished', error, now(), job_id))
            _event(c, row, status, row['done'], row['total'], 'finished', error)
        return self.get_job(job_id)

    @sanitized
    def fail_job(self, job_id, reason):
        require(type(reason) is str and reason in ERRORS, 'Use an admitted failure code.')
        return self._terminal(job_id, 'interrupted' if reason == 'process_interrupted' else 'failed', reason)

    @sanitized
    def cancel_job(self, job_id):
        return self._terminal(job_id, 'cancelled', 'cancelled')

    @sanitized
    def recover_jobs(self):
        with self.store._mutation(None) as c: return interrupt_curation(c)

    @sanitized
    def latest_index(self, collection_id, encoder_identities):
        _collection_id(collection_id)
        require(type(encoder_identities) is dict, 'Encoder profile required.')
        current = _members(collection_id, self.collections.items(collection_id))
        for row in reversed(self._read('SELECT * FROM curation_indexes WHERE collection_id=? ORDER BY rowid', (collection_id,))):
            index = self._validated_index(row)
            if index['membership'] == current and index['encoders'] == encoder_identities: return index
        return None

    @sanitized
    def publish_index(self, collection_id, membership, encoder_identities, features, *, provenance):
        _members(collection_id, membership); _bundle(membership, encoder_identities, features)
        _provenance(encoder_identities, provenance)
        with self.store._mutation(None) as c:
            require(membership == self.collections.items(collection_id), 'Index input changed.', 'identity_changed')
            index_id = _hash(dict(collection_id=collection_id, membership=membership, encoders=encoder_identities, features=features, provenance=provenance))[:32]
            row = c.execute('SELECT * FROM curation_indexes WHERE id=?', (index_id,)).fetchone()
            if row is not None: return self._validated_index(row)
            raw = _json(features, MAX_INDEX)
            evidence = _json(provenance, 256 * 1024)
            _derived_capacity(c, len(raw.encode()) + len(_json(membership).encode()) + len(_json(encoder_identities).encode()) + len(evidence.encode()) + 512)
            self.store._capacity(c, len(raw.encode()) * 3 + DB_MARGIN)
            c.execute('INSERT INTO curation_indexes VALUES(?,?,?,?,?,?,?)',
                      (index_id, collection_id, _json(membership), _json(encoder_identities), raw, evidence, now()))
            return self._validated_index(c.execute('SELECT * FROM curation_indexes WHERE id=?', (index_id,)).fetchone())

    @sanitized
    def save(self, command_id, job_id, title='', parent_revision_id=None, locked_ids=(), excluded_ids=()):
        _command(command_id); identifier(job_id); text(title, 512)
        if parent_revision_id is not None: identifier(parent_revision_id)
        with self.store._mutation(None) as c:
            row = self._job(c, job_id); require(row['status'] == 'completed', 'Only completed jobs can be saved.', 'conflict')
            original = _parse(row['result_json'], MAX_RESULT)
            edits = _edits(locked_ids, excluded_ids, original['selection']['pool_ids'], original['query']['count'])
            existing = c.execute('SELECT * FROM curation_saved WHERE command_id=?', (command_id,)).fetchone()
            if existing is not None:
                require(existing['job_id'] == job_id and existing['parent_revision_id'] == parent_revision_id
                        and existing['title'] == title and existing['edits_json'] == _json(edits), 'Save command conflicts.', 'conflict')
                return self._checked_saved(c, existing)
            if parent_revision_id is not None:
                parent = c.execute('SELECT * FROM curation_saved WHERE id=?', (parent_revision_id,)).fetchone()
                require(parent is not None and parent['job_id'] == job_id, 'Parent must belong to this job.', 'conflict')
            request = original['query']; authority = _parse(row['authority_json'])
            result = _revision(original, authority, edits)
            raw = _result(request, authority, result, self._result_index(c, result), **dict(locked=edits['locked_ids'], excluded=edits['excluded_ids']))
            _derived_capacity(c, len(raw.encode()) + len(_json(edits).encode()) + 512)
            self.store._capacity(c, len(raw.encode()) * 3 + DB_MARGIN)
            saved_id = uuid.uuid4().hex
            c.execute('INSERT INTO curation_saved VALUES(?,?,?,?,?,?,?,?)',
                      (saved_id, command_id, job_id, parent_revision_id, title, _json(edits), raw, now()))
            return _saved(c.execute('SELECT * FROM curation_saved WHERE id=?', (saved_id,)).fetchone())

    @sanitized
    def get_saved(self, saved_id):
        identifier(saved_id); c = self.store.connect()
        try:
            c.execute('BEGIN')
            row = c.execute('SELECT * FROM curation_saved WHERE id=?', (saved_id,)).fetchone()
            require(row is not None, 'Saved collection was not found.', 'not_found')
            return self._checked_saved(c, row)
        finally: c.close()

    @sanitized
    def list_saved(self):
        c = self.store.connect()
        try:
            c.execute('BEGIN')
            return [self._checked_saved(c, row) for row in c.execute('SELECT * FROM curation_saved ORDER BY rowid')]
        finally: c.close()


def validate_curation(c):
    """Validate trusted-schema backups offline; never load assets or a runtime."""
    indexes = {row['id']: _index(row) for row in c.execute('SELECT * FROM curation_indexes')}
    jobs = {}
    for row in c.execute('SELECT * FROM curation_jobs'):
        identifier(row['id']); _command(row['command_id'])
        request = _parse(row['request_json']); _request(request)
        authority = _parse(row['authority_json']); _check_authority(request, authority)
        terminal = row['status'] in ('completed', 'failed', 'cancelled', 'interrupted')
        require(row['kind'] == 'curation' and row['status'] in STATES and row['phase'] in PHASES
                and type(row['done']) is int and type(row['total']) is int and 0 <= row['done'] <= row['total'] <= MAX_TOTAL
                and type(row['reserved_bytes']) is int and row['reserved_bytes'] == (0 if terminal else RESERVATION)
                and (row['phase'] == 'finished') == terminal, 'Invalid curation state/reservation.', 'invalid_backup')
        if row['status'] == 'completed':
            result = _parse(row['result_json'], MAX_RESULT)
            _result(request, authority, result, indexes.get(result['selection']['index_identity']['index_id']))
            require(row['error'] is None and row['done'] == row['total'], 'Invalid completed job.', 'invalid_backup')
        else:
            require(row['result_json'] is None and (row['error'] in ERRORS if terminal else row['error'] is None),
                    'Invalid failure outcome.', 'invalid_backup')
        jobs[row['id']] = row
    histories = {}
    for row in c.execute('SELECT * FROM curation_attempts ORDER BY rowid'):
        identifier(row['id'])
        require(row['job_id'] in jobs and row['status'] in STATES and row['phase'] in PHASES
                and type(row['done']) is int and type(row['total']) is int and 0 <= row['done'] <= row['total'] <= MAX_TOTAL
                and (row['error'] is None or row['error'] in ERRORS), 'Invalid attempt.', 'invalid_backup')
        previous = histories.get(row['job_id'])
        require(previous is None or previous['status'] in ('queued', 'running'), 'Attempt after terminal outcome.', 'invalid_backup')
        histories[row['job_id']] = row
    for job_id, row in jobs.items():
        last = histories.get(job_id)
        require(last is not None and all(last[k] == row[k] for k in ('status', 'done', 'total', 'phase', 'error')),
                'Attempt history does not match job.', 'invalid_backup')
    saved_rows = {row['id']: row for row in c.execute('SELECT * FROM curation_saved')}
    for row in saved_rows.values():
        identifier(row['id']); _command(row['command_id']); text(row['title'], 512)
        job = jobs.get(row['job_id'])
        require(job is not None and job['status'] == 'completed', 'Invalid saved job.', 'invalid_backup')
        if row['parent_revision_id'] is not None:
            parent = saved_rows.get(row['parent_revision_id'])
            require(parent is not None and parent['job_id'] == row['job_id'], 'Saved parent differs.', 'invalid_backup')
            visited = {row['id']}
            while parent is not None:
                require(parent['id'] not in visited, 'Revision cycle.', 'invalid_backup')
                visited.add(parent['id']); parent = saved_rows.get(parent['parent_revision_id'])
        edits = _parse(row['edits_json'])
        result = _parse(row['result_json'], MAX_RESULT)
        original = _parse(job['result_json'], MAX_RESULT)
        require(_json(result, MAX_RESULT) == _json(_revision(original, _parse(job['authority_json']), edits), MAX_RESULT),
                'Saved input/revision binding differs.', 'invalid_backup')
        _result(original['query'], _parse(job['authority_json']), result,
                indexes.get(result['selection']['index_identity']['index_id']), locked=edits['locked_ids'], excluded=edits['excluded_ids'])
