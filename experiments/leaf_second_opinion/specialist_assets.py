"""Fixed six-state recovery. Invocation is separate from native campaign authority.

Only selected bytes are hashed during recovery. Recorded outer verification is
provenance, not a claim that archive size reauthenticates an entire archive.
"""
import ctypes
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import time
import zlib

from .admission import REAL_CHECKPOINTS, REAL_RECEIPTS, admit_metadata, read_small
from .contracts import Admission, CollectionError, canonical_bytes, historical_profile, require, sha

ORIGINAL_ADMISSION_SHA = "e6597d7c7c3a26da64c043f411e4331aec30878bc7bf6f78d37b303d04f983e8"
AUDIT = "outputs/analysis/dino_followup_audit_20260926/members/inputs"
COMPACT = "outputs/vast_results/cross_source_campaign_20260924"
DINO = "outputs/vast_results/dino_adaptation_20260926"
MAX_TREE = 272*2**20
METADATA_RESERVE = 2**20
HEADROOM = 15*2**30


def _path(value):
    path = Path(value).absolute()
    require(path.resolve() == path, "canonical unlinked path required")
    return path


def _json(raw):
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise CollectionError("asset JSON refused") from exc


def _pinned(path, digest, size=None):
    raw = read_small(path)
    require(sha(raw) == digest and (size is None or len(raw) == size), "small asset pin mismatch")
    return raw


def _base_locators(root, override):
    base = root/"outputs/leaf_refinement/assets/dinov2_vits14"
    if override is None:
        return dict(source_root=str(base/"source"), weights_path=str(base/"dinov2_vits14_pretrain.pth"))
    require(type(override) is dict and set(override) == {"source_root", "weights_path"},
            "exactly two explicit base locators required")
    for value in override.values():
        require(type(value) is str and Path(value).is_absolute() and ".." not in Path(value).parts,
                "absolute explicit base locator required")
        _path(value)
    return dict(override)


def describe_specialist_assets(repository_root, *, base_locators=None):
    """Read independently pinned SMALL inventory/receipt records, not archives."""
    root = _path(repository_root)
    c = _json(_pinned(root/COMPACT/"cross_source_campaign.tar.gz.json",
        "1d1c0729d6d025cdcb827349197495c348f1fd67058809862c7a5d4755f7803c"))
    d = _json(_pinned(root/DINO/"backup_verification.json",
        "3ca9298bc506e2a211ec19b06f6968852f620d2af395ec479ca04cfbb89c4b2f"))
    archives = [dict(path=str(root/COMPACT/"cross_source_campaign.tar.gz"), size=116638145,
        expanded_limit=142210786, member_limit=4096, members=[]),
        dict(path=str(root/DINO/"selected.tar.gz"), size=493270706,
        expanded_limit=533797549, member_limit=4096, members=[])]
    copies = []
    for index in range(6):
        model, fold = ("compact" if index < 3 else "dino"), index % 3
        name = f"results/cross_source/fold-{fold}/selected.pt" if index < 3 else f"jobs/fold-{fold}-B/adapted.pt"
        size = 5063175 if index < 3 else 88562333
        inventory = c["files"] if index < 3 else d["member_sha256"]
        require(inventory[name] == REAL_CHECKPOINTS[index], "independent archive member pin mismatch")
        if index >= 3:
            require(d["member_bytes"][name] == size, "independent member size mismatch")
        archives[index//3]["members"].append(dict(name=name, output=f"{model}/fold-{fold}/{Path(name).name}",
            size=size, sha256=REAL_CHECKPOINTS[index]))
        retained = root/AUDIT/"retained"/("source" if index < 3 else "history")/Path(name).parent
        receipt_raw = _pinned(retained/"receipt.json", REAL_RECEIPTS[index])
        require(inventory[str(Path(name).parent/"receipt.json")] == REAL_RECEIPTS[index], "archive receipt pin mismatch")
        copies.append(dict(path=str(retained/"receipt.json"), output=f"{model}/fold-{fold}/receipt.json",
            size=len(receipt_raw), sha256=REAL_RECEIPTS[index]))
        if index >= 3:
            held = str(Path(name).parent/"held_predictions.jsonl")
            held_sha = _json(receipt_raw)["outputs"]["held_predictions.jsonl"]
            require(inventory[held] == held_sha, "independent held-stream pin mismatch")
            raw = _pinned(retained/"held_predictions.jsonl", held_sha, d["member_bytes"][held])
            copies.append(dict(path=str(retained/"held_predictions.jsonl"),
                output=f"dino/fold-{fold}/held_predictions.jsonl", size=len(raw), sha256=held_sha))
    require(d["member_sha256"]["inputs/admission.json"] == ORIGINAL_ADMISSION_SHA
            and d["member_bytes"]["inputs/admission.json"] == 1797, "original admission pin mismatch")
    archives[1]["members"].append(dict(name="inputs/admission.json", output="dino/original_admission.json",
        size=1797, sha256=ORIGINAL_ADMISSION_SHA))
    require(sum(x["size"] for a in archives for x in a["members"])+sum(x["size"] for x in copies)
            == 281421391, "fixed closure byte accounting mismatch")
    return dict(schema_version=1, archives=archives, copies=copies,
        original_admission_sha256=ORIGINAL_ADMISSION_SHA,
        locators=_base_locators(root, base_locators))


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def file_identity(path, size=None):
    path = _path(path)
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and (size is None or info.st_size == size), "regular exact-size single-link asset required")
    return _identity(info)


