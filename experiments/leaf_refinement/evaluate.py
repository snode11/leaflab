"""Source-only exact gates. Pure metadata arithmetic; no model or image access."""
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
import math
import re

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
CELLS = tuple((source, label) for source in ('plantvillage', 'plantseg') for label in LABELS)
ARMS = ('I', 'P', 'A', 'M')
REAL_SUPPORT = (((16,4),(12,3),(12,3)), ((113,96),(113,96),(112,96)),
                ((16,4),(16,4),(16,4)), ((21,20),(21,21),(20,20)),
                ((12,11),(12,12),(11,11)), ((19,15),(19,16),(19,16)))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def identity_digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def prepare_incumbent(members, *, expected_member_hashes):
    """Convert authenticated small retained source/held members, never pixels.

    Callers authenticate the inventory from the retained backup/selection receipt.
    Exactly seven members are consumed; no checkpoint or exposed target is read.
    """
    names = {'inputs/source.json'} | {f'results/cross_source/fold-{f}/{name}'
        for f in range(3) for name in ('receipt.json', 'held_predictions.jsonl')}
    require(type(members) is dict and set(members) == names, 'exact source-only members required')
    for name, raw in members.items():
        require(type(raw) is bytes and len(raw) <= 16_000_000 and
                sha(expected_member_hashes.get(name)) and
                hashlib.sha256(raw).hexdigest() == expected_member_hashes[name], 'retained member digest conflict')
    source = json.loads(members['inputs/source.json'])
    require(source.get('labels') == list(LABELS) and type(source.get('synthetic')) is bool, 'retained source schema')
    source_sha = hashlib.sha256(members['inputs/source.json']).hexdigest()
    original = [r for r in source['items'] if r['split'] == 'train']
    by_id = {r['image_id']: r for r in original}
    require(len(by_id) == len(original), 'duplicate source record')
    assignments, rows, receipts = {}, [], []
    for fold in range(3):
        prefix = f'results/cross_source/fold-{fold}/'
        receipt = json.loads(members[prefix+'receipt.json'])
        predictions = [json.loads(line) for line in members[prefix+'held_predictions.jsonl'].splitlines()]
        require(receipt.get('complete') is True and receipt.get('arm') == 'cross_source'
                and type(receipt.get('fold')) is int and receipt['fold'] == fold,
                'retained fold identity')
        require(receipt.get('source_manifest_sha256') == source_sha
                and receipt['config']['seed'] == 20260926 and receipt['model_seed'] == 20260926+fold,
                'retained source/seed identity')
        require(receipt['outputs']['held_predictions.jsonl'] == expected_member_hashes[prefix+'held_predictions.jsonl'],
                'retained prediction receipt binding')
        held = receipt['held_image_ids']; fit = receipt['fit_image_ids']
        require(len(set(held)) == len(held) and len(set(fit)) == len(fit)
                and set(fit) == set(by_id)-set(held) and set(held) <= set(by_id), 'fit/held membership')
        require(len(predictions) == len(held) and {r['image_id'] for r in predictions} == set(held), 'held denominator')
        for row in predictions:
            key = row['image_id']
            require(key not in assignments and row.get('arm') == 'cross_source'
                    and row.get('synthetic') is source['synthetic'] and row.get('fold') == fold, 'retained prediction identity')
            assignments[key] = fold
            rows.append(row)
        receipts.append(receipt)
    require(set(assignments) == set(by_id), 'incomplete fold partition')
    records = [dict(row, fold=assignments[row['image_id']]) for row in sorted(original,key=lambda r:r['image_id'])]
    authority = dict(schema_version=1, synthetic=source['synthetic'], labels=list(LABELS),
        source_manifest_sha256=source_sha, fold_map_sha256=identity_digest(assignments), records=records)
    expected = dict(producer_sha256=identity_digest([r['code_sha256s'] for r in receipts]),
                    model_recipe_sha256=identity_digest(receipts),
                    retained_member_sha256s={name:expected_member_hashes[name] for name in sorted(names)})
    stream = dict(schema_version=1, synthetic=source['synthetic'], identity=expected,
                  source_manifest_sha256=source_sha, fold_map_sha256=authority['fold_map_sha256'], rows=rows)
    _stream(stream, authority, validate_authority(authority), expected)
    return dict(authority=authority, incumbent=stream, incumbent_identity=expected)


