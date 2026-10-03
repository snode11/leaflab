"""Serial collection building over retained features; ordinary reads load no model."""
import hashlib
import math
from pathlib import Path

from leaflab.curation.contracts import RECIPE_ID, members, vector
from leaflab.curation.selection import build_pool, select_collection
from leaflab.inference.contracts import canonical
from .evidence import EvidenceError, _fields


def validate_build(body):
    """Keep query bytes and explicit method; command replay is owned by records."""
    _fields(body, ('command_id', 'collection_id', 'count', 'method_id', 'query_text', 'image_id'),
            ('command_id', 'collection_id', 'count', 'method_id'))
    if (type(body['count']) is not int or body['count'] not in (6, 12, 24)
            or type(body['method_id']) is not str
            or body['method_id'] not in ('search_order',) + tuple(f'C{i}' for i in range(8))
            or ('query_text' in body) == ('image_id' in body)):
        raise ValueError('Explicit collection size, method and one query required.')
    for key in ('command_id', 'collection_id', 'image_id'):
        if key in body and (type(body[key]) is not str or not body[key] or len(body[key]) > 128):
            raise ValueError('Bounded collection identity required.')
    if 'query_text' in body:
        text = body['query_text']
        if type(text) is not str or not text.strip() or len(text) > 512:
            raise ValueError('Nonempty query up to 512 characters required.')
        text.encode('utf-8')
    return {k: v for k, v in body.items() if k != 'command_id'}


def _ranked_pool_ids(index, query, exclude_ids, exclude_hashes=(), exclude_groups=()):
    entries = [dict(item_id=r['id'], image_sha256=r['image_sha256'], group_id=r['group_id'])
               for r in index['membership']]
    rows = members(entries)
    vlm = index['features']['vlm']
    dimensions = vlm['identity']['dimensions']
    query = vector(query, dimensions)
    # rank_matches has a deliberate display bound of 100. Scientific pool
    # construction must instead see the entire gallery before any collapse.
    scores = {}
    if set(vlm['original']) != set(rows):
        raise ValueError('Full gallery VLM membership required.')
    for item in rows:
        embedding = vector(vlm['original'][item], dimensions)
        scores[item] = math.fsum(a*b for a, b in zip(query, embedding))
    ranked = sorted(rows, key=lambda item: (-scores[item], item))
    ids = build_pool(entries, ranked, exclude_ids=exclude_ids,
                     exclude_hashes=exclude_hashes, exclude_groups=exclude_groups)
    return rows, ids


def query_pool(index, query, *, query_id, exclude_ids=(), exclude_hashes=(), exclude_groups=()):
    """Project the unchanged full scientific pool after whole-gallery ranking."""
    rows, ids = _ranked_pool_ids(index, query, exclude_ids, exclude_hashes, exclude_groups)
    features = {}
    for role, feature in index['features'].items():
        features[role] = dict(identity=feature['identity'],
            original={item: feature['original'][item] for item in ids},
            reflected={item: feature['reflected'][item] for item in ids})
    return dict(schema_version=1, recipe_id=RECIPE_ID, query_id=query_id,
                members=[rows[item] for item in sorted(ids)], ranked_ids=ids,
                source_identity=index['source_identity'],
                index_identity=dict(index_id=index['id'],
                    source_manifest_sha256=index['source_identity']['manifest_sha256'],
                    encoders=index['encoders']), features=features, mmr_lambda=.7)


def ranked_collection(index, query, *, query_id, count, exclude_ids=(), exclude_hashes=(), exclude_groups=()):
    """Product search order, explicitly separate from scientific condition C0."""
    if type(count) is not int or count not in (6, 12, 24):
        raise ValueError('Choose collection size 6, 12 or 24.')
    rows, ids = _ranked_pool_ids(index, query, exclude_ids, exclude_hashes, exclude_groups)
    baseline = dict(ranked_ids=ids, members=[rows[item] for item in sorted(ids)],
        source_identity=index['source_identity'], index_identity=dict(index_id=index['id'],
            source_manifest_sha256=index['source_identity']['manifest_sha256'], encoders=index['encoders']))
    selected = ids[:count]
    selection = dict(schema_version=1, method_id='search_order', query_id=query_id,
        pool_ids=ids, selected_ids=selected, automatic_selected_ids=list(selected),
        items=[dict(item_id=item, original_rank=n+1, reason='search_order', selection_score=None)
               for n, item in enumerate(selected)], requested_count=count,
        returned_count=len(selected), shortage=count-len(selected), user_modified=False,
        eligible_for_automatic_metrics=False, manual_edits=dict(locked_ids=[], excluded_ids=[]),
        config=dict(recipe_id='search_order', maximum_pool=60), diagnostics={},
        source_identity=baseline['source_identity'], index_identity=baseline['index_identity'])
    return selection, baseline


