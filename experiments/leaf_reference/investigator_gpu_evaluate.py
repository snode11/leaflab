"""Fixed-budget investigator evidence on bound validation or exposed external panels."""
import hashlib
from pathlib import Path
import re

from .data import LABELS, _items, _check_leakage
from .automatic_data import _validate
from .evaluate import evaluate, write_report
from .investigator_evaluate import METHOD_ID, POLICIES, validate_trace, _summary, _config
from .student_evaluate import _bytes, _json, _canonical

PRODUCER_ID='leaf_investigator_gpu_prediction_v1'
CHECKPOINT_PRODUCER_ID='leaf_investigator_gpu_v1'
# Canonical sorted record bytes from retained automatic_20260922/prepared.
# Image root is deliberately excluded so packaging may relocate it, never the rows.
ITEM_PINS={
    'source':'a607f0963032082c75ba544ed6256b8cd15467b715ef97f4cc2d596ae857e017',
    'validation':'7dc00a0991d2ae8d6d2eb220c6c3df4f736b9893da3a029c07a7bbb27364f689',
    'external':'c839b77872eeff2e4995576dc360a87d25d6750b20414b6d7526f949cc359905'}
COHORT_PIN='b5b85da48a0199766af9607cf10d72c677accc8ee2f2a3e2bed6cec72c5e67f5'
DECISIONS_PIN='3cd79780eec7f26acb40c54ecc266cd2facb6b183543b512d8cac87d87e80464'
PARENT_PIN='8669e7a5eefe01c2f3d6fe8c6e7fefe4bdbde35b50d71e1bcc61b704c515db9a'


def _sha(raw):return hashlib.sha256(raw).hexdigest()


def items_digest(items):
    return _sha(_canonical(sorted(items,key=lambda r:r['image_id'])).encode())


def _digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def validate_device(device):
    if type(device) is not str or re.fullmatch(r'cpu|cuda(?::(?:0|[1-9][0-9]*))?',device) is None:
        raise ValueError('explicit cpu or cuda[:index] required; no fallback')


def validate_real_authority(document,scope):
    admission=document.get('admission',{})
    if (scope not in ITEM_PINS or items_digest(document.get('items',[]))!=ITEM_PINS[scope]
            or document.get('source_cohort_sha256')!=COHORT_PIN
            or admission.get('decisions_sha256')!=DECISIONS_PIN
            or admission.get('parent_manifest_sha256')!=PARENT_PIN):
        raise ValueError('records/organ decisions differ from retained exact leaf cohort')


def _document(path,scope,synthetic):
    raw=_bytes(path);d=_json(raw)
    if (type(synthetic) is not bool or type(d) is not dict or type(d.get('schema_version')) is not int
            or d['schema_version']!=1 or d.get('synthetic') is not synthetic or d.get('labels')!=list(LABELS)
            or d.get('workflow')!='automatic_leaf_whole_image_v1' or d.get('input_kind')!='whole_image'
            or not _digest(d.get('source_cohort_sha256')) or type(d.get('image_root')) is not str or not d['image_root']):
        raise ValueError('matching whole-image source authority required')
    # Portable kit roots are interpreted against the caller's kit working directory.
    root=Path(d['image_root']).absolute()
    if root.resolve()!=root:raise ValueError('image root may not traverse symlinks')
    d['image_root']=str(root);d['items']=_items(d.get('items'),d['image_root'])
    evaluate(d['items'],[]);_check_leakage(d['items'])
    if not synthetic:
        _validate(d,'train' if scope=='source' else 'predict')
        if d['admission']['role']!={'source':'source','validation':'validation','external':'heldout'}[scope]:
            raise ValueError('wrong admitted scope')
        validate_real_authority(d,scope)
    if _bytes(path)!=raw:raise ValueError('manifest changed during admission')
    return d,_sha(raw)


def load_prediction_manifest(manifest_path,*,scope='validation',source_manifest_path=None,synthetic=False):
    """Metadata/path checks only; return (normalized document, exact identities)."""
    if scope not in ('validation','external'):raise ValueError('validation or external scope required')
    d,digest=_document(manifest_path,scope,synthetic);items=d['items']
    if scope=='validation':
        if (any(r['split']!='validation' or r['dataset_id'] not in ('plantseg','plantvillage') for r in items)
                or {r['dataset_id'] for r in items}!={'plantseg','plantvillage'}):
            raise ValueError('exact source validation required')
    else:
        roles={'plantseg':'test','plantcity':'external','imtiaz':'external'}
        if any(r['dataset_id'] not in roles or r['split']!=roles[r['dataset_id']] for r in items) or {r['dataset_id'] for r in items}!=set(roles):
            raise ValueError('exact admitted nonsource roles required')
        if source_manifest_path is None:raise ValueError('external requires checkpoint-bound full source manifest')
    identity=dict(scope=scope,manifest_sha256=digest,population_items_sha256=items_digest(items),
                  source_cohort_sha256=d['source_cohort_sha256'])
    if source_manifest_path is not None:
        source,source_hash=_document(source_manifest_path,'source',synthetic)
        src=source['items']
        if any(r['dataset_id'] not in ('plantseg','plantvillage') or r['split'] not in ('train','validation') for r in src):
            raise ValueError('source must contain training and validation only')
        for split in ('train','validation'):
            if {r['label_id'] for r in src if r['split']==split}!=set(LABELS):raise ValueError('source class support incomplete')
        for key in ('source_cohort','source_cohort_sha256','image_root'):
            if source.get(key)!=d.get(key):raise ValueError('source/target cohort ancestry differs')
        val=[r for r in src if r['split']=='validation']
        if scope=='validation':
            if items!=val:raise ValueError('validation is not exact source subset')
        else:
            for key in ('image_id','group_id','image_sha256'):
                if {r[key] for r in src}&{r[key] for r in items}:raise ValueError('source/external identity overlap')
            _check_leakage(src+items)
        identity.update(source_manifest_sha256=source_hash,validation_items_sha256=items_digest(val))
    else:identity['validation_items_sha256']=items_digest(items)
    return d,identity