def fraction_record(value):
    return dict(numerator=value.numerator, denominator=value.denominator)


def validate_authority(authority):
    require(type(authority) is dict and authority.get('schema_version') == 1, 'authority schema')
    require(type(authority.get('synthetic')) is bool, 'synthetic flag')
    require(authority.get('labels') == list(LABELS), 'ordered labels')
    require(sha(authority.get('source_manifest_sha256')) and sha(authority.get('fold_map_sha256')), 'authority digests')
    records = authority.get('records')
    require(type(records) is list and records, 'source records')
    by_id, groups, hashes = {}, {}, {}
    for row in records:
        require(type(row) is dict, 'record object')
        require(all(type(row.get(k)) is str and row[k] for k in ('image_id','dataset_id','group_id','label_id')), 'record strings')
        require(row['image_id'] not in by_id and sha(row.get('image_sha256')), 'unique source identity/hash')
        require((row['dataset_id'],row['label_id']) in CELLS and row.get('split') == 'train', 'train-only source cell')
        require(type(row.get('fold')) is int and row['fold'] in (0,1,2), 'exact fold integer')
        signature = (row['label_id'], row['fold'])
        group = (row['dataset_id'], row['group_id'])
        require(groups.setdefault(group,signature) == signature, 'group crosses class/fold')
        if not authority['synthetic']:
            require(hashes.setdefault(row['image_sha256'],group) == group, 'content crosses source groups')
        by_id[row['image_id']] = row
    for cell_index, cell in enumerate(CELLS):
        for fold in range(3):
            selected = [r for r in records if (r['dataset_id'],r['label_id']) == cell and r['fold'] == fold]
            support = (len(selected),len({r['group_id'] for r in selected}))
            require(support[1] >= (1 if authority['synthetic'] else 3), 'missing fold/cell groups')
            if not authority['synthetic']:
                require(support == REAL_SUPPORT[cell_index][fold], 'changed frozen support')
    if not authority['synthetic']:
        require(len(records) == 580 and len(groups) == 452, 'real source denominator')
        require(authority['source_manifest_sha256'] == '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f', 'original source authority')
    return by_id


def _stream(stream, authority, by_id, expected):
    require(type(expected) is dict and expected and all(sha(expected.get(k)) for k in ('producer_sha256','model_recipe_sha256')), 'expected producer/recipe')
    require(type(stream) is dict and stream.get('schema_version') == 1, 'prediction schema')
    require(type(stream.get('synthetic')) is bool and stream['synthetic'] == authority['synthetic'], 'prediction mode')
    require(stream.get('identity') == expected, 'prediction producer/recipe identity')
    for key in ('source_manifest_sha256','fold_map_sha256'):
        require(stream.get(key) == authority[key], 'prediction authority binding')
    rows = stream.get('rows')
    require(type(rows) is list and len(rows) == len(by_id), 'complete prediction denominator')
    result = {}
    for row in rows:
        require(type(row) is dict and type(row.get('image_id')) is str, 'prediction row')
        key = row['image_id']
        require(key in by_id and key not in result, 'duplicate/unknown prediction')
        require(type(row.get('fold')) is int, 'prediction fold type')
        for field in ('image_id','dataset_id','group_id','image_sha256','label_id','split','fold'):
            require(row.get(field) == by_id[key][field], 'prediction '+field)
        require(row.get('labels') == list(LABELS), 'prediction label order')
        values = row.get('probabilities')
        require(type(values) is list and len(values) == 3 and all(number(x) and 0 <= x <= 1 for x in values), 'finite probabilities')
        require(abs(sum(values)-1) <= 1e-6, 'normalized probabilities')
        require(row.get('predicted_label') == LABELS[max(range(3),key=values.__getitem__)], 'argmax/order')
        result[key] = row
    return result


