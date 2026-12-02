"""Generated paired records only; no retained pixels, archives, or runtimes."""
import copy
import hashlib
import importlib
import json

import pytest

from leaflab.storage.errors import StorageError

LABELS = ['early_blight', 'late_blight', 'leaf_mold']
PANELS = [('plantcity', 842), ('plantseg', 39), ('imtiaz', 59)]
BASE = 'outputs/leaf_reference/one_rental_20260923/references'


def module():
    return importlib.import_module('leaflab.inspector.evidence')


def generated():
    members = []
    for source, count in PANELS:
        for i in range(count):
            members.append(dict(image_id=f'{source}-{i:04d}', image_sha256=hashlib.sha256(f'{source}-{i}'.encode()).hexdigest(),
                                group_id=f'{source}-group-{i}', dataset_id=source,
                                split='test' if source == 'plantseg' else 'external',
                                label_id=LABELS[i % 3], eligibility='leaf', image_path=f'images/{source}-{i}.jpg'))
    streams = []
    # First five cases in each source: improvement, regression, stable correct,
    # stable wrong, and invalid->correct. All remaining cases are correct.
    for condition in ('qwen_pretrained', 'qwen_lora'):
        stream = []
        for member in members:
            i = int(member['image_id'].rsplit('-', 1)[1])
            correct = i not in ((0, 3, 4) if condition == 'qwen_pretrained' else (1, 3))
            label = member['label_id'] if correct else LABELS[(LABELS.index(member['label_id'])+1) % 3]
            invalid = i == 4 and condition == 'qwen_pretrained'
            stream.append(dict(schema_version=1, synthetic=False, condition=condition,
                               method_id='qwen_leaf_lora_v1', parser_version='qwen_leaf_exact_v1',
                               **{k: member[k] for k in ('image_id', 'image_sha256', 'group_id', 'dataset_id', 'split')},
                               status='invalid' if invalid else 'valid', predicted_label=None if invalid else label,
                               raw_text='unmapped raw text' if invalid else label,
                               **({'reason': 'unmapped'} if invalid else {})))
        streams.append(stream)
    return members, streams


def provenance():
    return module()._provenance_template()


def snapshot():
    members, streams = generated()
    return module()._build_snapshot(members, *streams, provenance())


def test_transition_and_full_denominator_oracles():
    m = module()
    for values, expected in {(False, True): 'improved', (True, False): 'regressed',
                             (True, True): 'still_correct', (False, False): 'still_incorrect'}.items():
        assert m.classify_valid_pair(*values) == expected
    assert m.classify_status_pair('invalid', 'valid', False, True) == 'unresolved'
    data = snapshot()
    from leaflab.inspector.contracts import validate_snapshot
    assert validate_snapshot(data) is None
    for source in data['sources']:
        n = source['count']
        assert source['outcomes'] == dict(improved=1, regressed=1, still_correct=n-4, still_incorrect=1, unresolved=1)
        assert source['before']['correct'] == n-3 and source['after']['correct'] == n-2
        assert source['before']['invalid'] == 1 and source['after']['invalid'] == 0
        assert source['after']['accuracy']-source['before']['accuracy'] == pytest.approx(1/n)
    unresolved = [r for r in data['rows'] if r['outcome'] == 'unresolved']
    assert all(r['before']['raw_text'] == 'unmapped raw text' and r['before']['reason'] == 'unmapped' for r in unresolved)


@pytest.mark.parametrize('defect', ['duplicate', 'missing', 'extra', 'image_sha256', 'group_id', 'dataset_id',
                                  'split', 'condition', 'parser_version', 'predicted_label', 'synthetic', 'labels', 'label_id'])
def test_exact_membership_and_prediction_conflicts_refuse(defect):
    members, streams = generated()
    if defect == 'duplicate': streams[0].append(copy.deepcopy(streams[0][0]))
    elif defect == 'missing': streams[0].pop()
    elif defect == 'extra': streams[0][0]['image_id'] = 'extra'
    elif defect == 'synthetic': streams[0][0][defect] = True
    else: streams[0][0][defect] = 'changed'
    with pytest.raises(StorageError): module()._build_snapshot(members, *streams, provenance())