def _check(deadline, cancel):
    require(not cancel() and time.monotonic() < deadline, "recovery cancelled/deadline reached")


def _write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _sync_directory(path):
    fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _publish(staging, target):
    """Atomic *exclusive* directory rename on the two supported local systems.

    Plain os.rename can overwrite an empty directory: never use it here.
    """
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        function = libc.renamex_np
        function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        args = (os.fsencode(staging), os.fsencode(target), 4)  # RENAME_EXCL
    elif sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        function = libc.renameat2
        function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        args = (-100, os.fsencode(staging), -100, os.fsencode(target), 1)  # RENAME_NOREPLACE
    else:
        raise CollectionError("exclusive directory publication unavailable")
    function.restype = ctypes.c_int
    require(function(*args) == 0, "exclusive publication refused; staging preserved")


def _stream_archive(archive, staging, deadline, cancel):
    path = _path(archive["path"])
    before = file_identity(path, archive["size"])
    selected = {x["name"]: x for x in archive["members"]}
    seen = set()
    expanded = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        require(_identity(os.fstat(source.fileno())) == before, "archive replaced before read")
        with gzip.GzipFile(fileobj=source,mode="rb") as expanded_source, tarfile.open(
                fileobj=_BoundedTarInput(expanded_source,archive,deadline,cancel), mode="r|") as archive_stream:
            for count, member in enumerate(archive_stream, 1):
                _check(deadline, cancel)
                name = member.name
                require(name and not name.startswith("/") and "\\" not in name
                        and all(part not in ("", ".", "..") for part in name.rstrip("/").split("/")), "unsafe tar member")
                expanded += member.size
                require(0 <= member.size and expanded <= archive["expanded_limit"]
                        and count <= archive["member_limit"], "archive expansion bound")
                if name not in selected:
                    continue
                pin = selected[name]
                require(name not in seen and member.isfile() and not member.issparse()
                        and member.size == pin["size"], "selected tar type/duplicate/size")
                seen.add(name)
                destination = staging/pin["output"]
                destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                digest = hashlib.sha256()
                with archive_stream.extractfile(member) as incoming, destination.open("xb") as out:
                    os.chmod(destination, 0o600)
                    remaining = pin["size"]
                    while remaining:
                        _check(deadline, cancel)
                        chunk = incoming.read(min(2**20, remaining))
                        require(bool(chunk), "truncated selected member")
                        out.write(chunk); digest.update(chunk); remaining -= len(chunk)
                    out.flush(); os.fsync(out.fileno())
                require(digest.hexdigest() == pin["sha256"], "selected member digest mismatch")
        require(seen == set(selected), "missing selected member")
        require(before == _identity(os.fstat(source.fileno())) == file_identity(path), "archive changed during read")


class _BoundedTarInput:
    """Check time/expansion during skips and PAX parsing, not just at headers."""
    def __init__(self, source, archive, deadline, cancel):
        self.source, self.deadline, self.cancel = source, deadline, cancel
        self.remaining = archive["expanded_limit"]+archive["member_limit"]*4096+10240

    def read(self, size):
        _check(self.deadline,self.cancel)
        require(0 <= size <= self.remaining, "tar stream expansion bound")
        raw = self.source.read(size)
        self.remaining -= len(raw)
        _check(self.deadline,self.cancel)
        return raw