def _metrics(rows, authority):
    cells, fold_cells = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    confusion = [[[0]*3 for _ in range(3)] for _ in range(3)]
    for key,row in rows.items():
        item = authority[key]
        cell = (item['dataset_id'],item['label_id'])
        correct = int(row['predicted_label'] == item['label_id'])
        cells[cell][item['group_id']].append(correct)
        fold_cells[item['fold']][cell][item['group_id']].append(correct)
        confusion[item['fold']][LABELS.index(item['label_id'])][LABELS.index(row['predicted_label'])] += 1
    def score(groups):
        return sum((Fraction(sum(v),len(v)) for v in groups.values()), Fraction())/len(groups)
    scores = [score(cells[cell]) for cell in CELLS]
    folds = [sum((score(fold_cells[f][cell]) for cell in CELLS), Fraction())/6 for f in range(3)]
    f1s = []
    for matrix in confusion:
        f1 = Fraction()
        for k in range(3):
            denominator = sum(matrix[k])+sum(r[k] for r in matrix)
            f1 += Fraction(2*matrix[k][k], denominator) if denominator else 0
        f1s.append(float(f1/3))
    public = dict(sample_count=len(rows),group_count=sum(len(g) for g in cells.values()),
                  equal_cell_mean=fraction_record(sum(scores,Fraction())/6),
                  minimum=fraction_record(min(scores)), cell_scores=[fraction_record(v) for v in scores],
                  fold_equal_cell_means=[fraction_record(v) for v in folds],
                  fold_macro_f1=f1s, mean_fold_macro_f1=sum(f1s)/3,
                  fold_confusion=confusion,
                  support=[dict(dataset_id=c[0],label_id=c[1],images=sum(len(v) for v in cells[c].values()),groups=len(cells[c])) for c in CELLS])
    return public, scores, folds


def comparison_gates(candidate_cells, control_cells, candidate_folds, control_folds,
                     candidate_f1, control_f1, *, ablation=False):
    """Exact count-derived gates; only the macro-F1 comparison has tolerance."""
    require(len(candidate_cells)==len(control_cells)==6 and len(candidate_folds)==len(control_folds)==3, 'gate dimensions')
    require(all(type(x) in (int,Fraction) and 0 <= x <= 1 for values in (candidate_cells,control_cells,candidate_folds,control_folds) for x in values), 'exact bounded gate scores')
    require(number(candidate_f1) and number(control_f1) and 0 <= candidate_f1 <= 1 and 0 <= control_f1 <= 1, 'bounded macro-F1')
    result = dict(gain=(sum(candidate_cells)-sum(control_cells))/Fraction(6) >= Fraction(1 if ablation else 2,100),
                  cell_harm=all(a-b >= -Fraction(2,100) for a,b in zip(candidate_cells,control_cells)),
                  macro_f1=candidate_f1+1e-12 >= control_f1,
                  two_folds=sum(a>b for a,b in zip(candidate_folds,control_folds)) >= 2)
    result['passed'] = result['gain'] and result['cell_harm'] and result['macro_f1'] and (ablation or result['two_folds'])
    return result


