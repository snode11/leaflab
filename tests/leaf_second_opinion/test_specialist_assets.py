"""Tiny generated archives only; never open retained archives or model states."""
import importlib
import io
import json
import os
import stat
import tarfile
import time
from dataclasses import replace
from types import SimpleNamespace

import pytest

from experiments.leaf_second_opinion.contracts import CollectionError, sha


def module():
    name = "experiments.leaf_second_opinion.specialist_assets"
    assert importlib.util.find_spec(name) is not None, "asset implementation missing"
    return importlib.import_module(name)


def tiny_plan(tmp_path, members=None):
    original = json.dumps(dict(source_root="/old/source", weights_path="/old/base", pin="fixed")).encode()
    expected = {"fit/weights.pt": (b"generated-state", "compact/fold-0/selected.pt"),
                "inputs/admission.json": (original, "dino/original_admission.json")}
    archive = tmp_path / "tiny.tar.gz"
    with tarfile.open(archive, "w:gz") as out:
        for name, raw, kind in members or [(n, r, None) for n, (r, _) in expected.items()]:
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            if kind:
                info.type = kind
                info.linkname = "elsewhere"
                info.size = 0
            out.addfile(info, io.BytesIO(raw) if not kind else None)
        info = tarfile.TarInfo("unrelated.txt")
        info.size = 3
        out.addfile(info, io.BytesIO(b"out"))
    sibling = tmp_path / "receipt.json"
    sibling.write_bytes(b'{"complete":true}')
    plan = dict(schema_version=1, archives=[dict(path=str(archive), size=archive.stat().st_size,
        expanded_limit=4096, member_limit=20, members=[dict(name=n, output=p, size=len(r), sha256=sha(r))
        for n, (r, p) in expected.items()])], copies=[dict(path=str(sibling),
        output="compact/fold-0/receipt.json", size=sibling.stat().st_size, sha256=sha(sibling.read_bytes()))],
        original_admission_sha256=sha(original), locators=dict(source_root=str(tmp_path),
        weights_path=str(sibling)))
    return plan, expected


def recover(tmp_path, monkeypatch, members=None):
    assets = module()
    plan, expected = tiny_plan(tmp_path, members)
    monkeypatch.setattr(assets, "describe_specialist_assets", lambda _: plan)
    monkeypatch.setattr(assets.shutil, "disk_usage", lambda _: SimpleNamespace(free=100*2**30))
    return assets, plan, expected


def test_only_selected_members_publish_with_original_and_two_locator_relocation(tmp_path, monkeypatch):
    assets, _, expected = recover(tmp_path, monkeypatch)
    out = tmp_path / "published"
    result = assets.recover_specialist_assets(tmp_path, out, deadline=time.monotonic()+30, cancel=lambda: False)
    assert result["complete"] is True
    for raw, name in expected.values():
        assert (out/name).read_bytes() == raw
    original = json.loads((out/"dino/original_admission.json").read_bytes())
    local = json.loads((out/"dino/local_admission.json").read_bytes())
    assert {k for k in original if original[k] != local[k]} == {"source_root", "weights_path"}
    assert not (out/"unrelated.txt").exists()
    assert (out/"recovery.json").is_file()
    assert not (tmp_path/"published.partial").exists()
    with pytest.raises(CollectionError):
        assets.recover_specialist_assets(tmp_path, out, deadline=time.monotonic()+30, cancel=lambda: False)


@pytest.mark.parametrize("case", ["link", "hardlink", "fifo", "traversal", "duplicate", "missing", "hash", "size"])
def test_invalid_selected_archive_never_publishes(tmp_path, monkeypatch, case):
    original = json.dumps(dict(source_root="/old/source", weights_path="/old/base", pin="fixed")).encode()
    members = [("fit/weights.pt", b"generated-state", None), ("inputs/admission.json", original, None)]
    if case in ("link", "hardlink", "fifo"):
        members[0] = ("fit/weights.pt", b"", dict(link=tarfile.SYMTYPE, hardlink=tarfile.LNKTYPE, fifo=tarfile.FIFOTYPE)[case])
    elif case == "traversal":
        members.append(("../escape", b"x", None))
    elif case == "duplicate":
        members.append(members[0])
    elif case == "missing":
        members.pop(0)
    else:
        members[0] = ("fit/weights.pt", b"x" if case == "size" else b"Xenerated-state", None)
    assets, _, _ = recover(tmp_path, monkeypatch, members)
    with pytest.raises(CollectionError):
        assets.recover_specialist_assets(tmp_path, tmp_path/"published", deadline=time.monotonic()+30, cancel=lambda: False)
    assert not (tmp_path/"published").exists()
    assert (tmp_path/"published.partial").is_dir()


