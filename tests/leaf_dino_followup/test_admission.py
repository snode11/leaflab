"""Metadata-only input trust boundaries, no pretrained models or pixels."""
import hashlib
import importlib
import json
import sys

import pytest


def module():
    spec = importlib.util.find_spec('experiments.leaf_dino_followup.admission')
    assert spec is not None, 'follow-up authenticated admission is not implemented'
    return importlib.import_module(spec.name)


def write(path, value):
    raw = json.dumps(value, sort_keys=True).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def test_pinned_json_rejects_changed_bytes_and_duplicate_keys(tmp_path):
    m = module(); path = tmp_path/'input.json'
    pin = write(path, {'schema_version': 1})
    assert m.read_pinned_json(path, pin) == {'schema_version': 1}
    path.write_text('{"schema_version":2}')
    with pytest.raises(ValueError, match='identity'):
        m.read_pinned_json(path, pin)
    raw = b'{"x":1,"x":2}'; path.write_bytes(raw)
    with pytest.raises(ValueError, match='duplicate'):
        m.read_pinned_json(path, hashlib.sha256(raw).hexdigest())


def test_inventory_is_closed_and_checks_each_member(tmp_path):
    m = module(); names = ('inputs/a.json', 'jobs/b.json')
    pins = {name: write(tmp_path/name, {'name': name}) for name in names}
    inv = tmp_path/'history_inventory.json'; sha = write(inv, pins)
    raw, actual = m.read_member_inventory(tmp_path, sha, names)
    assert set(raw) == set(names) and actual == pins
    (tmp_path/names[0]).write_text('{}')
    with pytest.raises(ValueError, match='identity'):
        m.read_member_inventory(tmp_path, sha, names)
    sha = write(inv, {**pins, 'extra.json': 'a'*64})
    with pytest.raises(ValueError, match='closed'):
        m.read_member_inventory(tmp_path, sha, names)


@pytest.mark.parametrize('name', ['../escape', '/absolute', 'a/../x', 'a\\b', './a', 'a\nb'])
def test_inventory_rejects_unsafe_member_names(tmp_path, name):
    m = module(); sha = write(tmp_path/'history_inventory.json', {name:'a'*64})
    with pytest.raises(ValueError):
        m.read_member_inventory(tmp_path, sha, (name,))


def test_pinned_json_rejects_symlink(tmp_path):
    m = module(); target = tmp_path/'target.json'; pin = write(target, {})
    path = tmp_path/'link.json'; path.symlink_to(target)
    with pytest.raises(ValueError):
        m.read_pinned_json(path, pin)


def test_fresh_metadata_import_does_not_import_torch():
    import subprocess
    code = "import sys; import experiments.leaf_dino_followup.admission; assert 'torch' not in sys.modules"
    assert module()
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_pure_archive_admission_rejects_incomplete_set_before_decode():
    m = module()
    assert hasattr(m, 'validate_input_members'), 'streamed provenance validator missing'
    with pytest.raises(ValueError, match='closed'):
        m.validate_input_members({}, {})


def test_pure_archive_admission_checks_top_level_pins_before_decode():
    m = module()
    assert hasattr(m, 'input_names'), 'exact metadata inventory missing'
    members = {name:b'{}' for name in m.input_names()}
    config = {k:'a'*64 for k in ('inventory_sha256','history_inventory_sha256',
                                'comparison_sha256','admission_sha256')}
    with pytest.raises(ValueError, match='identity'):
        m.validate_input_members(config, members)


@pytest.fixture(scope='module')
def retained_metadata():
    from pathlib import Path
    from experiments.leaf_adaptation_rental import bundle as old
    from experiments.leaf_dino_followup.bundle import HISTORY_ROOT, COMPARISON
    root=Path(__file__).resolve().parents[2]
    if not (root/HISTORY_ROOT/'history_inventory.json').is_file():
        pytest.skip('retained twelve-member historical metadata absent')
    config=dict(prepared_root=str(root/old.PREPARED),inventory_sha256=old.INVENTORY_SHA,
        history_root=str(root/HISTORY_ROOT),
        history_inventory_sha256=hashlib.sha256((root/HISTORY_ROOT/'history_inventory.json').read_bytes()).hexdigest(),
        comparison_path=str(root/COMPARISON),comparison_sha256=module().COMPARISON_SHA256,
        admission_path=str(root/old.ADMISSION),admission_sha256=old.ADMISSION_SHA)
    members={n:Path(p).read_bytes() for n,p in module().input_paths(config).items()}
    return config,members


def test_retained_pure_and_file_metadata_paths_agree(retained_metadata):
    config,members=retained_metadata;m=module()
    pure=m.validate_input_members(config,members);disk=m.load_inputs(config)
    disk.pop('input_paths')
    assert pure==disk and len(members)==23
    assert len(pure['authority']['records'])==580 and len(pure['comparison']['items'])==940
    assert {k:len(v) for k,v in pure['history']['streams'].items()}=={'B-20260926':580,'R-20260926':580}
    assert pure['prior_archive_sha256']==m.PRIOR_ARCHIVE_SHA256


@pytest.mark.parametrize('fault',['comparison_rebound','history_rebound','source_corrupt','missing_history'])
def test_real_metadata_cannot_rebind_its_fixed_trust_roots(retained_metadata,fault):
    config,members=retained_metadata;config=dict(config);members=dict(members);m=module()
    if fault=='comparison_rebound':
        value=json.loads(members['comparison.json']);value['items'][0]['label_id']='forged'
        members['comparison.json']=json.dumps(value).encode()
        config['comparison_sha256']=hashlib.sha256(members['comparison.json']).hexdigest()
    elif fault=='history_rebound':
        name=next(iter(m.HISTORY_PINS));members['history/'+name]+=b' '
        pins=json.loads(members['history/history_inventory.json'])
        pins[name]=hashlib.sha256(members['history/'+name]).hexdigest()
        members['history/history_inventory.json']=json.dumps(pins).encode()
        config['history_inventory_sha256']=hashlib.sha256(members['history/history_inventory.json']).hexdigest()
    elif fault=='source_corrupt':
        name=next(n for n in members if n.startswith('source/') and not n.endswith('incumbent_inventory.json'))
        members[name]+=b' '
    else:members.pop('history/'+next(iter(m.HISTORY_PINS)))
    with pytest.raises(ValueError):m.validate_input_members(config,members)