def validate_cpu(evidence, expected_model_identities, authority):
    """Reconstruct the initialized-engineering receipt's claims, never trust a bool."""
    by_id=validate_authority(authority)
    require(type(evidence) is dict and type(evidence.get('schema_version')) is int and evidence['schema_version']==1, 'CPU schema')
    fixed=dict(kind='leaf_refinement_cpu_feasibility',stage='initialized_engineering',complete=True,
               device='cpu',threads=2,precision='float32',source_manifest_sha256=authority['source_manifest_sha256'],
               warmups=3,repetitions=20,p95_limit_seconds=5.0,rss_limit_bytes=2147483648)
    for key,value in fixed.items():
        require(type(evidence.get(key)) is type(value) and evidence[key]==value, 'CPU '+key)
    require(type(evidence.get('peak_rss_bytes')) is int and evidence['peak_rss_bytes']>0, 'CPU measured RSS')
    require(type(expected_model_identities) is dict and set(expected_model_identities)=={'P','A','M'}, 'CPU expected graphs')
    examples=evidence.get('examples')
    require(type(examples) is list and len(examples)==12, 'CPU twelve examples')
    # First image of each group, then the first two image IDs in each source/class.
    selected=[]
    for cell in CELLS:
        first={}
        for row in sorted(by_id.values(),key=lambda r:r['image_id']):
            if (row['dataset_id'],row['label_id'])==cell:
                first.setdefault(row['group_id'],row)
        selected.extend(sorted(first.values(),key=lambda r:r['image_id'])[:2])
    expected={r['image_id']:{k:r[k] for k in ('image_id','group_id','dataset_id','label_id','image_sha256')} for r in selected}
    require(all(type(r) is dict and type(r.get('image_id')) is str for r in examples), 'CPU example objects')
    actual={r['image_id']:r for r in examples}
    require(len(actual)==12 and actual==expected, 'CPU deterministic source membership')
    graphs=evidence.get('graphs')
    require(type(graphs) is dict and set(graphs)=={'P','A','M'}, 'CPU graph set')
    result={}
    for arm,graph in graphs.items():
        require(type(graph) is dict and graph.get('model_identity')==expected_model_identities[arm] and type(expected_model_identities[arm]) is dict and expected_model_identities[arm], 'CPU model identity')
        require(number(graph.get('cold_load_seconds')) and graph['cold_load_seconds']>=0, 'CPU cold load')
        cases=graph.get('cases')
        require(type(cases) is list and len(cases)==24, 'CPU 24 mode cases')
        seen=set(); passed=True
        for case in cases:
            require(type(case) is dict, 'CPU case')
            key=(case.get('image_id'),case.get('mode'))
            require(key[0] in expected and key[1] in ('automatic','focus') and key not in seen, 'CPU unique case')
            seen.add(key); timings=case.get('latency_seconds')
            require(type(timings) is list and len(timings)==20 and all(number(x) and x>0 for x in timings), 'CPU twenty timings')
            p95=sorted(timings)[18]; ok=p95<=5
            require(number(case.get('p95_seconds')) and case['p95_seconds']==p95 and type(case.get('passed')) is bool and case['passed']==ok, 'CPU claimed p95/pass')
            passed=passed and ok
        require(type(graph.get('passed')) is bool and graph['passed']==passed, 'CPU graph pass')
        result[arm]=passed and evidence['peak_rss_bytes']<=2147483648
    require(type(evidence.get('passed')) is bool and evidence['passed']==all(result.values()), 'CPU overall pass')
    return result


