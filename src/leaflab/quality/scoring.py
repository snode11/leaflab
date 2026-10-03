"""Pure arithmetic over explicitly attributed judgments; never automatic truth."""
from collections import Counter
from functools import wraps
import re


class QualityError(ValueError):
    """Malformed or conflicting pilot evidence."""


def require(condition, message):
    if not condition:
        raise QualityError(message)


def checked(function):
    @wraps(function)
    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (KeyError, TypeError, AttributeError, IndexError) as exc:
            raise QualityError('Malformed quality evidence fields.') from exc
    return call


def text(value):
    require(type(value) is str and bool(value.strip()), 'Nonempty text required.')
    return value


def sequence(value):
    require(type(value) is list, 'JSON list required.')
    return value


def identity(row):
    text(row['item_id']); text(row['group_id'])
    require(type(row['image_sha256']) is str and re.fullmatch('[0-9a-f]{64}', row['image_sha256']), 'Invalid image identity.')


def panel_authority(panel):
    alias = None
    if 'membership' in panel:
        alias = []
        for m in sequence(panel['membership']):
            require(m['collection_id'] == 'source', 'Only source membership allowed.')
            alias.append(dict(item_id=m['id'], image_sha256=m['image_sha256'], group_id=m['group_id']))
    members = sequence(panel['members']) if 'members' in panel else sequence(alias)
    require(len(members) == 580, 'Exactly580 source members required.')
    for m in members: identity(m)
    require(len({m['item_id'] for m in members}) == 580, 'Duplicate source item.')
    if alias is not None:
        require(len(alias) == 580 and {m['item_id']:(m['image_sha256'],m['group_id']) for m in members} ==
                {m['item_id']:(m['image_sha256'],m['group_id']) for m in alias}, 'Membership aliases conflict.')
    queries = sequence(panel['queries'])
    require([q['query_id'] for q in queries] == [f'Q{i:02}' for i in range(1, 13)], 'Exact ordered12 queries required.')
    for q in queries:
        text(q['text'])
        require(bool(sequence(q['predicates'])), 'Observable predicates required.')
        for predicate in q['predicates']: text(predicate)
    return {m['item_id']: m for m in members}, queries


@checked
def score_retrieval(slots, judgments):
    sequence(slots); sequence(judgments)
    expected = {(f'Q{i:02}', c, r) for i in range(1, 13) for c in ('R', 'B') for r in range(1, 6)}
    keys = []
    bindings = {}
    for s in slots:
        require(type(s['rank']) is int, 'Rank must be exact int.')
        keys.append((s['query_id'], s['condition'], s['rank']))
        require(s['status'] in ('returned', 'missing', 'error'), 'Invalid slot status.')
        if s['status'] == 'returned':
            identity(s); text(s['judgment_id'])
            binding = (s['query_id'], s['image_sha256'])
            require(s['judgment_id'] not in bindings or bindings[s['judgment_id']] == binding, 'Judgment identity conflict.')
            bindings[s['judgment_id']] = binding
        else:
            require(all(s[k] is None for k in ('item_id', 'image_sha256', 'group_id', 'judgment_id')), 'Failed slot cannot carry invented evidence.')
    require(len(keys) == 120 and set(keys) == expected, 'Exact120 unique rank slots required.')
    require(len(set(bindings.values())) == len(bindings), 'Query/content must share one judgment.')
    by_id = {}
    for j in judgments:
        text(j['judgment_id'])
        require(j['judgment_id'] in bindings and j['judgment_id'] not in by_id, 'Unknown/duplicate judgment.')
        require(j['status'] in ('pending', 'locked'), 'Invalid judgment status.')
        if j['status'] == 'locked':
            require(j['category'] in ('relevant', 'irrelevant', 'ambiguous', 'unavailable'), 'Invalid relevance category.')
            text(j['attribution']); text(j['reason'])
        else:
            require(j.get('category') is None, 'Pending judgment cannot assert a category.')
        by_id[j['judgment_id']] = j
    pending = sorted(jid for jid in bindings if jid not in by_id or by_id[jid]['status'] != 'locked')
    rows = []
    for i in range(1, 13):
        row = {'query_id': f'Q{i:02}'}
        for condition in ('R', 'B'):
            selected = [s for s in slots if s['query_id'] == row['query_id'] and s['condition'] == condition]
            counts = Counter()
            for s in selected:
                category = s['status'] if s['status'] != 'returned' else by_id.get(s['judgment_id'], {}).get('category') or 'pending'
                counts[category] += 1
            available = [s for s in selected if s['status'] == 'returned' and by_id.get(s['judgment_id'], {}).get('category') not in (None, 'unavailable')]
            row[condition] = dict(P_at_5=None if counts['pending'] else counts['relevant']/5,
                counts={k: counts[k] for k in ('relevant','irrelevant','ambiguous','unavailable','missing','error','pending')},
                unique_content_at_5=len({s['image_sha256'] for s in available})/5,
                unique_groups=len({s['group_id'] for s in available}), failed_slots=counts['missing']+counts['error'])
        row['delta'] = None if any(row[c]['P_at_5'] is None for c in ('R', 'B')) else row['R']['P_at_5']-row['B']['P_at_5']
        rows.append(row)
    return dict(complete=not pending, pending_ids=pending, per_query=rows,
        macro_P_at_5=None if pending else {c: sum(r[c]['P_at_5'] for r in rows)/12 for c in ('R', 'B')},
        mean_delta=None if pending else sum(r['delta'] for r in rows)/12,
        attribution='Provisional AI-assisted analyst-rated pilot')