class _Cancelled(Exception):
    pass


def execute_curation_job(records, collections, root, job_id, *, feature_factory=None, identity_factory=None):
    """One worker, complete indexes only, fake injection solely at feature boundary."""
    def cancelled():
        return records.get_job(job_id)['status'] == 'cancelled'

    def check():
        if cancelled():
            raise _Cancelled()

    try:
        job = records.start_job(job_id)
        request = job['request']
        roles = ('vlm',) if request['method_id'] == 'search_order' else (
            'vlm', 'specialist', 'initialization')
        if feature_factory is None or identity_factory is None:
            from leaflab.curation.features import FeatureSession, feature_identity
            feature_factory = feature_factory or FeatureSession
            identity_factory = identity_factory or feature_identity
        identities = {role: identity_factory(Path(root), role) for role in roles}
        check()
        index = records.latest_index(request['collection_id'], identities)
        if index is None and len(roles) == 1:
            # Exact pins + current membership authenticate the complete full
            # bundle. Project only its real original VLM data into a basic
            # profile; never invent specialist roles or run another gallery pass.
            full_identities = {role: identity_factory(Path(root), role)
                               for role in ('vlm', 'specialist', 'initialization')}
            full = records.latest_index(request['collection_id'], full_identities)
            if full is not None:
                check()
                feature = dict(identity=identities['vlm'],
                               original=full['features']['vlm']['original'], reflected=None)
                index = records.publish_index(request['collection_id'], full['membership'], identities,
                                              {'vlm': feature}, provenance={'vlm': full['provenance']['vlm']})
        query = None
        if index is None:
            membership = collections.items(request['collection_id'])
            total = len(membership) * (1 if len(roles) == 1 else 6)
            records.progress(job_id, 0, total, 'indexing')
            features = {}
            provenance = {}
            done = 0
            for role in roles:
                check()
                original = {}
                reflected = {} if len(roles) != 1 else None
                # Context exit happens before the next encoder construction.
                with feature_factory(Path(root), role, cancellation=cancelled) as session:
                    if session.identity() != identities[role]:
                        raise ValueError('Feature identity changed before extraction.')
                    for member in membership:
                        check()
                        data = collections.read_image(member['id'])
                        if hashlib.sha256(data).hexdigest() != member['image_sha256']:
                            raise ValueError('Image content changed before extraction.')
                        original[member['id']] = session.encode_image(data, reflected=False)
                        check()
                        done += 1
                        records.progress(job_id, done, total, 'indexing')
                        if reflected is not None:
                            reflected[member['id']] = session.encode_image(data, reflected=True)
                            check()
                            done += 1
                            records.progress(job_id, done, total, 'indexing')
                    if role == 'vlm' and 'query_text' in request:
                        check()
                        query = session.encode_text(request['query_text'])
                    # Retain actual admitted loader/view/producer/runtime proof;
                    # the cheap expected pin is only the cache lookup key.
                    provenance[role] = session.provenance()
                features[role] = dict(identity=identities[role], original=original, reflected=reflected)
            check()
            index = records.publish_index(request['collection_id'], membership, identities, features,
                                          provenance=provenance)
        check()
        if 'image_id' in request:
            # Existing library query reuses its exact retained original embedding.
            vectors = index['features']['vlm']['original']
            if request['image_id'] in vectors:
                query = vectors[request['image_id']]
                exclusions = dict(exclude_ids=(request['image_id'],))
            else:
                item = collections.get_item(request['image_id'])
                data = collections.read_image(item['id'])
                if hashlib.sha256(data).hexdigest() != item['image_sha256']:
                    raise ValueError('Query content changed.')
                with feature_factory(Path(root), 'vlm', cancellation=cancelled) as session:
                    if session.identity() != identities['vlm']:
                        raise ValueError('Query encoder identity changed.')
                    query = session.encode_image(data, reflected=False)
                exclusions = dict(exclude_hashes=(item['image_sha256'],),
                                  exclude_groups=() if item['group_id'] is None else (item['group_id'],))
        else:
            exclusions = {}
            if query is None:
                with feature_factory(Path(root), 'vlm', cancellation=cancelled) as session:
                    if session.identity() != identities['vlm']:
                        raise ValueError('Feature identity changed before query.')
                    query = session.encode_text(request['query_text'])
        check()
        records.progress(job_id, 0, 1, 'selecting')
        query_id = hashlib.sha256(canonical(request).encode('utf-8')).hexdigest()
        if request['method_id'] == 'search_order':
            selection, _ = ranked_collection(index, query, query_id=query_id,
                                            count=request['count'], **exclusions)
            pool = None
        else:
            pool = query_pool(index, query, query_id=query_id, **exclusions)
            selection = select_collection(pool, method_id=request['method_id'], count=request['count'])
        rows = {row['id']: row for row in index['membership']}
        items = [dict(item_id=item, image_sha256=rows[item]['image_sha256'],
                      group_id=rows[item]['group_id'], collection_id=rows[item]['collection_id'],
                      preview_url='/api/assistant/items/'+item+'/preview')
                 for item in selection['selected_ids']]
        result = dict(schema_version=1, kind='curation', query=request, pool=pool,
            selection=selection, items=items, experimental=request['method_id'] != 'search_order',
            limitations=['Search scores are not relevance probabilities or disease diagnoses.',
                         'Specialist selection remains experimental and has no proven quality advantage.'])
        check()
        records.finish_job(job_id, result)
    except _Cancelled:
        return
    except Exception:
        # Store only a fixed category, never native exception strings or paths.
        if records.get_job(job_id)['status'] in ('queued', 'running'):
            records.fail_job(job_id, 'runtime_failure')


