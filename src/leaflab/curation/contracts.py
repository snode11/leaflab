"""Closed numerical and provenance contracts for cached selection."""
import math
import re

RECIPE_ID = 'stable_disagreement_coverage_v1'
ROLES = ('vlm', 'specialist', 'initialization')


class CurationError(ValueError):
    """A supplied identity or finite numerical contract is invalid."""


def require(condition, message):
    if not condition:
        raise CurationError(message)


def fields(value, names, message):
    require(type(value) is dict and set(value) == set(names), message)


def identifier(value):
    require(type(value) is str and 0 < len(value) <= 512 and value.strip() == value,
            'Nonempty bounded identity required.')
    return value


def sha256(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None,
            'Lowercase SHA-256 identity required.')
    return value


def number(value):
    try:
        valid = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        valid = False
    require(valid, 'Finite non-boolean number required.')
    return float(value)


def identities(values):
    require(type(values) in (list, tuple), 'Identity list or tuple required.')
    result = [identifier(x) for x in values]
    require(len(result) == len(set(result)), 'Duplicate identity is invalid.')
    return result


def members(entries):
    require(type(entries) is list, 'Member list required.')
    result = {}
    for row in entries:
        fields(row, ('item_id', 'image_sha256', 'group_id'), 'Closed member identity required.')
        item = identifier(row['item_id'])
        sha256(row['image_sha256'])
        if row['group_id'] is not None:
            identifier(row['group_id'])
        require(item not in result, 'Duplicate member identity.')
        result[item] = row
    return result


def ranking(ranked_ids, member_ids):
    require(type(ranked_ids) is list, 'Ranked ID list required.')
    ids = identities(ranked_ids)
    require(set(ids) == set(member_ids), 'Ranking must cover exact membership once.')
    return ids


def vector(value, dimensions):
    require(type(value) is list and len(value) == dimensions, 'Matching vector dimensions required.')
    values = [number(x) for x in value]
    length = math.hypot(*values)
    require(math.isfinite(length) and abs(length-1.) <= 1e-5,
            'Nonzero normalized vector required.')
    return values


def encoder_identity(identity):
    fields(identity, ('encoder_id', 'checkpoint_sha256', 'preprocessing_id', 'dimensions'),
           'Closed encoder identity required.')
    identifier(identity['encoder_id']); identifier(identity['preprocessing_id'])
    sha256(identity['checkpoint_sha256'])
    require(type(identity['dimensions']) is int and 1 <= identity['dimensions'] <= 4096,
            'Positive bounded encoder dimensions required.')


def validate_pool(pool):
    fields(pool, ('schema_version', 'recipe_id', 'query_id', 'members', 'ranked_ids',
                  'source_identity', 'index_identity', 'features', 'mmr_lambda'),
           'Closed versioned feature pool required.')
    require(type(pool['schema_version']) is int and pool['schema_version'] == 1,
            'Pool schema version 1 required.')
    require(pool['recipe_id'] == RECIPE_ID, 'Unsupported selector recipe.')
    identifier(pool['query_id'])
    rows = members(pool['members']); ids = ranking(pool['ranked_ids'], rows)
    require(len(ids) <= 60, 'Common pool cannot exceed 60 representatives.')
    require(list(rows) == sorted(rows), 'Membership must be sorted by item ID.')
    hashes = [r['image_sha256'] for r in rows.values()]
    groups = [r['group_id'] for r in rows.values() if r['group_id'] is not None]
    require(len(set(hashes)) == len(hashes) and len(set(groups)) == len(groups),
            'Pool must already be content/group deduplicated.')
    fields(pool['source_identity'], ('manifest_sha256',), 'Closed source identity required.')
    source_sha = sha256(pool['source_identity']['manifest_sha256'])
    index = pool['index_identity']
    fields(index, ('index_id', 'source_manifest_sha256', 'encoders'), 'Closed index identity required.')
    identifier(index['index_id'])
    require(sha256(index['source_manifest_sha256']) == source_sha, 'Source/index identity mismatch.')
    fields(index['encoders'], ROLES, 'All three index encoder identities required.')
    fields(pool['features'], ROLES, 'VLM, specialist and initialization features required.')
    for role in ROLES:
        feature = pool['features'][role]
        fields(feature, ('identity', 'original', 'reflected'), 'Closed two-view feature record required.')
        encoder_identity(feature['identity']); encoder_identity(index['encoders'][role])
        require(feature['identity'] == index['encoders'][role], 'Feature/index encoder identity mismatch.')
        for view in ('original', 'reflected'):
            require(type(feature[view]) is dict and set(feature[view]) == set(ids),
                    'Exact per-view membership required.')
            for value in feature[view].values():
                vector(value, feature['identity']['dimensions'])
    specialist = pool['features']['specialist']['identity']
    initial = pool['features']['initialization']['identity']
    require(specialist['checkpoint_sha256'] != initial['checkpoint_sha256'],
            'Initialization must have a distinct checkpoint identity.')
    require(all(specialist[k] == initial[k] for k in ('encoder_id', 'dimensions', 'preprocessing_id')),
            'Initialization must use the corresponding backbone and preprocessing.')
    require(number(pool['mmr_lambda']) in (.5, .7, .9), 'Explicit permitted MMR lambda required.')
    return ids