@pytest.mark.parametrize("case", ["cancel", "deadline", "disk", "archive_symlink", "existing_partial"])
def test_preflight_refusals_do_not_publish(tmp_path, monkeypatch, case):
    assets, plan, _ = recover(tmp_path, monkeypatch)
    if case == "disk":
        monkeypatch.setattr(assets.shutil, "disk_usage", lambda _: SimpleNamespace(free=15*2**30))
    if case == "archive_symlink":
        link = tmp_path/"linked.tar.gz"
        link.symlink_to(plan["archives"][0]["path"])
        plan["archives"][0]["path"] = str(link)
    if case == "existing_partial":
        (tmp_path/"published.partial").mkdir()
    with pytest.raises(CollectionError):
        assets.recover_specialist_assets(tmp_path, tmp_path/"published",
            deadline=time.monotonic()+(-1 if case == "deadline" else 30), cancel=lambda: case == "cancel")
    assert not (tmp_path/"published").exists()


def test_expansion_bound_and_changed_archive_are_refused(tmp_path, monkeypatch):
    assets, plan, _ = recover(tmp_path, monkeypatch)
    plan["archives"][0]["expanded_limit"] = 1
    with pytest.raises(CollectionError):
        assets.recover_specialist_assets(tmp_path, tmp_path/"published", deadline=time.monotonic()+30, cancel=lambda: False)


def test_exclusive_publication_preserves_existing_empty_directory(tmp_path):
    assets = module()
    source, target = tmp_path/"staging", tmp_path/"existing"
    source.mkdir(); target.mkdir()
    (source/"owned").write_text("owned")
    with pytest.raises(CollectionError):
        assets._publish(source, target)
    assert source.is_dir() and not list(target.iterdir())


def test_forged_or_synthetic_metadata_cannot_admit(tmp_path, admitted):
    assets = module()
    with pytest.raises(CollectionError):
        assets.admit_specialist_assets(tmp_path, tmp_path, admitted)


def test_small_admission_uses_independent_authority_and_only_two_locators(tmp_path, monkeypatch, admitted):
    assets, _, _ = recover(tmp_path,monkeypatch)
    out = tmp_path/"published"
    assets.recover_specialist_assets(tmp_path,out,deadline=time.monotonic()+30,cancel=lambda:False)
    metadata = replace(admitted,synthetic=False,fold_states=())
    monkeypatch.setattr(assets,"_metadata",lambda _:metadata)
    value = assets.admit_specialist_assets(tmp_path,out,metadata)
    assert value["metadata_admission"] == metadata
    with pytest.raises(CollectionError):
        assets.admit_specialist_assets(tmp_path,out,replace(metadata,admission_sha256="0"*64))
    path = out/"dino/local_admission.json"
    value = json.loads(path.read_bytes()); value["pin"] = "forged"
    path.write_text(json.dumps(value))
    with pytest.raises(CollectionError):
        assets.admit_specialist_assets(tmp_path,out,metadata)


def test_archive_inplace_mutation_is_detected_on_same_descriptor(tmp_path,monkeypatch):
    assets, plan, _ = recover(tmp_path,monkeypatch)
    actual = assets.file_identity
    calls = []
    def identity(path,size=None):
        value = actual(path,size)
        if str(path) == plan["archives"][0]["path"]:
            calls.append(1)
            if len(calls) == 2:
                return (*value[:-1],value[-1]+1)
        return value
    monkeypatch.setattr(assets,"file_identity",identity)
    with pytest.raises(CollectionError):
        assets.recover_specialist_assets(tmp_path,tmp_path/"published",deadline=time.monotonic()+30,cancel=lambda:False)
    assert not (tmp_path/"published").exists()


def test_cancel_checked_while_skipping_unselected_payload(tmp_path,monkeypatch):
    assets, plan, _ = recover(tmp_path,monkeypatch)
    # A large unrelated payload must not block cancellation until its next header.
    archive = tmp_path/"tiny.tar.gz"
    with tarfile.open(archive,"w:gz") as out:
        info = tarfile.TarInfo("unrelated")
        info.size = 2**20
        out.addfile(info,io.BytesIO(b"x"*info.size))
    plan["archives"][0]["size"] = archive.stat().st_size
    plan["archives"][0]["expanded_limit"] = 2**21
    calls = []
    def cancel():
        calls.append(1)
        return len(calls) >= 8
    with pytest.raises(CollectionError,match="cancelled"):
        assets.recover_specialist_assets(tmp_path,tmp_path/"published",deadline=time.monotonic()+30,cancel=cancel)
    assert len(calls) >= 8


