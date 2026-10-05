"""Dependency accounting only: never measured routed-policy latency."""
from .features import VIEWS


def policy_dependencies(policy):
    if 'T' in policy:
        return tuple((m,v) for m in ('compact','dino') for v in VIEWS)
    if policy == 'transform':
        return tuple(('compact',v) for v in VIEWS)
    if 'D+A' in policy or policy == 'disagreement':
        return (('compact','original'),('dino','original'))
    return (('compact','original'),)


def sum_components(values):
    values = tuple(values)
    return dict(observed_seconds=sum(v for v in values if v is not None),
                complete=all(v is not None for v in values),missing=sum(v is None for v in values))


def replay_costs(data, decisions):
    records = {(r.key.image_id,r.key.model,r.key.view):r for r in data.production}
    loads = {r.load_id:r for r in data.collection.loads}
    writes = {e['attempt_id']:e['write_seconds'] for e in data.collection.timing_events}
    grouped = {}
    for d in decisions:
        grouped.setdefault((d['policy'],d['budget']), []).append(d)
    estimates = []
    for (policy,budget),ds in sorted(grouped.items()):
        used = []
        groups = {}
        for d in ds:
            dependencies = list(policy_dependencies(policy))
            if d['called']:
                dependencies.append(('qwen','original'))
            selected = [records[d['image_id'],m,v] for m,v in dependencies]
            used.extend(selected)
            groups.setdefault((d['source'],d['group_id']), []).extend(selected)
        used_loads = sorted({r.load_id for r in used})
        components = {name:sum_components(writes.get(r.attempt_id,r.timing[name]) if name == 'write'
                                         else r.timing[name] for r in used)
                      for name in ('read','prepare','transfer','predict','decode_parse','write','cleanup')}
        estimates.append(dict(policy=policy,budget=budget,attempts=len(used),loads=len(used_loads),
            dispatch_wall=sum_components(r.timing['total'] for r in used),components=components,
            session_load=sum_components(loads[i].elapsed_seconds for i in used_loads),
            session_cleanup=sum_components(loads[i].cleanup_seconds for i in used_loads),
            router_seconds=None,complete=False,
            source_groups=[dict(source=s,group_id=g,attempts=len(rs),
                                dispatch_wall=sum_components(r.timing['total'] for r in rs))
                           for (s,g),rs in sorted(groups.items())]))
    return dict(cost_kind='estimated_component_replay',native_latency=False,success_gate=False,
        assumptions='One serial resident session per used frozen model/fold; hypothetical routing, not a measured schedule. '
                    'Dispatch wall and component breakdown are alternatives, never summed. Router cost is unmeasured. '
                    'Cold repeats excluded from policy estimates; all attempts/loads remain in collection cost.',
        collection=dict(attempts=len(data.collection.attempts),cold_attempts=len(data.cold),
                        loads=len(data.collection.loads),elapsed_seconds=data.collection.elapsed_seconds),
        policies=estimates)
