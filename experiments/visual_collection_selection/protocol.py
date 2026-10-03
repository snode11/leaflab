"""Prospective fixed panel. Readiness is not protocol freeze or execution approval."""
from copy import deepcopy
import re


class ProtocolError(ValueError):
    """Malformed research contract or unavailable required evidence."""


def require(condition, message):
    if not condition:
        raise ProtocolError(message)


AXIS_VALUES = {
    'dominant_color': ['mostly_green', 'mostly_yellow', 'mostly_brown', 'mixed', 'unclear'],
    'mark_size': ['none_visible', 'small_spots', 'broad_patches', 'mixed', 'unclear'],
    'mark_distribution': ['edge', 'interior', 'both', 'none_visible', 'unclear'],
    'leaf_arrangement': ['single', 'multiple', 'unclear'],
}
FAMILY_ROWS = (
    ('green leaves with brown spots', 'brown spots on mostly green leaves', 'mark_size', 'mark_distribution'),
    ('yellow leaves with dark spots', 'yellow areas and dark spots on leaves', 'mark_size', 'mark_distribution'),
    ('leaves with broad brown patches', 'large brown areas on a leaf', 'mark_distribution', 'leaf_arrangement'),
    ('leaves with many small spots', 'small scattered spots across a leaf', 'dominant_color', 'leaf_arrangement'),
    ('leaves with brown edges', 'brown areas along leaf margins', 'dominant_color', 'mark_size'),
    ('leaves with clearly visible veins', 'leaf veins visible across the surface', 'dominant_color', 'mark_distribution'),
    ('one whole leaf in the picture', 'a single leaf with its outline visible', 'dominant_color', 'mark_size'),
    ('several overlapping leaves', 'multiple leaves overlapping in one picture', 'dominant_color', 'mark_size'),
    ('a leaf against a plain background', 'leaves on a mostly uniform background', 'dominant_color', 'mark_size'),
    ('leaves with plants in the background', 'leaves in a natural leafy background', 'dominant_color', 'mark_size'),
    ('a broad leaf with a visible outline', 'a wide leaf with its edges visible', 'dominant_color', 'mark_distribution'),
    ('a close-up with part of the leaf outside the picture', 'a leaf cropped by the image boundary', 'dominant_color', 'mark_size'),
)
CONDITIONS = (
    ('C0', 'openclip_top12', 'rank', 'none'),
    ('C1', 'openclip_mmr', 'lambda*r-(1-lambda)*redundancy', 'original_vlm'),
    ('C2', 'original_specialist_coverage', 'r', 'original_specialist'),
    ('C3', 'stable_specialist_coverage', 'r', 'stable_specialist'),
    ('C4', 'disagreement_without_stability_gate', 'r*(1+disagreement)', 'stable_specialist'),
    ('C5', 'stable_disagreement_coverage_v1', 'r*(1+disagreement*stability)', 'stable_specialist'),
    ('C6', 'initialization_stable_disagreement', 'r*(1+disagreement*stability)', 'stable_initialization'),
    ('C7', 'equal_kernel_fusion', 'r', '0.5*(original_vlm+original_specialist)'),
)


