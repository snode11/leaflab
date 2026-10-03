"""Deterministic neutral presentation, with authority joins kept separate."""
from copy import deepcopy
import math
import random

from .scoring import checked, panel_authority, require, sequence


@checked
def build_pool(panel, retrieval_jobs):
    members, queries = panel_authority(panel)
    jobs = {}
    for job in sequence(retrieval_jobs):
        qid = job['query_id']
        require(qid in {q['query_id'] for q in queries} and qid not in jobs, 'Unknown/duplicate query job.')
        require(job['status'] in ('completed','failed','missing'), 'Invalid query job status.')
        results = sequence(job['results'])
        require(job['status'] == 'completed' or not results, 'Failed query cannot carry successful results.')
        for result in results:
            require(result['item_id'] in members, 'Result outside frozen source.')
            member = members[result['item_id']]
            for k in ('image_sha256','group_id'):
                require(k not in result or result[k] == member[k], 'Returned source identity differs.')
            similarity = result.get('similarity')
            require(similarity is None or (type(similarity) in (int,float) and math.isfinite(similarity)), 'Nonfinite score.')
        jobs[qid] = job
    slots = []; pool = []; mapping = {}
    for i, query in enumerate(queries):
        qid = query['query_id']; job = jobs.get(qid, dict(status='missing', results=[]))
        random_ids = random.Random(20261001+i).sample(sorted(members), 5)
        require('random_ordered_ids' not in query or query['random_ordered_ids'] == random_ids, 'Frozen random IDs differ from exact seed procedure.')
        query_slots = []
        for condition in ('R','B'):
            results = job['results'][:5] if condition == 'R' else [dict(item_id=x) for x in random_ids]
            for rank in range(1,6):
                result = results[rank-1] if rank <= len(results) else None
                member = members[result['item_id']] if result else None
                slot = dict(query_id=qid, condition=condition, rank=rank,
                    status='returned' if member else ('error' if job['status']=='failed' else 'missing'),
                    item_id=member['item_id'] if member else None, image_sha256=member['image_sha256'] if member else None,
                    group_id=member['group_id'] if member else None, judgment_id=None,
                    similarity=result.get('similarity') if condition=='R' and result else None)
                query_slots.append(slot)
        contents = sorted({s['image_sha256'] for s in query_slots if s['status']=='returned'})
        random.Random(20261002+i).shuffle(contents)
        for number, sha in enumerate(contents,1):
            jid = f'{qid}-J{number:02}'
            matching = [s for s in query_slots if s['image_sha256']==sha]
            for s in matching: s['judgment_id']=jid
            pool.append(dict(judgment_id=jid, query_id=qid, text=query['text'], predicates=deepcopy(query['predicates'])))
            mapping[jid] = dict(image_sha256=sha, item_ids=sorted({s['item_id'] for s in matching}),
                slots=[dict(query_id=qid,condition=s['condition'],rank=s['rank']) for s in matching])
        slots.extend(query_slots)
    return dict(slots=slots,pool=pool,mapping=mapping)