def _run_curation(workspace, quota, min_free, legacy_root, job_id):
    from leaflab.storage import Store
    from leaflab.assistant.collections import AssistantCollections
    from leaflab.curation.records import CurationRecords
    store = Store(Path(workspace), quota_bytes=quota, min_free_bytes=min_free)
    collections = AssistantCollections(Path(legacy_root), store)
    records = CurationRecords(store, collections)
    execute_curation_job(records, collections, Path(legacy_root), job_id)


class CurationService:
    """Data-only public routes; only explicit build enters the shared worker."""
    def __init__(self, store, legacy_root, controller, *, collections=None, records=None):
        from .assistant import _LazyCollections
        from leaflab.curation.records import CurationRecords
        self.collections = collections or _LazyCollections(Path(legacy_root), store)
        self.records = records or CurationRecords(store, self.collections)
        self.controller = controller
        controller.attach_curation(self.records)

    def handle(self, method, path, query, body):
        parts = path.strip('/').split('/')[2:]
        mime = 'application/json'
        if method == 'POST' and parts == ['build']:
            _fields(query, ())
            request = validate_build(body)
            return 201, self.controller.submit_curation(body['command_id'], request), mime
        if method == 'GET' and parts == ['jobs']:
            _fields(query, ())
            return 200, dict(jobs=self.records.list_jobs()), mime
        if method == 'GET' and len(parts) == 2 and parts[0] == 'jobs':
            _fields(query, ())
            return 200, self.records.get_job(parts[1]), mime
        if method == 'POST' and len(parts) == 3 and parts[0] == 'jobs' and parts[2] == 'cancel':
            _fields(query, ()); _fields(body, ())
            return 200, self.controller.cancel_curation(parts[1]), mime
        if parts == ['collections']:
            _fields(query, ())
            if method == 'GET':
                return 200, dict(collections=self.records.list_saved()), mime
            if method == 'POST':
                _fields(body, ('command_id', 'job_id', 'title', 'parent_revision_id', 'locked_ids', 'excluded_ids'),
                        ('command_id', 'job_id'))
                return 201, self.records.save(**body), mime
        if method == 'GET' and len(parts) == 2 and parts[0] == 'collections':
            _fields(query, ())
            return 200, self.records.get_saved(parts[1]), mime
        if method == 'GET' and len(parts) == 3 and parts[0] == 'collections' and parts[2] == 'export':
            _fields(query, ('format', 'include_thumbnails'))
            fmt = query.get('format', 'html')
            include = query.get('include_thumbnails', '0')
            if fmt not in ('html', 'csv', 'json') or include not in ('0', '1'):
                raise ValueError('Unsupported collection export.')
            from leaflab.curation.exports import export_collection
            saved = self.records.get_saved(parts[1])
            thumbnails = None
            if include == '1':
                from leaflab.storage import StorageError
                thumbnails = {}
                size = 0
                for item in saved['result']['items']:
                    try:
                        preview = self.collections.preview(item['item_id'])
                    except (StorageError, OSError):
                        continue  # Missing preview never invokes a model or repairs saved history.
                    size += len(preview)
                    if size > 8*1024**2:
                        raise ValueError('Collection previews exceed the export limit.')
                    thumbnails[item['item_id']] = preview
            data = export_collection(saved, format=fmt, thumbnails=thumbnails)
            return 200, data, {'html': 'text/html; charset=utf-8',
                               'csv': 'text/csv; charset=utf-8', 'json': mime}[fmt]
        raise EvidenceError('Not found.', 404)