def draft_protocol():
    """New independent dict, with absent human evidence explicitly null/empty."""
    families, tasks = [], []
    for number, row in enumerate(FAMILY_ROWS, 1):
        fid = f'F{number:02}'
        split = 'development' if number in (1, 5, 9) else 'evaluation'
        families.append(dict(id=fid, split=split, queries=list(row[:2]), axes=list(row[2:])))
        for suffix, kind, query in [('t1', 'text', row[0]), ('t2', 'text', row[1]), ('i1', 'image', None)]:
            tasks.append(dict(task_id=f'{fid}-{suffix}', family_id=fid, split=split,
                              query_kind=kind, query=query, anchor_family_id=fid if kind == 'image' else None))
    return dict(schema_version=1, state='draft', protocol_id='visual_collection_selection_v1',
        gallery_scope='source_train_580_exposed', families=families, tasks=tasks,
        axis_values=deepcopy(AXIS_VALUES), conditions=[dict(id=x[0], recipe=x[1], weight=x[2], kernel=x[3]) for x in CONDITIONS],
        constants=dict(gallery_count=580, excluded_validation_count=138, excluded_comparison_count=940,
            pool_maximum=60, requested_count=12, neighbors_maximum=8, views=['original', 'horizontal_reflection'],
            bootstrap_seed=20261002, bootstrap_replicates=10000, bootstrap_rng='Python3.11 random.Random.choices',
            quantile='linear_(N-1)*p', mmr_candidates=[0.5, 0.7, 0.9], mmr_tie_priority=[0.7, 0.9, 0.5],
            precision_margin=0.02, coverage_gain=0.05, minimum_defined_tasks=20,
            primary_comparison=['C5', 'C1'], secondary_comparisons=['C0', 'C3', 'C4', 'C6', 'C7'],
            gallery_image_forwards=3480, source_smoke_forwards=18, maximum_image_forwards=3498,
            text_encodings=24, proposed_seconds=7200, proposed_artifact_bytes=268435456,
            workspace_quota_bytes=2147483648, minimum_free_bytes=16106127360),
        reviewer_ids=[], rater_records=[], manual_record=None, source_record=None,
        anchor_records={f['id']: None for f in families})


