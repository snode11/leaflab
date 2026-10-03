"""Transfer selection tests; real metadata is read-only, pixels are generated."""
import hashlib
import json
from pathlib import Path

import pytest


def module():
    from experiments.leaf_adaptation_rental import bundle
    return bundle


def test_inventory_hashes_only_selected_files(tmp_path):
    b = module()
    (tmp_path/'chosen').write_bytes(b'leaf')
    (tmp_path/'extra').write_bytes(b'not admitted')
    pin = hashlib.sha256(b'leaf').hexdigest()
    result = b.inventory_files(tmp_path, {'chosen': pin})
    assert result == {'chosen': {'sha256': pin, 'bytes': 4}}


@pytest.mark.parametrize('name', ['../escape', '/absolute', 'a/../b', 'a//b', 'a\\b', 'a\nb', '-option'])
def test_inventory_refuses_unsafe_relative_names(tmp_path, name):
    with pytest.raises(ValueError):
        module().inventory_files(tmp_path, {name: 'a'*64})


def test_inventory_refuses_symlink_and_changed_bytes(tmp_path):
    b = module()
    (tmp_path/'real').write_bytes(b'x')
    (tmp_path/'linked').symlink_to(tmp_path/'real')
    pin = hashlib.sha256(b'x').hexdigest()
    with pytest.raises(ValueError):
        b.inventory_files(tmp_path, {'linked': pin})
    with pytest.raises(ValueError):
        b.inventory_files(tmp_path, {'real': 'a'*64})


def test_real_source_selection_is_exact_training_only():
    b = module()
    root = Path(__file__).resolve().parents[2]
    selection = b.source_images(root)
    assert len(selection) == 580
    assert all(name.startswith(b.IMAGE_ROOT+'/images/') for name in selection)
    # Original admission permits same-content images within the same group;
    # packaging must preserve those original records, not silently deduplicate.
    from experiments.leaf_adaptation.admission import load_prepared
    rows = load_prepared(root/b.PREPARED, b.INVENTORY_SHA)['authority']['records']
    assert selection == {b.IMAGE_ROOT+'/'+r['image_path']: r['image_sha256'] for r in rows}
    assert all(r['split'] == 'train' for r in rows)


def test_manifest_verifier_detects_tampering(tmp_path):
    b = module()
    (tmp_path/'chosen').write_bytes(b'leaf')
    files = b.inventory_files(tmp_path, {'chosen': hashlib.sha256(b'leaf').hexdigest()})
    manifest = {'schema_version': 1, 'files': files, 'total_bytes': 4}
    path = tmp_path/'manifest.json'
    path.write_text(json.dumps(manifest))
    pin = hashlib.sha256(path.read_bytes()).hexdigest()
    assert b.verify_manifest(tmp_path, path, pin)['total_bytes'] == 4
    (tmp_path/'chosen').write_bytes(b'changed')
    with pytest.raises(ValueError):
        b.verify_manifest(tmp_path, path, pin)


def test_disabled_template_has_no_fabricated_resource_authority():
    value = module().disabled_resource_template()
    assert value['execution_authorized'] is False
    assert all(item is None for item in value['resource'].values())


def test_translate_admission_changes_only_paths(tmp_path):
    b = module()
    root = Path(__file__).resolve().parents[2]
    original = json.loads((root/b.ADMISSION).read_bytes())
    changed = b.translated_admission(original, tmp_path)
    assert changed['source_root'] == str(tmp_path/b.ASSET_ROOT/'source')
    assert changed['weights_path'] == str(tmp_path/b.ASSET_ROOT/'dinov2_vits14_pretrain.pth')
    assert {k:v for k,v in changed.items() if k not in {'source_root','weights_path'}} == {
        k:v for k,v in original.items() if k not in {'source_root','weights_path'}}


def test_build_manifest_keeps_originals_without_copying(tmp_path, monkeypatch):
    b = module()
    root = tmp_path/'repo'; root.mkdir()
    (root/'selected').write_bytes(b'leaf')
    pin = hashlib.sha256(b'leaf').hexdigest()
    monkeypatch.setattr(b, 'payload_pins', lambda r: {'selected': pin})
    output = tmp_path/'kit'
    receipt = b.build_manifest(root, output)
    assert receipt['assets_copied'] is False
    assert receipt['total_bytes'] == 4
    assert (output/'payload.rsync-files').read_text() == 'selected\n'
    assert set(p.name for p in output.iterdir()) == {
        'transfer_manifest.json','payload.rsync-files','resource-input.template.json','preparation.json'}
    assert b.verify_manifest(root, output/'transfer_manifest.json', receipt['manifest_sha256'])
    with pytest.raises(ValueError):
        b.build_manifest(root, output)


def config_fixture(tmp_path, monkeypatch):
    import time
    b = module()
    root = tmp_path/'repo'; root.mkdir()
    original = (Path(__file__).resolve().parents[2]/b.ADMISSION).read_bytes()
    path = root/b.ADMISSION; path.parent.mkdir(parents=True); path.write_bytes(original)
    pins = {b.ADMISSION: hashlib.sha256(original).hexdigest()}
    monkeypatch.setattr(b, 'payload_pins', lambda r: pins)
    pack = tmp_path/'kit'; receipt = b.build_manifest(root, pack)
    now = time.time()
    r = dict(started_at=now-1, deadline=now+1000, max_campaign_seconds=1001,
             fit_seconds=100, evaluation_seconds=100, preservation_seconds=100,
             cumulative_ceiling='300', observed_spend='20', outstanding='0',
             reserve='120', hourly_rate='0', storage_transfer='0')
    resource = tmp_path/'resource.json'
    resource.write_text(json.dumps(dict(execution_authorized=False, resource=r)))
    return b, root, pack/'transfer_manifest.json', receipt['manifest_sha256'], resource, original


def test_configure_is_disabled_and_preserves_original(tmp_path, monkeypatch):
    b, root, manifest, pin, resource, original = config_fixture(tmp_path, monkeypatch)
    output = tmp_path/'config'
    receipt = b.configure(root, manifest, pin, output, resource)
    config = json.loads((output/'config.json').read_bytes())
    assert receipt['execution_authorized'] is False
    assert config['execution_authorized'] is False
    assert config['device'] == 'cuda'
    assert not (output/'results').exists()
    assert (root/b.ADMISSION).read_bytes() == original
    assert config['admission_path'] == str(output/'admission.json')
    assert config['admission_sha256'] == hashlib.sha256((output/'admission.json').read_bytes()).hexdigest()
    with pytest.raises(ValueError):
        b.configure(root, manifest, pin, output, resource)


@pytest.mark.parametrize('problem', ['unknown_resource','authority_disagrees','expired','overspend'])
def test_configure_refuses_without_output(tmp_path, monkeypatch, problem):
    b, root, manifest, pin, resource, _ = config_fixture(tmp_path, monkeypatch)
    value = json.loads(resource.read_bytes())
    if problem == 'unknown_resource': value = b.disabled_resource_template()
    if problem == 'authority_disagrees': value['execution_authorized'] = True
    if problem == 'expired': value['resource']['deadline'] = 1
    if problem == 'overspend': value['resource']['observed_spend'] = '300'
    resource.write_text(json.dumps(value))
    output = tmp_path/'no-config'
    with pytest.raises(ValueError):
        b.configure(root, manifest, pin, output, resource)
    assert not output.exists()