def fixed_config(config):
    _config(config)
    if config['manual'] or config['stop_on_nonpositive'] or config['max_steps']!=3:
        raise ValueError('automatic fixed-three-pair comparison only')
    if type(config.get('seed')) is not int or config['seed']<0:raise ValueError('exact nonnegative seed required')


def _read_predictions(path,document,authority,synthetic):
    raw=_bytes(path);side=_bytes(str(path)+'.binding.json');b=_json(side)
    expected=dict(authority,method_id=METHOD_ID,producer_id=PRODUCER_ID,checkpoint_producer_id=CHECKPOINT_PRODUCER_ID,
                  labels=list(LABELS),output_sha256=_sha(raw))
    if (type(b) is not dict or type(b.get('schema_version')) is not int or b['schema_version']!=1
            or b.get('synthetic') is not synthetic or any(b.get(k)!=v for k,v in expected.items())
            or any(not _digest(b.get(k)) for k in ('checkpoint_sha256','source_manifest_sha256'))):
        raise ValueError('completed scoped prediction binding mismatch')
    fixed_config(b.get('config'))
    env=b.get('prediction_environment')
    if type(env) is not dict:raise ValueError('prediction environment required')
    validate_device(env.get('device'))
    if (type(env.get('precision')) is not str or env['precision']!='float32'
            or any(env.get(k) is not False for k in ('amp_enabled','tf32_matmul','tf32_cudnn','cudnn_benchmark'))):
        raise ValueError('explicit FP32/no-AMP/no-TF32 prediction policy required')
    codes=b.get('code_sha256s')
    if type(codes) is not dict or not codes or any(type(k) is not str or not k or not _digest(v) for k,v in codes.items()):
        raise ValueError('producer source hashes required')
    if raw and not raw.endswith(b'\n'):raise ValueError('incomplete JSONL')
    population={r['image_id']:r for r in document['items']};rows={}
    for line in raw.splitlines():
        row=_json(line)
        if type(row) is not dict or type(row.get('image_id')) is not str:raise ValueError('row identity required')
        key=row['image_id']
        if key not in population or key in rows:raise ValueError('duplicate/unknown prediction')
        if (type(row.get('schema_version')) is not int or row['schema_version']!=1
                or row.get('method_id')!=METHOD_ID or row.get('labels')!=list(LABELS) or row.get('synthetic') is not synthetic
                or any(k in row for k in ('label_id','truth','true_label','true_label_id'))
                or any(row.get(k)!=population[key][k] for k in ('dataset_id','split','group_id','image_sha256'))):
            raise ValueError('row authority mismatch')
        if row.get('status')=='error':
            if 'trace' not in row or row['trace'] is not None or type(row.get('error')) is not str or not row['error'].strip():
                raise ValueError('explicit error row required')
        elif row.get('status')=='valid':
            if 'error' not in row or row['error'] is not None:raise ValueError('valid row cannot carry error')
            validate_trace(row.get('trace'))
            if any(row['trace'][k]!=b['config'][k] for k in ('policy','manual','max_steps','stop_on_nonpositive','image_size')):
                raise ValueError('trace differs from fixed comparison config')
        else:raise ValueError('unknown row status')
        rows[key]=row
    return rows,b,dict(predictions=_sha(raw),prediction_binding=_sha(side))


def evaluate_investigator(manifest_path,predictions_path,output_path,*,synthetic=False,scope='validation',source_manifest_path=None):
    d,authority=load_prediction_manifest(manifest_path,scope=scope,source_manifest_path=source_manifest_path,synthetic=synthetic)
    rows,binding,hashes=_read_predictions(predictions_path,d,authority,synthetic);items=d['items'];datasets={}
    for source,split in sorted({(r['dataset_id'],r['split']) for r in items}):
        datasets.setdefault(source,{})[split]=_summary([r for r in items if (r['dataset_id'],r['split'])==(source,split)],rows)
    report=dict(schema_version=1,method_id=METHOD_ID,producer_id=PRODUCER_ID,scope=scope,synthetic=synthetic,
        labels=list(LABELS),population_count=len(items),complete=len(rows)==len(items),comparison_mode='fixed_budget',
        policy=binding['config']['policy'],datasets=datasets,prediction_binding=binding,
        input_sha256=dict(hashes,**authority),
        claim_scope=('selection-exposed source validation; development evidence only' if scope=='validation' else
            'previously exposed project cohort; not new blind confirmation; dataset panels not pooled'),
        denominator_policy='all governed images including errors/missing; inconclusive retains argmax')
    if scope=='validation':report['pooled']=_summary(items,rows)
    write_report(output_path,report);return report
