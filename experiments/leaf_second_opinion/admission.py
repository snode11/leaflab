"""Small externally anchored source/fold admission; never opens images or tensors."""
from dataclasses import replace
import os
from pathlib import Path
import stat

from .contracts import (Admission, AttemptKey, CollectionError, FoldState, LABELS,
                        SourceItem, VIEWS, canonical_bytes, decode_json, digest,
                        historical_profile, require, sha, text)

REAL_SOURCE = "4eb162424ce64fdefffc50184b4d02fb8a167f9696b1c9f6579637bb4377cb29"
REAL_PREPARED = "8b48dc3696b64deb1e6fac594ec930a63fe8cd6e76976c451c1076ef35f4ee0d"
REAL_AUTHORITY = "0572af11adee592c011a14716f669f02fd5ca0a990197b567bb8b7a484de2976"
REAL_RECEIPTS = (
    "f270212020e1c18465a64935d8ed24afbb9ac767e6965f6f9c248d68ece09be5",
    "532ce4c57edf45641cfbb69fe0fd6604e79371964dd2458fb1d5d5af7f04c980",
    "347a792d2aeadfc0df1e4c525286f7166eec1a51588d13d7dc5fb56169aca555",
    "6214b15c5faadbaa8f29a55107ae2c3f8f3cc2dac84b2d650dce8385872a891c",
    "c4b7d2a189196ec1478d18c2a52d7c41171340cb9bdb0dda99d8b76efc3822ef",
    "2a13b9940ca61f01903c3af868a2ff9539a58baa792d8780b6b649fbae608018",
)
REAL_CHECKPOINTS = (
    "0ffae01870649589fd10d3c86d791cc1ede466ac76b16456ee61d6f78af5b388",
    "84bf51fba85bc18f215e198423d4a572a1ef43f3f616633b5b5a3033eaf9a042",
    "62b4e7de387aef0ab72a2bae04255681827dd98c2cc2ea6871a5c4fe428f6c97",
    "b51b9494760656301ae2e90be9c54e7f96cd0718e08dee7cb97796738c845c68",
    "afda438ac3b7d498463eef0ee4505f23cf849659883bb821d256029b6f36e7d2",
    "de824e1f44125ecdfdfa6ad3d50285f6c814dabc5568a542cc3f92b4fb56bd19",
)


def read_small(path, limit=8*2**20):
    path = Path(path).absolute()
    require(path.resolve() == path, "linked/noncanonical input")
    try:
        before = path.stat()
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size <= limit, "bounded regular file required")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            def identity(info):
                return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            require(identity(before) == identity(os.fstat(stream.fileno())), "input replaced")
            data = stream.read(limit+1)
            require(len(data) == before.st_size and identity(before) == identity(os.fstat(stream.fileno()))
                    == identity(path.stat()), "input changed")
        return data
    except OSError:
        raise CollectionError("small input read refused") from None