def test_directory_entries_are_synced_before_publication(tmp_path,monkeypatch):
    assets, _, _ = recover(tmp_path,monkeypatch)
    seen = []
    fsync, publish = assets.os.fsync, assets._publish
    def sync(fd):
        seen.append(stat.S_ISDIR(os.fstat(fd).st_mode))
        fsync(fd)
    def checked(source,target):
        assert any(seen), "staging directory entries must be durable before publish"
        publish(source,target)
    monkeypatch.setattr(assets.os,"fsync",sync)
    monkeypatch.setattr(assets,"_publish",checked)
    assets.recover_specialist_assets(tmp_path,tmp_path/"published",deadline=time.monotonic()+30,cancel=lambda:False)


def test_truncated_compressed_stream_is_typed_integrity_failure(tmp_path,monkeypatch):
    assets, plan, _ = recover(tmp_path,monkeypatch)
    path = tmp_path/"tiny.tar.gz"
    path.write_bytes(path.read_bytes()[:30])
    plan["archives"][0]["size"] = path.stat().st_size
    with pytest.raises(CollectionError):
        assets.recover_specialist_assets(tmp_path,tmp_path/"published",deadline=time.monotonic()+30,cancel=lambda:False)


def test_explicit_base_locators_reuse_existing_paths_without_copy(tmp_path):
    assets = module()
    source = tmp_path/'retained-models'/'source'
    source.mkdir(parents=True)
    weight = source.parent/'original.pth'
    weight.write_bytes(b'generated-base')
    locators = dict(source_root=str(source), weights_path=str(weight))
    assert assets._base_locators(tmp_path, locators) == locators
    assert assets._base_locators(tmp_path, None) == dict(
        source_root=str(tmp_path/'outputs/leaf_refinement/assets/dinov2_vits14/source'),
        weights_path=str(tmp_path/'outputs/leaf_refinement/assets/dinov2_vits14/dinov2_vits14_pretrain.pth'))
    assert not (tmp_path/'outputs').exists()


@pytest.mark.parametrize('case', ['empty','extra','relative','parent','symlink','null'])
def test_explicit_base_locator_fields_are_closed_and_unlinked(tmp_path, case):
    assets = module()
    source = tmp_path/'source'; source.mkdir()
    weight = tmp_path/'base'; weight.write_bytes(b'generated')
    value = dict(source_root=str(source), weights_path=str(weight))
    if case == 'empty': value = {}
    elif case == 'extra': value['weights_sha256'] = '0'*64
    elif case == 'relative': value['source_root'] = 'source'
    elif case == 'parent': value['source_root'] = str(source/'..'/'source')
    elif case == 'symlink':
        link = tmp_path/'link'; link.symlink_to(weight); value['weights_path'] = str(link)
    else: value['source_root'] = None
    with pytest.raises(CollectionError): assets._base_locators(tmp_path, value)


def test_relocated_recovery_binds_only_base_paths_and_preserves_original(tmp_path, monkeypatch, admitted):
    assets, plan, _ = recover(tmp_path,monkeypatch)
    out = tmp_path/'published'
    assets.recover_specialist_assets(tmp_path,out,deadline=time.monotonic()+30,cancel=lambda:False)
    original_raw = (out/'dino/original_admission.json').read_bytes()
    source = tmp_path/'retained'; source.mkdir()
    weight = source/'base'; weight.write_bytes(b'generated')
    locators = dict(source_root=str(source),weights_path=str(weight))
    relocated_plan = dict(plan,locators=locators)
    def describe(root, *, base_locators=None):
        return plan if base_locators is None else dict(plan,locators=assets._base_locators(root,base_locators))
    monkeypatch.setattr(assets,'describe_specialist_assets',describe)
    from experiments.leaf_second_opinion.contracts import canonical_bytes
    local_raw = canonical_bytes(dict(json.loads(original_raw),**locators))
    (out/'dino/local_admission.json').write_bytes(local_raw)
    report = json.loads((out/'recovery.json').read_bytes())
    report.update(base_locators=locators,plan_sha256=sha(canonical_bytes(relocated_plan)),
                  local_admission_sha256=sha(local_raw))
    (out/'recovery.json').write_bytes(canonical_bytes(report))
    metadata = replace(admitted,synthetic=False,fold_states=())
    monkeypatch.setattr(assets,'_metadata',lambda _:metadata)
    context = assets.admit_specialist_assets(tmp_path,out,metadata)
    assert context['plan']['locators'] == locators
    assert (out/'dino/original_admission.json').read_bytes() == original_raw
    # Rebinding the local hash cannot authorize any non-locator change.
    bad = dict(json.loads(local_raw),pin='changed')
    bad_raw = canonical_bytes(bad)
    (out/'dino/local_admission.json').write_bytes(bad_raw)
    report['local_admission_sha256'] = sha(bad_raw)
    (out/'recovery.json').write_bytes(canonical_bytes(report))
    with pytest.raises(CollectionError): assets.admit_specialist_assets(tmp_path,out,metadata)