def evaluate_source(authority, predictions, *, expected_identities, cpu_feasibility):
    """Invalid evidence raises ValueError; a scientific no-go is valid and complete."""
    try:
        by_id=validate_authority(authority)
        require(type(predictions) is dict and set(predictions)==set(ARMS), 'four complete source streams')
        require(type(expected_identities) is dict and set(expected_identities)==set(ARMS), 'four expected identities')
        streams={arm:_stream(predictions[arm],authority,by_id,expected_identities[arm]) for arm in ARMS}
        measured={arm:_metrics(streams[arm],by_id) for arm in ARMS}
        cpu=validate_cpu(cpu_feasibility,{arm:expected_identities[arm]['runtime_identity'] for arm in ('P','A','M')},authority)
        gates={}
        for candidate,control in (('P','I'),('M','I'),('M','P'),('M','A')):
            a,b=measured[candidate],measured[control]
            gates[candidate+'_vs_'+control]=comparison_gates(a[1],b[1],a[2],b[2],a[0]['mean_fold_macro_f1'],b[0]['mean_fold_macro_f1'],ablation=control=='A')
        m=cpu['M'] and all(gates[k]['passed'] for k in ('M_vs_I','M_vs_P','M_vs_A'))
        p=cpu['P'] and gates['P_vs_I']['passed']
        pairs={}
        for candidate,control in (('P','I'),('M','I'),('M','P'),('M','A')):
            counts=Counter()
            for key,item in by_id.items():
                left=streams[control][key]['predicted_label']==item['label_id']
                right=streams[candidate][key]['predicted_label']==item['label_id']
                counts['both_correct' if left and right else 'both_wrong' if not left and not right else 'rescued' if right else 'harmed']+=1
            pairs[candidate+'_vs_'+control]={k:counts[k] for k in ('both_correct','both_wrong','rescued','harmed')}
        result=dict(schema_version=1,complete=True,valid=True,synthetic=authority['synthetic'],
                    outcome='M' if m else 'P' if p else 'no_go',primary_seed=20260926,
                    authority_sha256=identity_digest(authority), input_sha256=identity_digest(dict(predictions=predictions,expected_identities=expected_identities,cpu_feasibility=cpu_feasibility)),
                    metrics={arm:measured[arm][0] for arm in ARMS},gates=gates,cpu_pass=cpu,paired=pairs)
        return json.loads(canonical(result))
    except (KeyError,TypeError,OverflowError) as exc:
        raise ValueError('malformed evaluation evidence') from exc


def summarize_targets(items, streams):
    """Re-use the accepted public metrics, keeping domains and seed units separate."""
    import statistics
    from ..leaf_reference.evaluate import evaluate
    seeds = (20260926,20260927,20260928)
    require(type(streams) is dict, 'target streams required')
    arms = ('P','M') if any(k.startswith('M-') for k in streams) else ('P',)
    require(set(streams)=={f'{a}-{s}' for a in arms for s in seeds}, 'complete frozen final arm/seed set')
    authority = {r['image_id']:r for r in items}
    require(len(authority)==len(items) and items, 'unique target authority')
    converted={}
    for key,rows in streams.items():
        arm,seed=key.split('-'); seen=set(); clean=[]
        require(type(rows) is list and len(rows)==len(items), 'complete paired target denominator')
        for row in rows:
            uid=row.get('image_id')
            require(uid in authority and uid not in seen, 'unique known target ID')
            seen.add(uid)
            for field in ('dataset_id','group_id','image_sha256','label_id','split'):
                require(row.get(field)==authority[uid][field], 'target authority conflict')
            require(row.get('arm')==arm and type(row.get('base_seed')) is int
                    and row['base_seed']==int(seed) and row.get('labels')==list(LABELS), 'target condition identity')
            values=row.get('probabilities')
            require(type(values) is list and len(values)==3 and all(number(x) and 0<=x<=1 for x in values)
                    and abs(sum(values)-1)<=1e-6 and row.get('predicted_label')==LABELS[max(range(3),key=values.__getitem__)],
                    'invalid target score/label')
            clean.append(dict(image_id=uid,status='valid',predicted_label=row['predicted_label']))
        converted[key]=clean
    datasets={}
    for arm in arms:
        reports={str(seed):evaluate(items,converted[f'{arm}-{seed}'],
                  baseline_predictions=converted[f'P-{seed}'] if arm=='M' else None) for seed in seeds}
        for dataset in reports[str(seeds[0])]['sources']:
            values={s:r['sources'][dataset] for s,r in reports.items()}
            summary=dict(seeds=values)
            for metric in ('accuracy','macro_f1'):
                scores=[r[metric] for r in values.values()]
                summary[metric+'_mean']=statistics.mean(scores)
                summary[metric+'_sample_sd']=statistics.stdev(scores)
            datasets.setdefault(dataset,{})[arm]=summary
    return dict(schema_version=1,complete=True,population_count=len(items),datasets=datasets,
                primary_seed=20260926,seed_interpretation='Three optimization seeds; sample SD, not a confidence interval.',
                claim_scope='Previously exposed exploratory comparison; no pooled headline or seed selection.')
