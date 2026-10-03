"""Only generated selected members, never real weights or campaign outputs."""
import importlib
import tarfile

import pytest


def api():
    return importlib.import_module('experiments.leaf_refinement.export')


def fixture(tmp_path):
    from experiments.leaf_refinement.campaign import file_sha256
    root = tmp_path / 'results'; root.mkdir()
    names = ['source_decision.json', 'protocol.json', 'provenance.json', 'metrics.json',
             'source_predictions.jsonl', 'cpu_feasibility.json', 'head.pt', 'target_predictions.jsonl']
    members = {}
    for name in names:
        path = root / name; path.write_bytes(name.encode())
        members[name] = file_sha256(path)
    (root / 'encoder.pt').write_bytes(b'not selected')
    return root, members


def test_exact_members_deterministic_verified_without_extraction(tmp_path):
    root, members = fixture(tmp_path)
    one, two = tmp_path/'one.tar.gz', tmp_path/'two.tar.gz'
    result = api().export_selected(root, one, members=members, required_members=tuple(members))
    api().export_selected(root, two, members=members, required_members=tuple(members))
    assert one.read_bytes() == two.read_bytes()
    assert api().verify_export(one, result) == result
    with tarfile.open(one) as archive:
        assert archive.getnames() == sorted(members)
    before = one.stat().st_mtime_ns
    assert api().export_selected(root, one, members=members, required_members=tuple(members)) == result
    assert one.stat().st_mtime_ns == before


@pytest.mark.parametrize('bad', ['../escape', '/absolute', 'cache/one.bin', 'encoder.pt', 'optimizer.pt'])
def test_disallowed_member_refused(tmp_path, bad):
    root, members = fixture(tmp_path); members[bad] = 'a'*64
    with pytest.raises(ValueError):
        api().export_selected(root, tmp_path/'out.tar.gz', members=members, required_members=tuple(members))
    assert not (tmp_path/'out.tar.gz').exists()


def test_missing_required_changed_file_and_conflicting_output(tmp_path):
    root, members = fixture(tmp_path)
    with pytest.raises(ValueError):
        api().export_selected(root, tmp_path/'out', members=members, required_members=('missing.json',))
    (root/'head.pt').write_bytes(b'changed')
    with pytest.raises(ValueError):
        api().export_selected(root, tmp_path/'out', members=members, required_members=tuple(members))
    out = tmp_path/'out'; out.write_bytes(b'preserve')
    with pytest.raises(ValueError):
        api().export_selected(root, out, members=members, required_members=tuple(members))
    assert out.read_bytes() == b'preserve'


def test_symlink_and_archive_tamper_refuse(tmp_path):
    root, members = fixture(tmp_path)
    result = api().export_selected(root, tmp_path/'out', members=members, required_members=tuple(members))
    (tmp_path/'out').write_bytes(b'corrupt')
    with pytest.raises(ValueError): api().verify_export(tmp_path/'out', result)
    (root/'head.pt').unlink(); (root/'head.pt').symlink_to(root/'metrics.json')
    with pytest.raises(ValueError):
        api().export_selected(root, tmp_path/'second', members=members, required_members=tuple(members))


def test_small_encoder_references_and_producer_sources_are_preserved(tmp_path):
    from experiments.leaf_refinement.campaign import file_sha256
    root, members = fixture(tmp_path)
    for name in ('encoder_identity.json', 'admission.json', 'cache.py', 'LICENSE'):
        (root/name).write_bytes(b'small provenance only')
        members[name] = file_sha256(root/name)
    result=api().export_selected(root,tmp_path/'out',members=members,required_members=tuple(members))
    assert set(result['files'])==set(members)