@pytest.mark.parametrize('defect', ['labels', 'metric', 'outcome', 'count', 'duplicate', 'group', 'status', 'extra',
                                  'bool', 'nonfinite', 'private_provenance'])
def test_snapshot_validation_reconstructs_not_trusts_aggregates(defect):
    from leaflab.inspector.contracts import validate_snapshot
    data = snapshot()
    if defect == 'labels': data['labels'].reverse()
    elif defect == 'metric': data['sources'][0]['before']['macro_f1'] = 1.
    elif defect == 'outcome': data['rows'][0]['outcome'] = 'regressed'
    elif defect == 'count': data['sources'][0]['count'] -= 1
    elif defect == 'duplicate': data['rows'][1] = copy.deepcopy(data['rows'][0])
    elif defect == 'group': data['rows'][0]['group_id'] = ''
    elif defect == 'status': data['rows'][0]['before']['status'] = 'missing'
    elif defect == 'extra': data['rows'][0]['private_path'] = '/home/private'
    elif defect == 'bool': data['sources'][0]['before']['correct'] = True
    elif defect == 'nonfinite': data['sources'][0]['before']['accuracy'] = float('nan')
    else: data['provenance']['private'] = '/Users/private'
    with pytest.raises(StorageError): validate_snapshot(data)


def test_all_three_classes_are_in_macro_f1():
    from leaflab.inspector.contracts import calculate_metrics
    rows = [dict(label_id=LABELS[0], before=dict(status='valid', predicted_label=LABELS[0]))]*4
    assert calculate_metrics(rows, 'before') == dict(accuracy=1., macro_f1=1/3, correct=4, invalid=0)


