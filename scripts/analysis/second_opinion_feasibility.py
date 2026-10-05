"""Read-only cached second-opinion audit. No inference dependencies or routing fit."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import stat
import sys
import tempfile

LABELS = ('early_blight', 'late_blight', 'leaf_mold')
SOURCES = ('plantcity', 'plantseg', 'imtiaz')
COUNTS = {'plantcity': 842, 'plantseg': 39, 'imtiaz': 59}
COMPACT_CHECKPOINT = 'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad'
DINO_CHECKPOINT = '316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6'
FILES = ('admission.json', 'paired_rows.jsonl', 'summary.json', 'report.md', 'verification.json')
IDENTITY = ('image_id', 'dataset_id', 'group_id', 'image_sha256', 'label_id', 'split')
D = 'outputs/analysis/dino_followup_audit_20260926'
Q = 'outputs/leaf_reference/one_rental_20260923/references'
COHORT = 'b5b85da48a0199766af9607cf10d72c677accc8ee2f2a3e2bed6cec72c5e67f5'
TARGET_ITEMS = 'c839b77872eeff2e4995576dc360a87d25d6750b20414b6d7526f949cc359905'
SOURCE_ITEMS = 'a607f0963032082c75ba544ed6256b8cd15467b715ef97f4cc2d596ae857e017'
QWEN_MODEL = 'Qwen/Qwen3-VL-4B-Instruct'
QWEN_REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'
PROMPT = 'c2f47bd3fb18ea05c9212f291d836064bee769c170a3307f4a3723d73bc1bc4d'
SNAPSHOT = '733f28b23bb889b1c331f19e89b20f5b3c13c2f857baf864472d6bc15825ea36'
ADAPTER = 'dc71828968b20f48967a76a96fb62dc9eb12eca4e8298ac64130bed030cea056'
PREDICTION_PINS = {
    'compact':'9f38d4a3567eb22b5ec6f0207d4c768c3d0a65dafb6783565b544aca49395aa4',
    'dino':'f202b6de94c3c59061d5eb4c3c209df715bd716b97d455c7511715126988cd52',
    'qwen_pretrained':'2ce500bac05d1082bad8cf508067a75aa9cc36445cf73026b2bfaa6a2ec48f9d',
    'qwen_lora':'4468dcc900ef8deb520837169f1db71c45538a7f716bd209b60ded1cb2c2709c'}
QWEN_BINDING_PINS = {
    'qwen_pretrained':'d61f42e30295c1d3c217ad383ef302def6582080e66af8ec7c3500b7494d58ab',
    'qwen_lora':'dac25f8bb1fe4db516e42207c56fc732b1dcf487bb5e82672caaef16a20f6f57'}


class AuditError(ValueError):
    """Evidence or output cannot satisfy the declared audit contract."""


def require(condition, message):
    if not condition:
        raise AuditError(message)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(',', ':'))+'\n').encode('utf-8')


def decode_json(raw):
    def pairs(entries):
        result = {}
        for key, value in entries:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def constant(value):
        raise AuditError('nonfinite JSON constant')
    def finite_float(value):
        number = float(value)
        require(math.isfinite(number), 'nonfinite JSON number')
        return number
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                          parse_constant=constant, parse_float=finite_float)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise AuditError('invalid UTF-8/JSON') from exc


def read_small(path):
    """One bounded descriptor read; no asset paths from document contents followed."""
    path = Path(path).absolute()
    descriptor = None
    try:
        require(path.resolve() == path, 'symlink/noncanonical input path')
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 8*1024*1024,
                'bounded regular input required')
        descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        def identity(s):
            return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(identity(before) == identity(os.fstat(descriptor)), 'input replaced before read')
        chunks = []
        remaining = 8*1024*1024+1
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b''.join(chunks)
        require(len(raw) == before.st_size and identity(before) == identity(os.fstat(descriptor))
                == identity(path.lstat()), 'input changed during read')
        return raw
    except OSError as exc:
        raise AuditError('input read refused: '+str(path)) from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)


def exact_fields(row, expected):
    for key, value in expected.items():
        require(key in row and type(row[key]) is type(value) and row[key] == value,
                'field conflict: '+key)


def digest(value):
    """Accepted producer canonical JSON, without trailing newline."""
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':')).encode())


class Evidence:
    """Memoize precisely named small reads and their provenance, never scan assets."""
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.records = []
        self.cache = {}

    def load(self, relative, expected=None):
        path = Path(relative)
        require(not path.is_absolute() and '..' not in path.parts, 'relative evidence path required')
        if relative not in self.cache:
            raw = read_small(self.root/path)
            if path.suffix == '.jsonl':
                lines = raw.splitlines()
                require(lines and all(line.strip() for line in lines), 'empty JSONL record')
                value = [decode_json(line) for line in lines]
            else:
                value = decode_json(raw)
            self.cache[relative] = (raw, value)
            self.records.append(dict(path=relative, bytes=len(raw), sha256=sha256(raw), expected_sha256=expected,
                verification='retained local provenance' if expected is None else 'exact retained digest match'))
        raw, value = self.cache[relative]
        require(expected is None or sha256(raw) == expected, 'digest conflict: '+relative)
        if expected is not None:
            record = next(r for r in self.records if r['path'] == relative)
            record.update(expected_sha256=expected, verification='exact retained digest match')
        return value


def optional_state(root, relatives):
    present = [os.path.lexists(Path(root)/p) for p in relatives]
    require(not any(present) or all(present), 'partially present optional evidence')
    return 'present' if all(present) else 'missing'


def validate_qwen_binding(binding, condition):
    adapter = ADAPTER if condition == 'qwen_lora' else None
    exact_fields(binding, dict(schema_version=1, method_id='qwen_leaf_lora_v1', synthetic=False,
        condition=condition, labels=list(LABELS), model_id=QWEN_MODEL, model_revision=QWEN_REVISION,
        parser_version='qwen_leaf_exact_v1', prompt_sha256=PROMPT, snapshot_sha256=SNAPSHOT,
        adapter_sha256=adapter, checkpoint_sha256=adapter))


def validate_authority(target, source):
    for document in (target, source):
        exact_fields(document, dict(schema_version=1, synthetic=False, labels=list(LABELS),
            source_cohort_sha256=COHORT, workflow='automatic_leaf_whole_image_v1',input_kind='whole_image'))
    items = target['items']
    require(type(items) is list and len({r['image_id'] for r in items}) == len(items), 'unique target identities required')
    require(Counter(r['dataset_id'] for r in items) == COUNTS, 'fixed source counts required')
    require(digest(sorted(items,key=lambda r:r['image_id'])) == TARGET_ITEMS, 'target item authority digest conflict')
    require(digest(sorted(source['items'],key=lambda r:r['image_id'])) == SOURCE_ITEMS, 'source item authority digest conflict')
    require(Counter(r['split'] for r in source['items']) == {'train':580,'validation':138}, 'source roles changed')
    for row in items:
        require(all(type(row[k]) is str and bool(row[k]) for k in IDENTITY), 'authority string fields required')
        require(row['label_id'] in LABELS and row.get('eligibility') == 'leaf', 'authority label/organ conflict')
        require(row['split'] == ('test' if row['dataset_id']=='plantseg' else 'external'), 'comparison split conflict')
    for key in ('image_id','group_id','image_sha256'):
        require(not {r[key] for r in items}&{r[key] for r in source['items']}, 'source/comparison overlap: '+key)
    return items


def load_qwen(reader, manifest, condition):
    entries = [e for e in manifest['included'] if e['condition'] == condition]
    require(len(entries)==1, 'unique Qwen admission required')
    entry = entries[0]
    names = dict(predictions='predictions.jsonl',binding='predictions.jsonl.binding.json',source='source.json',target='target.json')
    for role, name in names.items():
        require(entry['files'][role] == condition+'/'+name, 'Qwen admission path conflict')
    documents = {role: reader.load(Q+'/'+entry['files'][role],entry['sha256'][role]) for role in names}
    binding = documents['binding']
    validate_qwen_binding(binding,condition)
    require(entry['sha256']['predictions']==PREDICTION_PINS[condition]
            and entry['sha256']['binding']==QWEN_BINDING_PINS[condition], 'Qwen frozen pin conflict')
    exact_fields(binding,dict(output_sha256=entry['sha256']['predictions'],
        source_manifest_sha256=entry['sha256']['source'],manifest_sha256=entry['sha256']['target']))
    return documents, entry['provenance']


def load_compact(reader, authority):
    audit = reader.load(D+'/comparator_audit.json')
    base = D+'/comparator_members/'
    pred = 'results/predictions/cross_source.seed-20260926.jsonl'
    receipt = reader.load(base+pred+'.receipt.json',audit['member_sha256'][pred+'.receipt.json'])
    rows = reader.load(base+pred,PREDICTION_PINS['compact'])
    require(receipt == audit['lineage']['cross_source.seed-20260926'], 'compact receipt/lineage conflict')
    exact_fields(receipt,dict(schema_version=1,synthetic=False,complete=True,arm='cross_source',seed=20260926,
        method_id='leaf_cross_source_runtime_prediction_v1',checkpoint_sha256=COMPACT_CHECKPOINT,
        output_sha256=PREDICTION_PINS['compact'],target_items_sha256=TARGET_ITEMS,
        source_items_sha256=SOURCE_ITEMS,cohort_sha256=COHORT,labels=list(LABELS),images=sum(COUNTS.values())))
    target = reader.load(base+'inputs/heldout.json',receipt['target_manifest_sha256'])
    source = reader.load(base+'inputs/source.json',receipt['source_manifest_sha256'])
    require(validate_authority(target,source) == authority, 'compact/Qwen target item conflict')
    require(audit['member_sha256'][pred] == PREDICTION_PINS['compact'], 'compact member hash conflict')
    return validate_stream(authority,rows,'compact'), audit, receipt


def load_dino(reader, authority):
    provenance = reader.load(D+'/provenance.json')
    pins = provenance['small_member_sha256']
    def member(name):
        return reader.load(D+'/members/'+name,pins[name])
    receipt = member('jobs/predict-20260926-B/receipt.json')
    fit = member('jobs/final-20260926-B/receipt.json')
    seal = member('final_seal.json')
    prepared = member('inputs/prepared.json')
    comparison = member('inputs/retained/comparison.json')
    rows = member('jobs/predict-20260926-B/predictions.jsonl')
    require(pins['jobs/predict-20260926-B/predictions.jsonl']==PREDICTION_PINS['dino'], 'DINO frozen output pin conflict')
    exact_fields(receipt,dict(schema_version=1,complete=True,engineering=False,arm='B',fold=None,
        base_seed=20260926,actual_seed=20260926,method='leaf_dino_followup_v1',stage='predict',
        labels=list(LABELS),checkpoint_sha256=DINO_CHECKPOINT,n_predictions=sum(COUNTS.values())))
    exact_fields(fit,dict(complete=True,engineering=False,arm='B',fold=None,base_seed=20260926,
                          actual_seed=20260926,stage='final',labels=list(LABELS)))
    require(receipt['outputs']['predictions.jsonl']==PREDICTION_PINS['dino'], 'DINO output digest conflict')
    require(receipt['fit_receipt_sha256']==pins['jobs/final-20260926-B/receipt.json']
            ==seal['finals']['final-20260926-B']['receipt_sha256'], 'DINO fit receipt conflict')
    require(fit['outputs']['adapted.pt']==DINO_CHECKPOINT
            ==seal['finals']['final-20260926-B']['outputs']['adapted.pt'], 'DINO selected checkpoint conflict')
    require(digest(seal)==receipt['final_seal_sha256'], 'DINO canonical seal conflict')
    require(digest(prepared['authority'])==receipt['authority_sha256']==fit['authority_sha256']==seal['authority_sha256'], 'DINO authority conflict')
    require(digest(comparison)==receipt['comparison_sha256']==seal['comparison_sha256'], 'DINO comparison digest conflict')
    require(comparison['items']==authority and prepared['comparison']==comparison, 'DINO comparison records conflict')
    require(receipt['prediction_image_ids']==sorted(r['image_id'] for r in authority), 'DINO receipt key set conflict')
    require(receipt['producer_sha256']==fit['producer_sha256'], 'DINO producer lineage conflict')
    return validate_stream(authority,rows,'dino'), reader.load(D+'/comparison_audit.json'), fit, provenance


def normalize_pair(authority, specialist, vlm, specialist_name, vlm_name, pair_id, role):
    result=[]
    for item in sorted(authority,key=lambda r:r['image_id']):
        s, v = specialist[item['image_id']],vlm[item['image_id']]
        sc = s['predicted_label']==item['label_id']
        vc = v['status']=='valid' and v['predicted_label']==item['label_id']
        effective = v['predicted_label'] if v['status']=='valid' else s['predicted_label']
        def case(a,b): return 'both_correct' if a and b else 'harm' if a else 'help' if b else 'neither'
        result.append(dict(image_id=item['image_id'],image_sha256=item['image_sha256'],group_id=item['group_id'],
            source_id=item['dataset_id'],split=item['split'],label_id=item['label_id'],
            specialist_condition=specialist_name,specialist_predicted_label=s['predicted_label'],
            specialist_scores=s['probabilities'],vlm_condition=vlm_name,vlm_status=v['status'],
            vlm_predicted_label=v['predicted_label'],pair_id=pair_id,pair_role=role,
            specialist_correct=sc,vlm_correct_raw=vc,vlm_effective_label=effective,
            vlm_correct_fallback=effective==item['label_id'],paired_case_raw=case(sc,vc),
            paired_case_fallback=case(sc,effective==item['label_id'])))
    return result


def admit_inputs(root):
    reader=Evidence(root)
    manifest=reader.load(Q+'/manifest.json')
    exact_fields(manifest,dict(schema_version=1,synthetic=False,cohort_sha256=COHORT,
                              target_items_sha256=TARGET_ITEMS,source_items_sha256=SOURCE_ITEMS))
    qwen, qprov=load_qwen(reader,manifest,'qwen_pretrained')
    authority=validate_authority(qwen['target'],qwen['source'])
    qrows=validate_stream(authority,qwen['predictions'],'qwen_pretrained')
    compact, reference, compact_receipt=load_compact(reader,authority)
    rows=normalize_pair(authority,compact,qrows,'compact_cross_source_20260926','qwen_pretrained','primary','primary')
    references={'primary':dict(specialist=reference['metrics']['cross_source.seed-20260926'],vlm=reference['metrics']['qwen_pretrained'])}
    omissions=[]
    profiles={'compact':dict(checkpoint_sha256=COMPACT_CHECKPOINT,recipe='single-image ten-view aggregate',
        producer_sha256s=compact_receipt['code_sha256s'],environment=compact_receipt['environment']),
        'qwen_pretrained':dict(model_id=QWEN_MODEL,revision=QWEN_REVISION,prompt_sha256=PROMPT,
            parser='qwen_leaf_exact_v1',snapshot_sha256=SNAPSHOT,profile='historical CUDA/BF16/SDPA/384/greedy32',
            producer_sha256s=qwen['binding']['code_sha256s'])}
    inherited={'qwen_pretrained':qprov,'compact_archive_sha256':reference['inherited_archive_sha256']}
    dino_paths=tuple(D+'/members/jobs/predict-20260926-B/'+name for name in ('predictions.jsonl','receipt.json'))
    if optional_state(root,dino_paths)=='present':
        dino, dr, fit, dp=load_dino(reader,authority)
        rows+=normalize_pair(authority,dino,qrows,'dino_B_20260926','qwen_pretrained','secondary','secondary')
        references['secondary']=dict(specialist=dr['metrics']['B-20260926'],vlm=reference['metrics']['qwen_pretrained'])
        profiles['dino']=dict(checkpoint_sha256=DINO_CHECKPOINT,recipe=fit['recipe'],
                              preprocessing=fit['preprocess_identity'],producer_sha256s=fit['producer_sha256'])
        inherited['dino_archive_sha256']=dp['inherited_archive_sha256']
    else:
        omissions.append(dict(pair='secondary',reason='prediction/receipt absent; no substitution'))
    lora_paths=tuple(Q+'/qwen_lora/'+name for name in ('predictions.jsonl','predictions.jsonl.binding.json','source.json','target.json'))
    if optional_state(root,lora_paths)=='present':
        lora,lp=load_qwen(reader,manifest,'qwen_lora')
        require(validate_authority(lora['target'],lora['source'])==authority,'LoRA authority conflict')
        lr=validate_stream(authority,lora['predictions'],'qwen_lora')
        rows+=normalize_pair(authority,compact,lr,'compact_cross_source_20260926','qwen_lora','sensitivity','descriptive_sensitivity')
        references['sensitivity']=dict(specialist=reference['metrics']['cross_source.seed-20260926'],vlm=reference['metrics']['qwen_lora'])
        profiles['qwen_lora']=dict(profiles['qwen_pretrained'],adapter_sha256=ADAPTER)
        inherited['qwen_lora']=lp
    else:
        omissions.append(dict(pair='sensitivity',reason='complete LoRA bundle absent'))
    admission=dict(schema_version=1,method='cached_second_opinion_v1',work_date='2026-10-04',
        labels=list(LABELS),source_counts=COUNTS,pairs=list(references),omissions=omissions,
        inputs=reader.records,profiles=profiles,inherited_archive_evidence=inherited,
        exposure='940 previously exposed comparison; no independent test claim',
        source_roles=dict(train=580,exposed_validation=138),target_items_sha256=TARGET_ITEMS,
        feature_availability=dict(specialist_original_scores='present',qwen_confidence='not emitted',
            source_specialist_oof='historically retained; not re-audited for selector training',
            matched_qwen_source='unestablished',external_perturbations='unestablished',
            live_mps_parity='unverified',latency='unknown'))
    # Reference values are retained only for independent downstream reconciliation.
    admission['reference_metrics']=references
    return admission,tuple(rows)


def validate_stream(authority, rows, kind):
    require(type(rows) in (list, tuple), 'prediction sequence required')
    originals = {r['image_id']: r for r in authority}
    require(len(originals) == len(authority), 'duplicate authority identity')
    result = {}
    for row in rows:
        require(type(row) is dict and type(row.get('image_id')) is str, 'prediction object required')
        key = row['image_id']
        require(key in originals and key not in result, 'duplicate/extra prediction identity')
        original = originals[key]
        fields = IDENTITY if kind in ('compact', 'dino') else tuple(k for k in IDENTITY if k != 'label_id')
        exact_fields(row, {k: original[k] for k in fields})
        if kind in ('compact', 'dino'):
            expected = dict(labels=list(LABELS))
            if kind == 'compact':
                expected.update(schema_version=1, method_id='leaf_cross_source_runtime_prediction_v1',
                                synthetic=False, arm='cross_source', seed=20260926,
                                checkpoint_sha256=COMPACT_CHECKPOINT)
            else:
                expected.update(arm='B', base_seed=20260926, actual_seed=20260926,
                                fold=None, status='valid')
                require(row.get('invalid_reason') in (None, ''), 'DINO invalid reason')
            exact_fields(row, expected)
            p = row.get('probabilities')
            tolerance = 1e-5 if kind == 'compact' else 1e-6
            require(type(p) is list and len(p) == 3 and all(type(x) in (int, float)
                    and math.isfinite(x) and 0 <= x <= 1 for x in p), 'finite ordered scores required')
            require(abs(sum(p)-1) <= tolerance and row.get('predicted_label') ==
                    LABELS[max(range(3), key=p.__getitem__)], 'normalization/argmax conflict')
        else:
            require(kind in ('qwen_pretrained', 'qwen_lora'), 'unknown VLM condition')
            exact_fields(row, dict(schema_version=1, method_id='qwen_leaf_lora_v1', synthetic=False,
                                   condition=kind, parser_version='qwen_leaf_exact_v1'))
            status, raw, label = row.get('status'), row.get('raw_text'), row.get('predicted_label')
            require(type(raw) is str and status in ('valid', 'invalid', 'error'), 'Qwen status/raw required')
            parsed = raw if raw in LABELS else None
            require((status == 'valid' and parsed is not None and label == parsed) or
                    (status != 'valid' and parsed is None and label is None), 'Qwen exact parser/status conflict')
        result[key] = row
    require(set(result) == set(originals), 'missing prediction; complete join required')
    return result


def ratio(numerator, denominator):
    return numerator/denominator if denominator else None


def metrics(truth, predictions):
    matrix = [[0]*4 for _ in LABELS]
    for actual, predicted in zip(truth, predictions):
        require(actual in LABELS and predicted in (*LABELS, None), 'metric label invalid')
        matrix[LABELS.index(actual)][LABELS.index(predicted) if predicted is not None else 3] += 1
    classes = {}
    for i, label in enumerate(LABELS):
        tp = matrix[i][i]
        support = sum(matrix[i])
        fp = sum(r[i] for r in matrix)-tp
        fn = support-tp
        classes[label] = dict(support=support, tp=tp, fp=fp, fn=fn,
                              precision=ratio(tp, tp+fp), recall=ratio(tp, support),
                              f1=ratio(2*tp, 2*tp+fp+fn))
    f1s = [v['f1'] for v in classes.values()]
    correct = sum(matrix[i][i] for i in range(3))
    return dict(n=len(truth), correct=correct, accuracy=ratio(correct, len(truth)),
                macro_f1=None if None in f1s else sum(f1s)/3,
                per_class=classes, confusion_matrix=matrix,
                prediction_columns=[*LABELS, 'invalid_or_error'])


def fraction_record(value):
    return dict(numerator=value.numerator, denominator=value.denominator, value=float(value))


def budget_row(n, correct, help_n, harm_n, k):
    require(type(k) is int and 0 <= k <= n and n > 0, 'invalid call count')
    gain = Fraction(k, n)*(help_n-harm_n)
    return dict(k=k, oracle_correct=correct+min(k, help_n),
                oracle_accuracy=(correct+min(k, help_n))/n,
                random_expected_gain=fraction_record(gain),
                random_expected_correct=fraction_record(correct+gain),
                random_expected_accuracy=fraction_record((correct+gain)/n))


def summarize_pair(rows):
    require(bool(rows), 'nonempty population required')
    truth = [r['label_id'] for r in rows]
    specialist = [r['specialist_predicted_label'] for r in rows]
    s = [a == b for a, b in zip(truth, specialist)]
    statuses = Counter(r['vlm_status'] for r in rows)
    require(set(statuses) <= {'valid', 'invalid', 'error'}, 'invalid status')
    result = dict(n=len(rows), n_groups=len({(r['source_id'], r['group_id']) for r in rows}),
                  status_counts={k:statuses[k] for k in ('valid', 'invalid', 'error')})
    for convention in ('raw', 'fallback'):
        predictions = [r['vlm_predicted_label'] if r['vlm_status'] == 'valid'
                       else (r['specialist_predicted_label'] if convention == 'fallback' else None) for r in rows]
        v = [a == b for a, b in zip(truth, predictions)]
        cells = dict(both_correct=0, help=0, harm=0, neither=0)
        for a, b in zip(s, v):
            cells['both_correct' if a and b else 'harm' if a else 'help' if b else 'neither'] += 1
        require(sum(cells.values()) == len(rows) and sum(v)-sum(s) == cells['help']-cells['harm'],
                'paired arithmetic conflict')
        budgets = []
        for b in (Fraction(0), Fraction(1,20), Fraction(1,10), Fraction(1,5), Fraction(2,5), Fraction(1)):
            k = (b.numerator*len(rows))//b.denominator
            budgets.append(dict(budget=fraction_record(b), **budget_row(len(rows),sum(s),cells['help'],cells['harm'],k)))
        result[convention] = dict(cases=cells, specialist=metrics(truth,specialist), vlm=metrics(truth,predictions),
            help_per_specialist_error=ratio(cells['help'],len(rows)-sum(s)),
            harm_per_specialist_correct=ratio(cells['harm'],sum(s)),
            fallback_attempts=0 if convention == 'raw' else statuses['invalid']+statuses['error'], budgets=budgets)
    disagreements = sum(r['vlm_status']=='valid' and r['vlm_predicted_label']!=r['specialist_predicted_label'] for r in rows)
    result['disagreement'] = dict(valid_label_disagreements=disagreements,
        valid_pair_denominator=statuses['valid'], valid_pair_rate=ratio(disagreements,statuses['valid']),
        all_row_valid_disagreement_rate=disagreements/len(rows),
        invalid_or_error=statuses['invalid']+statuses['error'],
        invalid_or_error_rate=(statuses['invalid']+statuses['error'])/len(rows))
    return result


def render_outputs(admission, rows, summary, verification):
    payloads = {'admission.json':json_bytes(admission),
                'paired_rows.jsonl':b''.join(json_bytes(r) for r in rows),
                'summary.json':json_bytes(summary)}
    payloads['report.md'] = render_report(admission, summary).encode('utf-8')
    receipt = dict(verification, output_hashes={name:dict(bytes=len(raw),sha256=sha256(raw))
                                               for name, raw in payloads.items()})
    payloads['verification.json'] = json_bytes(receipt)
    return payloads


def render_report(admission, summary):
    lines=['# Cached second-opinion feasibility audit', '',
        'Work date: '+admission.get('work_date','2026-10-04')+'. Owner: Member C.', '',
        'Retrospective/exploratory analysis of exposed comparison data. No learned policy, new inference, '
        'threshold selection, significance claim or deployment result.', '',
        '## Conditions and denominators', '',
        'Primary: fixed Compact cross_source/20260926 versus pretrained Qwen3-VL-4B. '
        'Secondary: plain DINO B/20260926 versus the same Qwen. Sensitivity: fixed Compact versus '
        'Qwen4B LoRA, descriptive only. Source authority remains 580 train / 138 exposed validation; '
        'neither is used to fit anything here. Complete comparison: PlantCity 842, PlantSeg 39, Imtiaz 59.', '',
        'Each admitted pair uses the full authority. Raw invalid/error Qwen is incorrect; operational '
        'fallback retains the specialist on that attempted call. Missing evidence is not an invalid prediction.', '',
        '## Source-first paired results', '',
        '| Pair | Scope | N | Specialist correct | Qwen raw correct | Both | Help | Harm | Neither | Invalid/error | Fallback correct |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for pair, result in summary.get('pairs',{}).items():
        for scope,panel in [*result['sources'].items(),('pooled (secondary)',result['pooled'])]:
            raw=panel['raw'];c=raw['cases']
            lines.append(f"| {pair} | {scope} | {panel['n']} | {raw['specialist']['correct']} | {raw['vlm']['correct']} | {c['both_correct']} | {c['help']} | {c['harm']} | {c['neither']} | {panel['disagreement']['invalid_or_error']} | {panel['fallback']['vlm']['correct']} |")
    lines+=['','## Accuracy and fixed-three-class macro-F1','','Values below are fractions, not percentages. Pooled and equal-source summaries are secondary.', '',
        '| Pair | Scope | Specialist accuracy | Specialist macro-F1 | Qwen accuracy | Qwen macro-F1 | Fallback accuracy | Fallback macro-F1 |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    def show(v):return 'null' if v is None else f'{v:.6f}'
    for pair,result in summary.get('pairs',{}).items():
        for scope,p in [*result['sources'].items(),('pooled',result['pooled'])]:
            a,b,c=p['raw']['specialist'],p['raw']['vlm'],p['fallback']['vlm']
            lines.append('| '+pair+' | '+scope+' | '+' | '.join(show(x) for x in (a['accuracy'],a['macro_f1'],b['accuracy'],b['macro_f1'],c['accuracy'],c['macro_f1']))+' |')
        equal=result['equal_source']
        lines.append('| '+pair+' | equal-source mean | '+' | '.join(show(v) for v in (
            equal['raw']['specialist_accuracy'],equal['raw']['specialist_macro_f1'],equal['raw']['vlm_accuracy'],
            equal['raw']['vlm_macro_f1'],equal['fallback']['vlm_accuracy'],equal['fallback']['vlm_macro_f1']))+' |')
    lines+=['','## Fixed call budgets: oracle and random expectations','',
        'Oracle uses truth to select only help cases, with **at most k** calls; it is unattainable and not a macro-F1 bound. '
        'Random is the analytic **exact-k** uniform-routing expectation, not an experiment. All attempted calls count, including invalid fallback. '
        'Tables show expected/upper-bound correct counts; no latency or compute equivalence is inferred.', '',
        '| Pair | Scope | Convention | Budget | k | Oracle correct | Random expected correct |',
        '| --- | --- | --- | ---: | ---: | ---: | ---: |']
    for pair,result in summary.get('pairs',{}).items():
        for scope,p in [*result['sources'].items(),('pooled',result['pooled'])]:
            for convention in ('raw','fallback'):
                for b in p[convention]['budgets']:
                    lines.append(f"| {pair} | {scope} | {convention} | {b['budget']['value']:g} | {b['k']} | {b['oracle_correct']} | {b['random_expected_correct']['value']:.6f} |")
    lines+=['','## Decision packet','']
    primary=summary.get('pairs',{}).get('primary')
    if primary:
        c=primary['pooled']['raw']['cases']
        lines.append(f"The fixed primary pair has {c['help']} help and {c['harm']} raw harm cases on this exposed panel. "+
            ('Zero primary help: no headroom for this fixed pair here; do not switch expert/seed to manufacture it.' if not c['help'] else
             'Positive oracle headroom supports only a development decision packet—not evidence that a selector can learn it or that Qwen should always be called.'))
    lines+=['','Follow-on (optional, not executed): establish authenticated matched source Qwen predictions and '
        'a leakage-safe nested/purged or disjoint calibration design before one benefit-versus-harm estimator. '
        'Require frozen cost/feature/baseline controls and new approved validation. No training or automatic app routing is part of finished Stage 1.', '',
        '## Sources and verification', '',
        '`admission.json` contains each consumed relative input path, current small-file SHA/size, expected digest '
        'and verification level; `paired_rows.jsonl` is the full auditable row basis. `summary.json` contains support, '
        'confusion matrices, class metrics, status counts, rates, source and equal-source summaries. '
        '`verification.json` binds all four outputs and actual generated/static evidence. '
        'Archive verification and checkpoint identity are inherited; no archives/weights were opened. '
        'Matching original per-condition/per-source metrics are reconciled, not three-seed averages.', '',
        '## Limitations', '',
        '- Previously exposed 940 cases; no new untouched test, confidence interval, p-value, learnability or generalization claim.',
        '- Imtiaz has only one leaf-mold truth case; sparse supports and source imbalance limit interpretation.',
        '- Every zero-denominator ratio is null here. Fixed-three-class macro-F1 is null if a class F1 is undefined. '
        'Historical reports used zero for undefined class F1; all three real-domain truth classes are present, so domain metrics reconcile without that difference.',
        '- Source OOF availability does not certify unbiased selector development. Matched source Qwen and full external perturbation streams remain unestablished.',
        '- Historical CUDA/BF16/SDPA Qwen is not live MPS/FP16/eager parity; total latency stays unknown. '
        'Compact internal ten-view processing is not the app perturbation panel.',
        '- Oracle/random tables are accounting bounds/expectations; no new model accuracy, fit, native timing or resource use occurred.', '',
        '## Rubric, self-review and files changed', '',
        'Supports experimental discussion and reproducibility; no novelty/grade/publication guarantee. '
        'Self-review: complete admissions, fixed identities, separate raw/fallback accounting, null denominators, '
        'source-specific metrics and exact budget identities checked. Changes are the scoped helper/test in the '
        'isolated checkout and these five new audit files; original evidence/producers and app are unchanged.', '',
        '## Next handoff', '',
        'Main Supervisor integrates this completed Stage 1 audit and routes the single existing Statistics combined review. '
        'All optional follow-on models, fits, features, acquisition and resource decisions remain outside this completion.','']
    return '\n'.join(lines)


def summarize_all(rows):
    result=dict(schema_version=1,retrospective_exposed=True,learned_policy_evaluated=False,
                confirmatory_inference=False,latency=None,pairs={})
    for pair in dict.fromkeys(r['pair_id'] for r in rows):
        selected=tuple(r for r in rows if r['pair_id']==pair)
        sources={s:summarize_pair(tuple(r for r in selected if r['source_id']==s))
                 for s in SOURCES if any(r['source_id']==s for r in selected)}
        equal={}
        for convention in ('raw','fallback'):
            equal[convention]={}
            for condition in ('specialist','vlm'):
                for metric in ('accuracy','macro_f1'):
                    values=[v[convention][condition][metric] for v in sources.values()]
                    equal[convention][condition+'_'+metric]=None if None in values else sum(values)/len(values)
        result['pairs'][pair]=dict(role=selected[0]['pair_role'],sources=sources,
            pooled=summarize_pair(selected),equal_source=equal,
            equal_source_definition='arithmetic mean of source metrics, not counts or a global budget allocation')
    return result


def reconcile_metrics(panels, expected, condition):
    for source,panel in panels.items():
        got=panel['raw'][condition];reference=expected[source]
        for key in ('correct','accuracy','macro_f1'):
            value=reference[key]
            require((got[key] is None and value is None) or
                    (got[key] is not None and value is not None and abs(got[key]-value)<=1e-12),
                    'historical metric conflict: '+source+'/'+condition+'/'+key)
        if 'confusion' in reference:
            require(got['confusion_matrix']==reference['confusion'], 'historical confusion conflict')


def publish_outputs(output, payloads):
    require(set(payloads) == set(FILES), 'exact five output files required')
    output = Path(output).absolute()
    require(output.parent.resolve() == output.parent and output.parent.is_dir(), 'real existing output parent required')
    require(not os.path.lexists(output), 'output already exists; refusing overwrite')
    claim = output.parent/('.'+output.name+'.lock')
    fd = None
    try:
        fd = os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        require(not os.path.lexists(output), 'output appeared during claim')
        staging = Path(tempfile.mkdtemp(prefix='.'+output.name+'-', dir=output.parent))
        for name in FILES:
            with (staging/name).open('xb') as stream:
                stream.write(payloads[name]); stream.flush(); os.fsync(stream.fileno())
        require(not os.path.lexists(output), 'output appeared before publication')
        os.rename(staging, output)
    except OSError as exc:
        raise AuditError('publication failed; owned staging may remain') from exc
    finally:
        if fd is not None:
            os.close(fd)
            claim.unlink()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--work-date',choices=['2026-10-04'],required=True)
    parser.add_argument('--verification-evidence',required=True)
    args=parser.parse_args(argv)
    try:
        require(not os.path.lexists(args.output),'output already exists')
        evidence=decode_json(args.verification_evidence.encode())
        require(type(evidence) is dict and type(evidence.get('focused')) is dict
                and type(evidence['focused'].get('passed')) is int and evidence['focused']['passed']>0
                and type(evidence.get('static')) is dict and evidence['static'].get('passed') is True,
                'actual focused/static evidence required')
        admission,rows=admit_inputs(args.input_root)
        summary=summarize_all(rows)
        for pair,refs in admission['reference_metrics'].items():
            for condition in ('specialist','vlm'):
                reconcile_metrics(summary['pairs'][pair]['sources'],refs[condition],condition)
        admission.pop('reference_metrics')
        summary['historical_reconciliation']='PASS: selected seed/condition source correct, accuracy, macro-F1 and confusion'
        source=Path(__file__).absolute()
        test=source.parents[2]/'tests/analysis/test_second_opinion_feasibility.py'
        verification=dict(schema_version=1,work_date=args.work_date,python=platform.python_version(),
            command_evidence=evidence,code_sha256={source.name:sha256(read_small(source)),test.name:sha256(read_small(test))},
            admission='PASS',paired_equations='PASS',historical_reconciliation='PASS',
            determinism='two in-memory renders equal; generated two-destination test',
            limits='No image/model/archive access; checkpoint/archive integrity inherited, no native or new-test claim')
        payloads=render_outputs(admission,rows,summary,verification)
        require(payloads==render_outputs(admission,rows,summary,verification),'nondeterministic render')
        publish_outputs(args.output,payloads)
        for name in FILES:
            require(read_small(args.output/name)==payloads[name],'published output mismatch: '+name)
        print(json.dumps(dict(status='complete',files=list(FILES),pairs=admission['pairs'],rows=len(rows))))
        return 0
    except (AuditError,KeyError,TypeError,ValueError) as exc:
        print('Audit refused: '+str(exc),file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
