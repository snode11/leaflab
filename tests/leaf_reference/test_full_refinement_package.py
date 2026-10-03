import hashlib
import importlib
import io
import json
import tarfile

import pytest


def module():
    return importlib.import_module('experiments.leaf_reference.full_refinement_package')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(tmp_path):
    m = module()
    root = 'investigator_gpu_20260923'
    files = {'experiments/leaf_reference/shared.py':b'VALUE = 3\n',
             'data/images/leaf.jpg':b'generated opaque pixels'}
    manifest = dict(schema_version=1, root=root, files={name:dict(bytes=len(raw),sha256=sha(raw)) for name,raw in files.items()})
    files['KIT_MANIFEST.json'] = json.dumps(manifest).encode()
    base = tmp_path/'base.tar.gz'
    with tarfile.open(base,'w:gz') as out:
        for name,raw in files.items():
            info=tarfile.TarInfo(root+'/'+name);info.size=len(raw)
            out.addfile(info,io.BytesIO(raw))
    receipt=dict(schema_version=1,root=root,filename=base.name,sha256=sha(base.read_bytes()),
                 bytes=base.stat().st_size,member_count=len(files),kit_manifest_sha256=sha(files['KIT_MANIFEST.json']))
    (tmp_path/'base.tar.gz.json').write_text(json.dumps(receipt))
    code=tmp_path/'code';leaf=code/'experiments/leaf_reference';leaf.mkdir(parents=True)
    (leaf/'entry.py').write_text('from .shared import VALUE\nfrom . import helper\n')
    (leaf/'shared.py').write_bytes(files['experiments/leaf_reference/shared.py'])
    (leaf/'helper.py').write_text("def code_hashes():\n    return {'unimported.py':'fixture'}\n")
    (leaf/'unimported.py').write_text('VALUE = 4\n')
    scripts=leaf/'full_refinement_rental';scripts.mkdir()
    for name in m.SCRIPT_FILES:
        (scripts/name).write_text('{}\n' if name.endswith('.json') else '# fixture\n')
    return dict(base_archive=base,code_root=code,output_path=tmp_path/'full.tar.gz',
                entry_points=('entry.py',)), files


def test_full_package_preserves_original_members_and_follows_closure(tmp_path):
    m=module();args,old=fixture(tmp_path)
    receipt=m.build_full_kit(**args)
    assert m.verify_full_archive(args['output_path']) == receipt
    with tarfile.open(args['output_path']) as archive:
        names=archive.getnames()
        for name,raw in old.items():
            assert archive.extractfile(m.ROOT+'/'+name).read() == raw
        assert m.ROOT+'/experiments/leaf_reference/unimported.py' in names
        full=json.load(archive.extractfile(m.ROOT+'/FULL_MANIFEST.json'))
        assert full['base_manifest_sha256']==sha(old['KIT_MANIFEST.json'])
        assert len(full['files']) == len(names)-1
        assert len(names) == len(set(names))


@pytest.mark.parametrize('fault',['changed_old_code','missing_dependency','link','existing_output','bad_base_receipt'])
def test_refuse_invalid_sources_and_preserve_existing_outputs(tmp_path,fault):
    m=module();args,_=fixture(tmp_path);leaf=args['code_root']/'experiments/leaf_reference'
    if fault=='changed_old_code': (leaf/'shared.py').write_text('CHANGED = True\n')
    elif fault=='missing_dependency': (leaf/'helper.py').unlink()
    elif fault=='link':
        (leaf/'helper.py').unlink();(leaf/'helper.py').symlink_to(leaf/'shared.py')
    elif fault=='existing_output': args['output_path'].write_bytes(b'owned data')
    else:
        path=tmp_path/'base.tar.gz.json';doc=json.loads(path.read_text());doc['sha256']='0'*64;path.write_text(json.dumps(doc))
    with pytest.raises((ValueError,FileNotFoundError)): m.build_full_kit(**args)
    if fault=='existing_output': assert args['output_path'].read_bytes()==b'owned data'
    else: assert not args['output_path'].exists()
    assert not list(tmp_path.glob('.full-refinement-*'))


def test_verifier_rejects_changed_receipt(tmp_path):
    m=module();args,_=fixture(tmp_path);m.build_full_kit(**args)
    path=tmp_path/'full.tar.gz.json';doc=json.loads(path.read_text());doc['sha256']='0'*64;path.write_text(json.dumps(doc))
    with pytest.raises(ValueError): m.verify_full_archive(args['output_path'])


def test_namespace_package_import_includes_imported_module(tmp_path):
    m=module();args,_=fixture(tmp_path)
    entry=args['code_root']/'experiments/leaf_reference/entry.py'
    entry.write_text('from experiments.leaf_reference import helper\n')
    result=m.collect_code(args['code_root'],args['entry_points'])
    assert 'experiments/leaf_reference/helper.py' in result
    assert 'experiments/leaf_reference/unimported.py' in result


def test_module_file_wins_over_same_named_asset_directory(tmp_path):
    m=module();args,_=fixture(tmp_path)
    leaf=args['code_root']/'experiments/leaf_reference'
    (leaf/'shared').mkdir()
    (leaf/'entry.py').write_text('from experiments.leaf_reference.shared import VALUE\n')
    result=m.collect_code(args['code_root'],args['entry_points'])
    assert 'experiments/leaf_reference/shared.py' in result