@pytest.fixture
def admitted(tmp_path, monkeypatch):
    m = module()
    members, streams = generated()
    admission = dict(included=[], synthetic=False, cohort_sha256='a'*64,
                     source_items_sha256='b'*64, target_items_sha256='c'*64)
    target = dict(labels=LABELS, synthetic=False, items=members)
    for condition, stream in zip(('qwen_pretrained', 'qwen_lora'), streams):
        binding = dict(schema_version=1, synthetic=False, condition=condition, method_id='qwen_leaf_lora_v1',
                       model_id=m.MODEL, model_revision=m.REVISION, labels=LABELS, parser_version=m.PARSER,
                       prompt_sha256=m.PROMPT_SHA, adapter_sha256=None if condition.endswith('pretrained') else m.ADAPTER_SHA,
                       snapshot_sha256='d'*64, code_sha256s={'producer.py': 'e'*64})
        payloads = dict(source=b'{"synthetic":false}', target=json.dumps(target).encode(),
                        predictions=('\n'.join(json.dumps(r) for r in stream)+'\n').encode())
        binding.update(manifest_sha256=hashlib.sha256(payloads['target']).hexdigest(),
                       source_manifest_sha256=hashlib.sha256(payloads['source']).hexdigest(),
                       output_sha256=hashlib.sha256(payloads['predictions']).hexdigest())
        payloads['binding'] = json.dumps(binding).encode()
        names = dict(source='source.json', target='target.json', predictions='predictions.jsonl', binding='predictions.jsonl.binding.json')
        files = {k: f'{condition}/{name}' for k, name in names.items()}
        for key, raw in payloads.items():
            path = tmp_path/BASE/files[key]; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        admission['included'].append(dict(condition=condition, files=files,
            sha256={k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
            provenance=dict(producer_receipt_sha256='f'*64, archive_sha256='1'*64, verification_record_sha256='2'*64)))
    path = tmp_path/BASE/'manifest.json'; path.write_text(json.dumps(admission))
    monkeypatch.setattr(m, 'IMPORT_SHA', hashlib.sha256(path.read_bytes()).hexdigest())
    # Substitute only the already-trusted authority lookup, never the file reader.
    # Generated tests retain real path/digest/row checks; production has fixed pins.
    monkeypatch.setattr(m, '_accepted_import', lambda root: (admission, None))
    return m.PairEvidence(tmp_path), tmp_path


def test_adapter_snapshot_copy_and_repo_relative_private_preview(admitted):
    pair, root = admitted
    data = pair.snapshot()
    row = data['rows'][0]
    private = pair.preview_member(row['image_id'])
    assert private == dict(relative_path=module().IMAGE_ROOT+'/images/'+row['image_id'].rsplit('-', 1)[0]+'-0.jpg',
                          image_sha256=row['image_sha256'])
    assert 'relative_path' not in json.dumps(data)
    data['rows'].clear()
    assert len(pair.snapshot()['rows']) == 940
    with pytest.raises(StorageError): pair.preview_member('../outside')


@pytest.mark.parametrize('defect', ['prediction', 'target', 'binding', 'manifest', 'symlink'])
def test_adapter_refuses_changed_pinned_files(admitted, defect):
    pair, root = admitted
    path = root/BASE/'qwen_pretrained/predictions.jsonl'
    if defect == 'manifest': path = root/BASE/'manifest.json'
    elif defect == 'target': path = root/BASE/'qwen_pretrained/target.json'
    elif defect == 'binding': path = root/BASE/'qwen_pretrained/predictions.jsonl.binding.json'
    if defect == 'symlink':
        retained = path.with_name('retained'); path.rename(retained); path.symlink_to(retained)
    else: path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(StorageError): pair.snapshot()


def test_independent_report_authority_not_adjacent_agreement(tmp_path, monkeypatch):
    m = module()
    admission = {'included': [{'condition': 'qwen_pretrained', 'sha256': {'predictions': 'a'*64}}]}
    report = dict(labels=LABELS, reference_admission=admission, dataset_panels={})
    raw_report = json.dumps(report).encode()
    sha = hashlib.sha256(raw_report).hexdigest()
    raw_core = json.dumps(dict(sources=dict(comparison=dict(path=m.REPORT, sha256=sha)))).encode()
    for name, raw in ((m.CORE, raw_core), (m.REPORT, raw_report)):
        path = tmp_path/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    monkeypatch.setattr(m, 'CORE_SHA', hashlib.sha256(raw_core).hexdigest())
    monkeypatch.setattr(m, 'REPORT_SHA', sha)
    assert m._accepted_import(tmp_path) == (admission, {})
    # Editable report and local binding agreement cannot change the trusted pin.
    report['reference_admission']['included'][0]['sha256']['predictions'] = 'b'*64
    (tmp_path/m.REPORT).write_text(json.dumps(report))
    with pytest.raises(StorageError): m._accepted_import(tmp_path)


@pytest.mark.parametrize('value', ['../outside.jpg', '/workspace/private.jpg', 'images/../outside.jpg',
                                 'images/./leaf.jpg', 'images/leaf\x00.jpg', 'images\\leaf.jpg'])
def test_private_member_path_is_canonical_and_contained(value):
    with pytest.raises(StorageError): module()._relative(value)


def test_producer_error_is_preserved_and_not_a_missing_row():
    members, streams = generated()
    streams[0][0].update(status='error', predicted_label=None, raw_text='', reason='producer_timeout')
    data = module()._build_snapshot(members, *streams, provenance())
    row = next(r for r in data['rows'] if r['image_id'] == members[0]['image_id'])
    assert row['outcome'] == 'unresolved'
    assert row['before'] == dict(status='error', predicted_label=None, raw_text='', reason='producer_timeout')
    assert data['sources'][0]['before']['invalid'] == 2


def test_fresh_import_is_model_free_and_socket_free():
    import subprocess
    import sys
    code = '''
import builtins, socket, sys
original = builtins.__import__
forbidden = {'torch','torchvision','transformers','peft','open_clip','numpy','requests','httpx'}
def guarded(name,*args,**kwargs):
    if name.split('.')[0] in forbidden: raise AssertionError(name)
    return original(name,*args,**kwargs)
builtins.__import__ = guarded
def no_socket(*args,**kwargs): raise AssertionError('socket opened')
socket.socket = no_socket
from leaflab.inspector.evidence import PairEvidence
from leaflab.inspector.contracts import validate_snapshot
assert not (forbidden & set(sys.modules))
print('model-free/socket-free import PASS')
'''
    result = subprocess.run([sys.executable, '-B', '-c', code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert 'PASS' in result.stdout