def admit_metadata(source, compact_receipts, dino_receipts, profile, *, synthetic, prepared=None):
    require(type(synthetic) is bool and len(compact_receipts) == len(dino_receipts) == 3,
            "explicit synthetic and six receipts required")
    require(type(profile) is dict and canonical_bytes(profile) == canonical_bytes(historical_profile()),
            "frozen profile mismatch")
    raws = [read_small(p) for p in (source, *compact_receipts, *dino_receipts)]
    hashes = tuple(sha(raw) for raw in raws)
    if not synthetic:
        require(hashes == (REAL_SOURCE, *REAL_RECEIPTS), "external real authority pins mismatch")
        require(prepared is not None, "independent prepared authority required")
        prepared_raw = read_small(prepared)
        require(sha(prepared_raw) == REAL_PREPARED, "external prepared pin mismatch")
        authority = decode_json(prepared_raw)["authority"]
        require(sha(canonical_bytes(authority).rstrip(b"\n")) == REAL_AUTHORITY,
                "independent prepared authority digest mismatch")
    doc, *receipts = [decode_json(raw) for raw in raws]
    require(type(doc) is dict and type(doc.get("synthetic")) is bool and doc["synthetic"] is synthetic
            and type(doc.get("schema_version")) is int and doc["schema_version"] == 1
            and doc.get("labels") == list(LABELS)
            and doc.get("workflow") == "automatic_leaf_whole_image_v1"
            and doc.get("input_kind") == "whole_image", "source envelope")
    if synthetic:
        require(set(doc) == {"schema_version", "synthetic", "labels", "workflow", "input_kind", "items"},
                "synthetic source fields")
    all_items = doc.get("items")
    require(type(all_items) is list and len(all_items) == 718, "source authority count")
    required = {"image_id", "dataset_id", "group_id", "label_id", "image_sha256",
                "image_path", "split", "eligibility"}
    for item in all_items:
        require(type(item) is dict and set(item) == required, "source item fields")
        require(all(text(item[k]) for k in required)
                and item["dataset_id"] in ("plantvillage", "plantseg")
                and item["split"] in ("train", "validation") and item["label_id"] in LABELS
                and item["eligibility"] == "leaf" and digest(item["image_sha256"]), "source item values")
        path = Path(item["image_path"])
        require(not path.is_absolute() and ".." not in path.parts, "unsafe image locator")
    require(len({x["image_id"] for x in all_items}) == 718, "duplicate source identity")
    items = [x for x in all_items if x["split"] == "train"]
    require(len(items) == 580, "580 source train required")
    ids = {x["image_id"] for x in items}
    states = []
    held_sets = []
    for index, receipt in enumerate(receipts):
        model, fold = ("compact" if index < 3 else "dino"), index % 3
        require(type(receipt) is dict and receipt.get("complete") is True
                and type(receipt.get("fold")) is int and receipt["fold"] == fold
                and receipt.get("labels") == list(LABELS), "fold receipt identity")
        if synthetic:
            require(set(receipt) == {"schema_version", "synthetic", "model", "fold", "seed", "labels",
                    "complete", "checkpoint_sha256", "producer_sha256s", "fit_image_ids", "held_image_ids"}
                    and receipt["synthetic"] is True and receipt["model"] == model, "synthetic receipt fields")
            seed, checkpoint = receipt["seed"], receipt["checkpoint_sha256"]
            producers = receipt["producer_sha256s"]
        elif model == "compact":
            require(receipt["arm"] == "cross_source", "compact arm")
            seed, checkpoint = receipt["model_seed"], receipt["selected_checkpoint_sha256"]
            producers = receipt["code_sha256s"]
        else:
            require(receipt["arm"] == "B" and receipt["base_seed"] == 20260926, "DINO arm")
            seed, checkpoint = receipt["actual_seed"], receipt["outputs"]["adapted.pt"]
            producers = receipt["producer_sha256"]
        require(type(seed) is int and seed == 20260926+fold and digest(checkpoint), "fold seed/checkpoint")
        if not synthetic:
            require(checkpoint == REAL_CHECKPOINTS[index], "external checkpoint pin")
        require(type(producers) is dict and producers and all(text(k) and digest(v) for k, v in producers.items()),
                "producer binding")
        fit, held = receipt["fit_image_ids"], receipt["held_image_ids"]
        require(type(fit) is list and type(held) is list and all(text(i) for i in fit+held)
                and len(set(fit)) == len(fit) and len(set(held)) == len(held)
                and not set(fit)&set(held) and set(fit)|set(held) == ids
                and len(held) == (197, 193, 190)[fold], "fit/held membership")
        held_sets.append(set(held))
        states.append(FoldState(model, fold, seed, checkpoint, hashes[index+1],
                                tuple(sorted(producers.items())), tuple(fit), tuple(held)))
    require(held_sets[:3] == held_sets[3:] and set.union(*held_sets[:3]) == ids
            and sum(map(len, held_sets[:3])) == len(ids), "aligned fold partition")
    groups = {}
    normalized = []
    for item in items:
        fold = next(f for f in range(3) if item["image_id"] in held_sets[f])
        group = item["group_id"]
        require(group not in groups or groups[group] == (fold, item["dataset_id"]), "group crosses fold/source")
        groups[group] = fold, item["dataset_id"]
        normalized.append(SourceItem(item["image_id"], item["dataset_id"], group, item["label_id"],
                                     item["image_sha256"], item["image_path"], fold))
    require(len(groups) == 452, "452 source groups required")
    if not synthetic:
        authoritative = {x["image_id"]: x for x in authority["records"]}
        require(set(authoritative) == ids, "prepared source membership")
        for item in normalized:
            saved = authoritative[item.image_id]
            require(saved["dataset_id"] == item.dataset_id and saved["group_id"] == item.group_id
                    and saved["label_id"] == item.label_id and saved["image_sha256"] == item.image_sha256
                    and saved["image_path"] == item.relative_path and saved["fold"] == item.fold
                    and saved["split"] == "train", "prepared source identity")
    bindings = tuple(zip(("source", "compact_0", "compact_1", "compact_2", "dino_0", "dino_1", "dino_2"), hashes))
    if not synthetic:
        bindings += (("prepared", REAL_PREPARED), ("authority", REAL_AUTHORITY))
    profile_sha = sha(canonical_bytes(profile))
    admission = Admission(1, synthetic, tuple(normalized), LABELS, bindings,
                          tuple(states), profile_sha, "")
    return replace(admission, admission_sha256=sha(canonical_bytes(admission)))


def expected_keys(admission, *, purpose):
    require(purpose in ("production", "cold"), "unknown purpose")
    keys = []
    for model in ("compact", "dino"):
        for fold in range(3):
            items = [i for i in admission.source_items if i.fold == fold]
            if purpose == "cold":
                items = items[:1]
            for item in items:
                for view in VIEWS if purpose == "production" else ("original",):
                    keys.append(AttemptKey(purpose, model, item.image_id, fold, view))
    for item in admission.source_items if purpose == "production" else admission.source_items[:3]:
        keys.append(AttemptKey(purpose, "qwen", item.image_id, item.fold, "original"))
    return tuple(keys)
