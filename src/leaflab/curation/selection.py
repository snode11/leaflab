"""Deterministic selectors over frozen, normalized numerical features."""
from copy import deepcopy
import math

from .contracts import (identities, members, number, ranking, require, sha256,
                        validate_pool)


def build_pool(entries, ranked_ids, *, maximum=60, exclude_ids=(), exclude_hashes=(), exclude_groups=()):
    """Keep the best ranked representative of each content/group component.

    An excluded query ID also excludes its content and known group. Connected
    duplicate/group components are collapsed before the common 60-item cap.
    Unknown groups (None) never imply that different items belong together.
    """
    rows = members(entries); ranked = ranking(ranked_ids, rows)
    require(type(maximum) is int and 1 <= maximum <= 60, 'Pool maximum must be 1–60.')
    excluded = set(identities(exclude_ids))
    require(excluded <= set(rows), 'Excluded item outside gallery.')
    hashes = {sha256(x) for x in identities(exclude_hashes)}
    groups = set(identities(exclude_groups))
    parent = {k:k for k in rows}; size = {k:1 for k in rows}

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(a, b):
        a, b = find(a), find(b)
        if a == b: return
        if size[a] < size[b]: a, b = b, a
        parent[b] = a; size[a] += size[b]

    by_hash = {}; by_group = {}
    for item, row in rows.items():
        sha, group = row['image_sha256'], row['group_id']
        if sha in by_hash: union(item, by_hash[sha])
        else: by_hash[sha] = item
        if group is not None:
            if group in by_group: union(item, by_group[group])
            else: by_group[group] = item
    blocked = {find(k) for k,r in rows.items() if k in excluded or
               r['image_sha256'] in hashes or r['group_id'] in groups}
    result = []; seen = set()
    for item in ranked:
        component = find(item)
        if component not in blocked and component not in seen:
            result.append(item); seen.add(component)
            if len(result) == maximum: break
    return result


def _cosine(a, b):
    return max(-1., min(1., math.fsum(x*y for x,y in zip(a,b))))


def _neighbors(vectors, ids):
    count = min(8, len(ids)-1)
    return [sorted((j for j in range(len(ids)) if j != i),
                   key=lambda j: (-_cosine(vectors[i], vectors[j]), ids[j]))[:count]
            for i in range(len(ids))]


def _jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b)/len(a | b) if a | b else 1.


def _kernel(original, reflected, n0, n1=None):
    kernel = []
    for i in range(len(original)):
        eligible = set(n0[i]) if n1 is None else set(n0[i]) & set(n1[i])
        row = []
        for j in range(len(original)):
            value = 0.
            if i == j: value = 1.
            elif j in eligible:
                value = max(0., _cosine(original[i], original[j]))
                if n1 is not None:
                    value = min(value, max(0., _cosine(reflected[i], reflected[j])))
            row.append(value)
        kernel.append(row)
    return kernel


def _method(pool, ids, method_id):
    role = 'initialization' if method_id == 'C6' else 'specialist'
    v = pool['features']['vlm']; s = pool['features'][role]
    v0, v1, s0, s1 = [[f[view][k] for k in ids] for f,view in
                     ((v,'original'), (v,'reflected'), (s,'original'), (s,'reflected'))]
    nv0, nv1, ns0, ns1 = [_neighbors(vectors, ids) for vectors in (v0,v1,s0,s1)]
    n = len(ids)
    ranks = [(n-i)/n for i in range(n)]
    disagreement = [1-.5*(_jaccard(nv0[i], ns0[i])+_jaccard(nv1[i], ns1[i])) for i in range(n)]
    stability = [_jaccard(ns0[i], ns1[i]) for i in range(n)]
    weights = list(ranks)
    if method_id == 'C4': weights = [r*(1+d) for r,d in zip(ranks,disagreement)]
    if method_id in ('C5','C6'):
        weights = [r*(1+d*t) for r,d,t in zip(ranks,disagreement,stability)]
    kernel = None; vk = None
    if method_id == 'C2': kernel = _kernel(s0, s1, ns0)
    if method_id in ('C3','C4','C5','C6'): kernel = _kernel(s0, s1, ns0, ns1)
    if method_id == 'C7':
        sk = _kernel(s0, s1, ns0); vk = _kernel(v0, v1, nv0)
        kernel = [[(a+b)/2 for a,b in zip(sr,vr)] for sr,vr in zip(sk,vk)]
    diagnostics = dict(weights=weights, disagreement=disagreement, stability=stability,
                       kernel=kernel, specialist_role=role,
                       specialist_neighbors_original=[[ids[j] for j in neighbors] for neighbors in ns0],
                       specialist_neighbors_reflected=[[ids[j] for j in neighbors] for neighbors in ns1],
                       vlm_original_kernel=vk)
    return diagnostics, v0, ranks