@checked
def score_captions(panel, caption_records):
    members, _ = panel_authority(panel)
    cases = sequence(panel['caption_cases']); records = sequence(caption_records)
    ids = [f'C{i:02}' for i in range(1, 7)]
    require([c['case_id'] for c in cases] == ids and [r['case_id'] for r in records] == ids, 'Exactly six ordered caption cases required.')
    require(len({c['image_sha256'] for c in cases}) == 6 and len({c['group_id'] for c in cases}) == 6, 'Distinct caption content/groups required.')
    rows = []; pending = []
    for case, record, atom_count in zip(cases, records, (5,5,6,5,5,5)):
        identity(case)
        require(case['item_id'] in members, 'Caption case outside source.')
        require(all(case[k] == members[case['item_id']][k] == record[k] for k in ('item_id','image_sha256','group_id')), 'Caption identity conflict.')
        atoms = sequence(case['atoms'])
        require([a['atom_id'] for a in atoms] == [f'A{i}' for i in range(1, atom_count+1)], 'Fixed atom IDs/count differ.')
        required = {}
        for atom in atoms:
            components = sequence(atom['components'])
            require(bool(components) and all(type(x) is str and bool(x.strip()) for x in components) and len(set(components)) == len(components), 'Invalid frozen components.')
            required[atom['atom_id']] = set(components)
        require(record['status'] in ('completed','failed','empty','refusal'), 'Invalid caption status.')
        require(type(record['raw_text']) is str, 'Exact raw text required.')
        require(record['judgment_status'] in ('pending','locked'), 'Invalid caption judgment state.')
        require(record['policy_judgment_status'] in ('pending','locked'), 'Explicit policy judgment state required.')
        events = sequence(record['nonfactual_events'])
        event_spans = []; event_ids = set(); event_policies = 0
        require(record['policy_judgment_status'] != 'pending' or not events, 'Pending policy cannot assert event judgments.')
        for event in events:
            eid = text(event['event_id'])
            require(eid not in event_ids, 'Duplicate nonfactual event ID.')
            event_ids.add(eid)
            start, end = event['start'], event['end']
            require(type(start) is int and type(end) is int and 0 <= start < end <= len(record['raw_text']), 'Invalid nonfactual source span.')
            require(record['raw_text'][start:end] == event['text'], 'Nonfactual source text differs.')
            require(all(end <= a or start >= b for a,b in event_spans), 'Overlapping nonfactual source spans.')
            event_spans.append((start,end))
            require(event['kind'] in ('caveat','refusal','advice','other_nonfactual'), 'Invalid nonfactual event kind.')
            require(type(event['policy_violation']) is bool, 'Nonfactual policy flag must be bool.')
            text(event['reason']); text(event['attribution'])
            event_policies += int(event['policy_violation'])
        claims = sequence(record['claims'])
        if record['status'] != 'completed':
            require(not claims, 'Failed/empty/refusal must not fabricate claims.')
        else:
            require(bool(record['raw_text'].strip()), 'Empty text must be classified empty.')
        if record['judgment_status'] == 'pending':
            require(not claims, 'Pending claims cannot assert grounding judgments.')
            pending.append(case['case_id']); rows.append(dict(case_id=case['case_id'], pending=True, coverage=None, support_fraction=None, usefulness=None)); continue
        text(record['attribution'])
        seen = {}; spans = list(event_spans); totals = Counter(); covered = {a: set() for a in required}; policies = event_policies
        for claim in claims:
            cid = text(claim['claim_id']); require(cid not in seen, 'Duplicate claim ID.')
            start, end = claim['start'], claim['end']
            require(type(start) is int and type(end) is int and 0 <= start < end <= len(record['raw_text']), 'Invalid source span.')
            require(record['raw_text'][start:end] == claim['text'], 'Source text differs.')
            require(all(end <= a or start >= b for a,b in spans), 'Overlapping claim spans.')
            spans.append((start,end))
            category = claim['category']; require(category in ('supported','contradicted','unverifiable_or_unclear'), 'Invalid grounding category.')
            require(type(claim['policy_violation']) is bool, 'Policy flag must be bool.')
            coverage = sequence(claim['coverage']); contribution = {}
            for mapping in coverage:
                atom = mapping['atom_id']; require(atom in required, 'Unknown reference atom.')
                components = sequence(mapping['components'])
                require(bool(components) and all(type(x) is str for x in components) and set(components) <= required[atom], 'Unknown reference component.')
                contribution.setdefault(atom, set()).update(components)
            require(category == 'supported' or not contribution, 'Only supported claims can cover atoms.')
            duplicate = claim['duplicate_of']
            if duplicate is not None:
                require(type(duplicate) is str and duplicate in seen and seen[duplicate]['duplicate_of'] is None, 'Duplicate must link prior unique proposition.')
                prior = seen[duplicate]
                require(all(claim[k] == prior[k] for k in ('category','policy_violation','coverage')), 'Duplicate changes judgment.')
            else:
                require(not any(c['text'] == claim['text'] and c['duplicate_of'] is None for c in seen.values()), 'Repeated exact proposition needs duplicate link.')
                totals[category] += 1; policies += int(claim['policy_violation'])
                for atom, components in contribution.items(): covered[atom].update(components)
            seen[cid] = claim
        complete_atoms = [a for a in required if covered[a] == required[a]]
        partial = [a for a in required if covered[a] and covered[a] != required[a]]
        n = sum(totals.values()); support = totals['supported']; coverage = len(complete_atoms)/atom_count
        usefulness = 0 if record['status'] != 'completed' or not support else (1 if coverage < .5 else 2)
        if usefulness and coverage == 1 and not totals['contradicted'] and not totals['unverifiable_or_unclear'] and not policies: usefulness = 3
        if totals['contradicted'] or policies: usefulness = min(usefulness, 1)
        policy_pending = record['policy_judgment_status'] == 'pending'
        if policy_pending:
            pending.append(case['case_id'])
        rows.append(dict(case_id=case['case_id'], pending=policy_pending, status=record['status'], counts={k:totals[k] for k in ('supported','contradicted','unverifiable_or_unclear')},
            N=n, support_fraction=support/n if n else None, contradiction_fraction=totals['contradicted']/n if n else None,
            unverifiable_fraction=totals['unverifiable_or_unclear']/n if n else None, covered_atoms=complete_atoms, partial_atoms=partial,
            atom_denominator=atom_count, coverage=coverage, usefulness=None if policy_pending else usefulness,
            policy_judgment_status=record['policy_judgment_status'], nonfactual_event_count=len(events),
            policy_violations=None if policy_pending else policies))
    total_n = None if pending else sum(r['N'] for r in rows)
    return dict(complete=not pending, pending_cases=pending, cases=rows, total_claims=total_n,
        micro_support=None if pending or not total_n else sum(r['counts']['supported'] for r in rows)/total_n,
        micro_coverage=None if pending else sum(len(r['covered_atoms']) for r in rows)/31,
        mean_coverage=None if pending else sum(r['coverage'] for r in rows)/6,
        penalized_case_support=None if pending else sum(r['support_fraction'] or 0 for r in rows)/6,
        usefulness_counts=None if pending else {str(i):sum(r['usefulness']==i for r in rows) for i in range(4)},
        attribution='Provisional AI-assisted analyst-rated pilot')