def recover_specialist_assets(repository_root, output_root, *, deadline, cancel):
    """Explicit fresh recovery; failures preserve .partial and never retry."""
    require(type(deadline) in (int, float) and math.isfinite(deadline)
            and time.monotonic() < deadline <= time.monotonic()+600 and callable(cancel), "bounded recovery deadline required")
    _check(deadline, cancel)
    output = _path(output_root)
    staging = output.with_name(output.name+".partial")
    require(output.parent.is_dir() and not output.exists() and not staging.exists()
            and not staging.is_symlink(), "fresh output/staging and existing parent required")
    try:
        plan = describe_specialist_assets(repository_root)
        incoming = sum(x["size"] for a in plan["archives"] for x in a["members"])+sum(x["size"] for x in plan["copies"])
        require(incoming+METADATA_RESERVE <= MAX_TREE
                and shutil.disk_usage(output.parent).free >= HEADROOM+incoming+METADATA_RESERVE, "recovery disk headroom")
        _check(deadline, cancel)
        staging.mkdir(mode=0o700)
        for archive in plan["archives"]:
            _stream_archive(archive, staging, deadline, cancel)
        for pin in plan["copies"]:
            _check(deadline, cancel)
            _write(staging/pin["output"], _pinned(pin["path"], pin["sha256"], pin["size"]))
        original = _json(_pinned(staging/"dino/original_admission.json", plan["original_admission_sha256"]))
        require(set(plan["locators"]) == {"source_root", "weights_path"} and set(plan["locators"]) <= set(original), "two original locators required")
        local = dict(original, **plan["locators"])
        local_raw = canonical_bytes(local)
        _write(staging/"dino/local_admission.json", local_raw)
        report = dict(schema_version=1, complete=True, plan_sha256=sha(canonical_bytes(plan)),
            recovered_bytes=incoming, local_admission_sha256=sha(local_raw),
            outer_hash_rechecked=False)
        raw = canonical_bytes(report)
        require(len(raw)+len(local_raw) <= METADATA_RESERVE, "recovery metadata bound")
        _write(staging/"recovery.json", raw)
        for directory, _, _ in os.walk(staging,topdown=False):
            _check(deadline,cancel)
            _sync_directory(directory)
        _check(deadline, cancel)
        _publish(staging, output)
        _sync_directory(output.parent)
        return report
    except CollectionError:
        raise
    except (OSError, ValueError, KeyError, TypeError, EOFError, zlib.error, tarfile.TarError) as exc:
        raise CollectionError("asset recovery refused; any partial output retained") from exc


def _metadata(root):
    retained = root/AUDIT/"retained"
    return admit_metadata(root/"outputs/leaf_reference/one_rental_20260923/references/qwen_pretrained/source.json",
        [retained/f"source/results/cross_source/fold-{f}/receipt.json" for f in range(3)],
        [retained/f"history/jobs/fold-{f}-B/receipt.json" for f in range(3)],
        historical_profile(), synthetic=False, prepared=root/AUDIT/"prepared.json")


def admit_specialist_assets(repository_root, asset_root, metadata_admission):
    """Small-record admission plus tensor stat checks; tensor hashes belong to load."""
    require(type(metadata_admission) is Admission and metadata_admission.synthetic is False,
            "real independently admitted metadata required")
    try:
        root, assets = _path(repository_root), _path(asset_root)
        require(_metadata(root) == metadata_admission, "metadata admission differs from independent authority")
        report = _json(read_small(assets/"recovery.json", METADATA_RESERVE))
        if "base_locators" in report:
            require(report["base_locators"] is not None, "explicit base locators cannot be null")
            plan = describe_specialist_assets(root, base_locators=report["base_locators"])
        else:
            plan = describe_specialist_assets(root)
        require(report.get("complete") is True and report.get("plan_sha256") == sha(canonical_bytes(plan)), "recovery plan identity")
        for archive in plan["archives"]:
            for pin in archive["members"]:
                file_identity(assets/pin["output"], pin["size"])
        for pin in plan["copies"]:
            _pinned(assets/pin["output"], pin["sha256"], pin["size"])
        original = _json(_pinned(assets/"dino/original_admission.json", plan["original_admission_sha256"]))
        local_raw = read_small(assets/"dino/local_admission.json")
        require(_json(local_raw) == dict(original, **plan["locators"])
                and sha(local_raw) == report["local_admission_sha256"], "only two locator relocation allowed")
        for value in plan["locators"].values():
            require(_path(value).exists(), "original local base/source locator missing")
        # Check the executing closure, not a caller-selected alternate source tree.
        source_root = Path(__file__).resolve().parents[2]
        for state in metadata_admission.fold_states:
            for name, pin in state.producer_sha256s:
                path = source_root/"experiments/leaf_reference"/name if state.model == "compact" else source_root/name
                _pinned(path, pin)
        return dict(repository_root=str(root), asset_root=str(assets), metadata_admission=metadata_admission,
                    plan=plan, local_admission_sha256=sha(local_raw))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CollectionError("specialist asset admission refused") from exc