def _choose(ids, count, method_id, diagnostics, v0, ranks, mmr_lambda, locked, excluded):
    selected = [i for i,k in enumerate(ids) if k in locked]
    eligible = [i for i,k in enumerate(ids) if k not in excluded]
    reasons = {i:('manual_lock', None) for i in selected}
    if not selected and eligible:
        selected.append(eligible[0]); reasons[eligible[0]] = ('initial_rank', None)
    while len(selected) < min(count, len(eligible)):
        candidates = [i for i in eligible if i not in selected]
        if method_id == 'C0':
            chosen = candidates[0]; reason, gain = 'original_rank', None
        elif method_id == 'C1':
            def score(i):
                redundancy = max(max(0., _cosine(v0[i],v0[j])) for j in selected)
                return mmr_lambda*ranks[i]-(1-mmr_lambda)*redundancy
            chosen = min(candidates, key=lambda i:(-score(i), i, ids[i]))
            reason, gain = 'mmr_score', score(chosen)
        else:
            weights, kernel = diagnostics['weights'], diagnostics['kernel']
            current = _coverage(selected, weights, kernel)
            gains = {i:_coverage(selected+[i], weights, kernel)-current for i in candidates}
            chosen = min(candidates, key=lambda i:(-gains[i], i, ids[i]))
            reason, gain = 'coverage_marginal_gain', gains[chosen]
        selected.append(chosen); reasons[chosen] = (reason, gain)
    return selected, reasons


def select_collection(pool, *, method_id, count=12, locked_ids=(), excluded_ids=()):
    """Return a detached automatic snapshot and an explicitly marked manual revision.

    Manual locks are seeded in original rank order; excluded items cannot be
    selected. Reference weights/kernel stay frozen over the original pool.
    This function never consumes or changes human ratings or scientific metrics.
    """
    ids = validate_pool(pool)
    require(type(method_id) is str and method_id in tuple(f'C{i}' for i in range(8)), 'Unknown method ID.')
    require(type(count) is int and 1 <= count <= 100, 'Requested count must be 1–100.')
    locked, excluded = set(identities(locked_ids)), set(identities(excluded_ids))
    require((locked | excluded) <= set(ids), 'Manual identity outside common pool.')
    require(not locked & excluded and len(locked) <= count, 'Conflicting or excessive locks.')
    diagnostics, v0, ranks = _method(pool, ids, method_id)
    automatic, _ = _choose(ids, count, method_id, diagnostics, v0, ranks, pool['mmr_lambda'], set(), set())
    selected, reasons = _choose(ids, count, method_id, diagnostics, v0, ranks, pool['mmr_lambda'], locked, excluded)
    modified = bool(locked or excluded)
    return dict(schema_version=1, method_id=method_id, query_id=pool['query_id'],
                pool_ids=list(ids), selected_ids=[ids[i] for i in selected],
                automatic_selected_ids=[ids[i] for i in automatic],
                items=[dict(item_id=ids[i], original_rank=i+1, reason=reasons[i][0],
                            selection_score=reasons[i][1]) for i in selected],
                requested_count=count, returned_count=len(selected), shortage=count-len(selected),
                user_modified=modified, eligible_for_automatic_metrics=not modified,
                manual_edits=dict(locked_ids=[k for k in ids if k in locked],
                                  excluded_ids=[k for k in ids if k in excluded]),
                config=dict(recipe_id=pool['recipe_id'], maximum_pool=60, neighbors=min(8,max(0,len(ids)-1)),
                            mmr_lambda=pool['mmr_lambda']),
                source_identity=deepcopy(pool['source_identity']), index_identity=deepcopy(pool['index_identity']),
                diagnostics=diagnostics)


def coverage(selected, weights, kernel):
    """Directed coverage: sum_i weight_i * max_{j in selected} H[i,j]."""
    _coverage_contract(selected, weights, kernel)
    return _coverage(selected, weights, kernel)


def next_by_marginal_gain(selected, weights, kernel):
    """Choose greatest directed marginal gain; aligned index order breaks ties."""
    _coverage_contract(selected, weights, kernel)
    candidates = [i for i in range(len(weights)) if i not in selected]
    if not candidates: return None
    current = _coverage(selected, weights, kernel)
    return min(candidates, key=lambda i:(-(_coverage(selected+[i],weights,kernel)-current),i))


def _coverage_contract(selected, weights, kernel):
    require(type(weights) is list and type(kernel) is list and type(selected) is list,
            'Aligned numeric lists required.')
    n = len(weights)
    require(len(kernel) == n, 'Square kernel required.')
    for w in weights: require(number(w) >= 0, 'Nonnegative weight required.')
    for row in kernel:
        require(type(row) is list and len(row) == n, 'Square kernel required.')
        for value in row: require(number(value) >= 0, 'Nonnegative kernel required.')
    require(all(type(i) is int and 0 <= i < n for i in selected), 'Selected index outside kernel.')
    require(len(selected) == len(set(selected)), 'Duplicate selected index.')


def _coverage(selected, weights, kernel):
    try:
        value = math.fsum(w*max((row[j] for j in selected), default=0.) for w,row in zip(weights,kernel))
    except OverflowError:
        require(False, 'Coverage overflow.')
    require(math.isfinite(value), 'Finite coverage required.')
    return value