def _exact(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(_exact(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_exact(x, y) for x, y in zip(a, b))
    return a == b


def _structure(protocol):
    base = draft_protocol()
    require(type(protocol) is dict and set(protocol) == set(base), 'Exact protocol fields required.')
    mutable = {'state', 'reviewer_ids', 'rater_records', 'manual_record', 'source_record', 'anchor_records'}
    require(all(_exact(protocol[k], base[k]) for k in base if k not in mutable), 'Fixed panel/recipes/constants changed.')
    require(type(protocol['state']) is str and protocol['state'] in ('draft', 'ready_for_freeze'), 'Draft or ready_for_freeze only; never frozen.')
    require(type(protocol['reviewer_ids']) is list and len(protocol['reviewer_ids']) in (0, 2), 'Two reviewer IDs or explicit draft absence.')
    require(all(type(x) is str and x.strip() for x in protocol['reviewer_ids']) and len(set(protocol['reviewer_ids'])) == len(protocol['reviewer_ids']), 'Unique reviewer IDs required.')
    require(type(protocol['rater_records']) is list and len(protocol['rater_records']) in (0, 2), 'Two human rater records or draft absence.')
    require(type(protocol['anchor_records']) is dict and set(protocol['anchor_records']) == set(base['anchor_records']), 'All twelve anchor slots required.')
    for ref in protocol['rater_records'] + [protocol['manual_record'], protocol['source_record']] + list(protocol['anchor_records'].values()):
        if ref is not None:
            require(type(ref) is dict and set(ref) == {'record_ref', 'sha256'}, 'Exact evidence reference fields required.')
            path, sha = ref['record_ref'], ref['sha256']
            require(type(path) is str and path and not path.startswith('/') and '\\' not in path and all(p not in ('', '.', '..') for p in path.split('/')), 'Safe project-relative evidence record required.')
            require(type(sha) is str and re.fullmatch('[0-9a-f]{64}', sha) is not None, 'Evidence SHA256 required.')


def validate_pool(pool, query_identity=None):
    """Assert an already collapsed pool; never build/rank Member A's features."""
    require(type(pool) in (list, tuple) and len(pool) <= 60, 'Pool must contain at most sixty identities.')
    if query_identity is not None:
        # Validate even an empty candidate pool; missing output is not authority.
        validate_pool([query_identity])
    seen = [set(), set(), set()]
    for row in pool:
        require(type(row) is dict and set(row) == {'item_id', 'group_id', 'image_sha256'}, 'Closed selector member fields required; id aliases are not accepted.')
        for index, key in enumerate(('item_id', 'group_id', 'image_sha256')):
            value = row[key]
            require(type(value) is str and bool(value.strip()), 'Nonempty exact identity required.')
            if key == 'image_sha256': require(re.fullmatch('[0-9a-f]{64}', value) is not None, 'Image SHA256 required.')
            require(value not in seen[index], 'Pool contains duplicate item/content/group.')
            seen[index].add(value)
        if query_identity is not None:
            require(all(row[k] != query_identity[k] for k in ('item_id', 'group_id', 'image_sha256')), 'Query/self/content/group must be excluded.')
    return tuple((x['item_id'], x['group_id'], x['image_sha256']) for x in pool)


def validate_protocol(protocol, *, authenticate=None):
    """authenticate(ref) must verify actual retained bytes/SHA and return that record.

    Human flags are documentary attestations, not software proof of participation.
    Main must independently admit genuine records; generated test records never count.
    """
    _structure(protocol)
    if protocol['state'] == 'draft':
        return dict(state='draft', ready_for_freeze=False)
    require(callable(authenticate) and len(protocol['reviewer_ids']) == len(protocol['rater_records']) == 2,
            'Ready requires authenticated source/manual/anchor and human reviewer records.')
    def record(ref, kind):
        require(ref is not None, 'Required human/source evidence record is absent.')
        try:
            value = authenticate(deepcopy(ref))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise ProtocolError('Evidence authentication failed.') from exc
        require(type(value) is dict and value.get('kind') == kind, 'Wrong authenticated evidence kind.')
        return value
    ids = protocol['reviewer_ids']
    for expected, ref in zip(ids, protocol['rater_records']):
        r = record(ref, 'human_reviewer')
        require(r.get('reviewer_id') == expected and r.get('human') is True and r.get('synthetic') is False, 'Genuine human reviewer attestation required.')
    source = record(protocol['source_record'], 'source_gallery')
    require(source.get('source_scope') == 'source_train_580' and type(source.get('members')) is list and len(source['members']) == 580, 'Exact source580 authority required.')
    # Gallery can contain known duplicate groups/bytes, unlike a collapsed query pool.
    members = source['members']; by_id = {}
    for m in members:
        validate_pool([m]); require(m['item_id'] not in by_id, 'Duplicate source ID.'); by_id[m['item_id']] = m
    manual = record(protocol['manual_record'], 'appearance_manual')
    require(manual.get('before_method_outputs') is True and _exact(manual.get('reviewer_ids'), ids)
            and _exact(manual.get('axis_values'), protocol['axis_values']), 'Pre-output reviewed appearance manual required.')
    for family in protocol['families']:
        a = record(protocol['anchor_records'][family['id']], 'human_anchor')
        require(a.get('family_id') == family['id'] and a.get('query') == family['queries'][0]
                and a.get('before_method_outputs') is True and _exact(a.get('reviewer_ids'), ids), 'Anchor must precede outputs and match exact family/reviewers.')
        decisions = a.get('decisions')
        require(type(decisions) is dict and set(decisions) == set(ids), 'Two independent anchor decisions required.')
        chosen = a.get('item_id')
        require(type(chosen) is str and chosen in by_id, 'Anchor must be an admitted source item.')
        prefix = {k for k in by_id if k <= chosen}
        for rid in ids:
            require(type(decisions[rid]) is dict and set(decisions[rid]) in (prefix, set(by_id))
                    and all(type(x) is bool for x in decisions[rid].values()), 'Complete ordered source prefix through anchor required (full source also allowed).')
        eligible = sorted(k for k in prefix if all(decisions[rid][k] for rid in ids))
        require(bool(eligible) and a.get('item_id') == eligible[0], 'Lowest-ID jointly eligible source anchor required.')
        require(all(a.get(k) == by_id[eligible[0]][k] for k in ('group_id', 'image_sha256')), 'Anchor content/group authority conflict.')
    return dict(state='ready_for_freeze', ready_for_freeze=True)
