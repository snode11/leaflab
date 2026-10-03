"""Small derivative manifests; never copy pixels or infer human eligibility."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re

LABELS = ("early_blight", "late_blight", "leaf_mold")
SOURCES = ("plantvillage", "plantseg")
FIELDS = ("image_id", "dataset_id", "group_id", "image_path", "image_sha256", "label_id", "split")


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string")
    return value


def safe_image_path(item, image_root) -> Path:
    """Resolve only existing regular manifest images; refuse symlinks/escapes."""
    raw = _text(item.get("image_path"), "image_path")
    relative = PurePosixPath(raw)
    if (relative.is_absolute() or ".." in relative.parts or "\\" in raw
            or "\x00" in raw or raw != relative.as_posix()):
        raise ValueError("unsafe image_path")
    root = Path(image_root)
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise ValueError("image_root path must be an absolute real directory")
    try:
        path = root
        for part in relative.parts:
            path = path / part
            if path.is_symlink():
                raise ValueError("image_path cannot contain a symlink")
        resolved = path.resolve(strict=True)
        resolved.relative_to(root.resolve(strict=True))
        if not resolved.is_file():
            raise ValueError("image_path must be a regular file")
        return resolved
    except (OSError, RuntimeError) as exc:
        raise ValueError("image_path cannot be resolved") from exc


def _items(records, root, *, fresh=False):
    if not isinstance(records, list) or not records:
        raise ValueError("items must be a nonempty list")
    seen = set()
    result = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("item must be an object")
        item = {key: _text(record.get(key), key) for key in FIELDS}
        if item["image_id"] in seen:
            raise ValueError("duplicate image_id")
        seen.add(item["image_id"])
        if item["label_id"] not in LABELS:
            raise ValueError("unsupported label_id")
        if item["split"] not in ("train", "validation", "test", "external"):
            raise ValueError("unsupported split")
        if re.fullmatch(r"[0-9a-f]{64}", item["image_sha256"]) is None:
            raise ValueError("invalid image_sha256")
        safe_image_path(item, root)
        item["eligibility"] = "pending" if fresh else record.get("eligibility")
        if item["eligibility"] not in ("pending", "leaf", "fruit", "mixed", "uncertain"):
            raise ValueError("invalid eligibility")
        result.append(item)
    return sorted(result, key=lambda item: item["image_id"])


def load_manifest(path) -> dict:
    """Validate metadata/path safety, not image bytes or human adjudication."""
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if (not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1 or manifest.get("synthetic") is not False):
        raise ValueError("manifest requires schema_version 1 and synthetic false")
    _text(manifest.get("source_cohort"), "source_cohort")
    root = _text(manifest.get("image_root"), "image_root")
    manifest["items"] = _items(manifest.get("items"), root)
    return manifest


def _pilot(items, seed):
    def rank(item):
        return hashlib.sha256(f"leaf-reference-pilot-v1|{seed}|{item['image_id']}".encode()).hexdigest()

    # A group spanning roles/labels cannot supply an unambiguous training pick.
    group_roles = {}
    for item in items:
        group_roles.setdefault(item["group_id"], set()).add((item["split"], item["label_id"]))
    candidates = sorted((item for item in items
                         if item["split"] == "train" and item["dataset_id"] in SOURCES
                         and len(group_roles[item["group_id"]]) == 1), key=rank)
    selected, used = [], set()
    for label in LABELS:
        chosen = []
        for source in SOURCES:
            source_count = 0
            for item in candidates:
                if item["label_id"] == label and item["dataset_id"] == source and item["group_id"] not in used:
                    chosen.append(item)
                    used.add(item["group_id"])
                    source_count += 1
                    if source_count == 10:
                        break
        for item in candidates:
            if len(chosen) == 20:
                break
            if item["label_id"] == label and item["group_id"] not in used:
                chosen.append(item)
                used.add(item["group_id"])
        if len(chosen) != 20:
            raise ValueError(f"insufficient unique training groups/support for {label}")
        selected.extend(chosen)
    return sorted(selected, key=lambda item: item["image_id"])


def prepare(cohort_path, output_dir, seed=20260921):
    """Create immutable inventory/pilot JSON, or verify an identical rerun."""
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    source = Path(cohort_path).resolve(strict=True)
    raw = source.read_bytes()
    cohort = json.loads(raw)
    if not isinstance(cohort, dict) or cohort.get("synthetic") is not False:
        raise ValueError("real cohort must explicitly declare synthetic false")
    items = _items(cohort.get("records"), source.parent, fresh=True)
    base = dict(schema_version=1, synthetic=False, source_cohort=str(source),
                source_cohort_sha256=hashlib.sha256(raw).hexdigest(), image_root=str(source.parent),
                labels=list(LABELS), seed=seed,
                source_roles={"plantvillage": "source development", "plantseg": "source adaptation/development",
                              "plantcity": "already-examined exploratory external", "imtiaz": "descriptive external"})
    manifests = {"inventory": {**base, "items": items}, "pilot": {**base, "items": _pilot(items, seed)}}
    out = Path(output_dir)
    if out.is_symlink():
        raise ValueError("output directory cannot be a symlink")
    paths = {name: out / f"{name}.json" for name in manifests}
    payloads = {name: json.dumps(value, indent=2, sort_keys=True) + "\n" for name, value in manifests.items()}
    # Never change pilot IDs, even before annotations; changed inputs require a new root.
    for name, path in paths.items():
        if path.is_symlink() or (path.exists() and path.read_text(encoding="utf-8") != payloads[name]):
            raise ValueError(f"existing manifest is immutable: {path}")
    out.mkdir(parents=True, exist_ok=True)
    for name, path in paths.items():
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(payloads[name])
    return paths


def prepare_leaf_pilot(leaf_inventory_path, original_pilot_path, output_dir, seed=20260922):
    """Retain compatible original picks and replace excluded picks before region review."""
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    leaf = load_manifest(leaf_inventory_path)
    old = load_manifest(original_pilot_path)
    if leaf.get("coverage", {}).get("coverage_confirmed") is not True:
        raise ValueError("confirmed full human organ review is required")
    if any(r["eligibility"] != "leaf" for r in leaf["items"]):
        raise ValueError("reviewed inventory must contain only retained leaf targets")
    for field in ("source_cohort", "source_cohort_sha256", "image_root"):
        if leaf.get(field) != old.get(field):
            raise ValueError("source identity mismatch")
    # Metadata-only provenance check; no unchanged image bytes are reread.
    source_bytes = Path(leaf["source_cohort"]).read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != leaf.get("source_cohort_sha256"):
        raise ValueError("canonical cohort identity mismatch")
    originals = {r["image_id"]: r for r in json.loads(source_bytes)["records"]}
    for item in leaf["items"] + old["items"]:
        if item["image_id"] not in originals or any(item[k] != originals[item["image_id"]][k] for k in FIELDS):
            raise ValueError("original item identity changed")
    _check_leakage(leaf["items"])
    old_counts = {label: sum(r["label_id"] == label for r in old["items"]) for label in LABELS}
    if (old_counts != {label: 20 for label in LABELS}
            or len({r["group_id"] for r in old["items"]}) != 60
            or any(r["split"] != "train" or r["dataset_id"] not in SOURCES for r in old["items"])):
        raise ValueError("original pilot must be 60 unique source-training groups,20/class")
    leaves = {r["image_id"]: r for r in leaf["items"]}
    kept = [leaves[r["image_id"]] for r in old["items"] if r["image_id"] in leaves]
    removed = sorted((r for r in old["items"] if r["image_id"] not in leaves),
                     key=lambda r: (r["label_id"], r["dataset_id"], r["image_id"]))
    used = {r["group_id"] for r in kept}
    def rank(item):
        return hashlib.sha256(f"leaf-reference-pilot-v2|{seed}|{item['image_id']}".encode()).hexdigest()
    candidates = sorted((r for r in leaf["items"] if r["split"] == "train"
                         and r["dataset_id"] in SOURCES), key=lambda r: (rank(r), r["image_id"]))
    selected, replacements = list(kept), []
    for missing in removed:
        options = [r for r in candidates if r["label_id"] == missing["label_id"] and r["group_id"] not in used]
        preferred = [r for r in options if r["dataset_id"] == missing["dataset_id"]]
        if not options:
            raise ValueError(f"insufficient retained leaf training support for {missing['label_id']}")
        new = (preferred or options)[0]
        selected.append(new)
        used.add(new["group_id"])
        replacements.append(dict(excluded_image_id=missing["image_id"], replacement_image_id=new["image_id"],
                                 label_id=new["label_id"], original_dataset_id=missing["dataset_id"],
                                 replacement_dataset_id=new["dataset_id"], replacement_group_id=new["group_id"],
                                 same_source=missing["dataset_id"] == new["dataset_id"]))
    leaf_sha = hashlib.sha256(Path(leaf_inventory_path).read_bytes()).hexdigest()
    old_sha = hashlib.sha256(Path(original_pilot_path).read_bytes()).hexdigest()
    selection = dict(seed=seed, rule="preserve retained original IDs; excluded slots sorted label/source/ID; "
                     "same-label unused observed group, same-source preferred, minimum SHA256(leaf-reference-pilot-v2|seed|image_id), ID tie-break",
                     leaf_inventory_sha256=leaf_sha, original_pilot_sha256=old_sha,
                     reference_availability_inspected=False, results_used=False)
    pilot = {key: old[key] for key in ("schema_version", "synthetic", "source_cohort", "source_cohort_sha256", "image_root", "labels", "source_roles")}
    pilot.update(items=sorted(selected,key=lambda r:r["image_id"]), status="human_organ_filtered_pilot_reference_pending",
                 training_ready=False, region_annotations_supplied=False, selection=selection)
    pilot_text = json.dumps(pilot,indent=2,sort_keys=True)+"\n"
    binding = hashlib.sha256(pilot_text.encode()).hexdigest()
    mapping = dict(schema_version=1, selection=selection, new_pilot_sha256=binding,
                   retained_original_image_ids=sorted(r["image_id"] for r in kept), replacements=replacements,
                   pilot_regeneration_reason="explicit Main authorization after confirmed full human organ-only review; original pilot preserved",
                   training_ready=False)
    blank = dict(schema_version=1, annotator_id="", manifest_sha256=binding, annotations=[], revisions=[])
    documents = {"pilot":pilot_text, "replacements":json.dumps(mapping,indent=2,sort_keys=True)+"\n",
                 "person_a_template":json.dumps(blank,indent=2,sort_keys=True)+"\n",
                 "person_b_template":json.dumps(blank,indent=2,sort_keys=True)+"\n"}
    out = Path(output_dir)
    if out.is_symlink():
        raise ValueError("output directory cannot be a symlink")
    paths = {name: out/(name+".json") for name in documents}
    for name,path in paths.items():
        if path.is_symlink() or (path.exists() and path.read_text() != documents[name]):
            raise ValueError(f"existing pilot/template is immutable: {path}")
    out.mkdir(parents=True,exist_ok=True)
    for name,path in paths.items():
        if not path.exists():
            with path.open("x",encoding="utf-8") as stream:
                stream.write(documents[name])
    return paths


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _box(value, width, height, field):
    if value is None:
        return None
    if (not isinstance(value, (list, tuple)) or len(value) != 4
            or not all(_number(x) and 0 <= x <= 1 for x in value)):
        raise ValueError(f"invalid {field}")
    left, top, right, bottom = value
    if left >= right or top >= bottom:
        raise ValueError(f"{field} must have positive area")
    pixels = (math.floor(left * width), math.floor(top * height),
              math.ceil(right * width), math.ceil(bottom * height))
    if pixels[2] - pixels[0] < 16 or pixels[3] - pixels[1] < 16:
        raise ValueError(f"{field} must be at least 16 pixels in each dimension")
    return pixels


def validate_annotation(row, item, image_size) -> dict:
    """Validate an explicit human attestation; software cannot prove authorship.

    image_size is (width, height) AFTER EXIF transposition, supplied by the caller.
    """
    required = {"image_id", "annotator_id", "human_confirmed", "organ_target", "reference_status",
                "concern_box", "reference_box", "elapsed_seconds"}
    if not isinstance(row, dict) or set(row) != required:
        raise ValueError("annotation fields must match the schema")
    if row["image_id"] != item.get("image_id"):
        raise ValueError("image_id does not match manifest")
    _text(row["annotator_id"], "annotator_id")
    if row["human_confirmed"] is not True:
        raise ValueError("human_confirmed must be true on actual human entry")
    if row["organ_target"] not in ("leaf", "fruit", "mixed", "uncertain"):
        raise ValueError("invalid organ_target")
    if row["reference_status"] not in ("usable", "none", "uncertain"):
        raise ValueError("invalid reference_status")
    if not _number(row["elapsed_seconds"]) or row["elapsed_seconds"] < 0:
        raise ValueError("elapsed_seconds must be finite and nonnegative")
    if (not isinstance(image_size, (tuple, list)) or len(image_size) != 2
            or not all(type(x) is int and x > 0 for x in image_size)):
        raise ValueError("image_size must be oriented positive integer dimensions")
    concern = _box(row["concern_box"], *image_size, "concern_box")
    reference = _box(row["reference_box"], *image_size, "reference_box")
    if row["organ_target"] != "leaf" and (concern is not None or reference is not None):
        raise ValueError("non-leaf annotations require null boxes")
    if row["reference_status"] == "usable" and (row["organ_target"] != "leaf" or concern is None or reference is None):
        raise ValueError("usable requires a leaf and two boxes")
    if concern and reference and (max(concern[0], reference[0]) < min(concern[2], reference[2])
                                  and max(concern[1], reference[1]) < min(concern[3], reference[3])):
        raise ValueError("boxes overlap after pixel rounding")
    clean = dict(row)
    for field in ("concern_box", "reference_box"):
        clean[field] = list(row[field]) if row[field] is not None else None
    return clean


def _bound_document(path, binding, rows_key, person_key):
    raw = Path(path).read_bytes()
    document = json.loads(raw)
    if (not isinstance(document, dict) or type(document.get("schema_version")) is not int
            or document["schema_version"] != 1 or document.get("manifest_sha256") != binding):
        raise ValueError(f"{rows_key} document schema/manifest binding mismatch")
    _text(document.get(person_key), person_key)
    if not isinstance(document.get(rows_key), list):
        raise ValueError(f"{rows_key} must be a list")
    indexed = {}
    for row in document[rows_key]:
        if not isinstance(row, dict):
            raise ValueError(f"{rows_key} row must be an object")
        key = _text(row.get("image_id"), "image_id")
        if key in indexed:
            raise ValueError(f"duplicate {rows_key} image_id")
        indexed[key] = row
    return document, indexed, hashlib.sha256(raw).hexdigest()


def _check_leakage(items):
    groups, hashes = {}, {}
    for item in items:
        groups.setdefault(item["group_id"], set()).add((item["split"], item["label_id"]))
        hashes.setdefault(item["image_sha256"], set()).add((item["group_id"], item["split"], item["label_id"]))
    if any(len(roles) > 1 for roles in groups.values()):
        raise ValueError("group spans splits or labels; resolve provenance before admission")
    if any(len(roles) > 1 for roles in hashes.values()):
        raise ValueError("duplicate SHA spans groups/splits/labels; resolve before admission")


def _role_matches(item, role):
    if role == "all":
        return True
    if role == "source":
        return item["dataset_id"] in SOURCES and item["split"] in ("train", "validation")
    if role == "validation":
        return item["dataset_id"] in SOURCES and item["split"] == "validation"
    return ((item["dataset_id"] in ("plantcity", "imtiaz") and item["split"] == "external")
            or (item["dataset_id"] == "plantseg" and item["split"] == "test"))


def admit(inventory_path, decisions_path, annotations_path, output_path, *, role="all"):
    """Import explicit human decisions, never generate or infer them.

    Full-inventory adjudication is required even for a role-specific projection.
    The paired annotation output rebinds retained rows to exact derivative bytes.
    """
    from io import BytesIO
    from PIL import Image, ImageOps

    if role not in ("all", "source", "validation", "external"):
        raise ValueError("unsupported role")
    inventory_path = Path(inventory_path)
    binding = hashlib.sha256(inventory_path.read_bytes()).hexdigest()
    inventory = load_manifest(inventory_path)
    items = inventory["items"]
    _check_leakage(items)
    # A pilot or manually trimmed inventory cannot claim a full cohort audit.
    original_bytes = Path(inventory["source_cohort"]).read_bytes()
    original = json.loads(original_bytes)
    original_items = _items(original.get("records"), inventory["image_root"], fresh=True)
    if (hashlib.sha256(original_bytes).hexdigest() != inventory.get("source_cohort_sha256")
            or [{k: r[k] for k in FIELDS} for r in items] != [{k: r[k] for k in FIELDS} for r in original_items]):
        raise ValueError("full source inventory/provenance required; a pilot is insufficient")
    decision_doc, decisions, decision_sha = _bound_document(decisions_path, binding, "decisions", "reviewer_id")
    annotation_doc, annotations, annotation_sha = _bound_document(annotations_path, binding, "annotations", "annotator_id")
    ids = {r["image_id"] for r in items}
    if set(decisions) != ids or not set(annotations) <= ids:
        raise ValueError("complete decisions for exact inventory and known annotation IDs required")
    kept, excluded, validated = [], [], {}
    for item in items:
        key = item["image_id"]
        decision = decisions[key]
        if (set(decision) != {"image_id", "eligibility", "human_confirmed", "reason"}
                or decision["human_confirmed"] is not True
                or decision["eligibility"] not in ("leaf", "non_leaf", "fruit", "mixed", "uncertain")):
            raise ValueError("complete explicit human eligibility decision required")
        _text(decision["reason"], "reason")
        if decision["eligibility"] == "leaf" and _role_matches(item, role) and key not in annotations:
            raise ValueError(f"missing leaf annotation: {key}")
        if key in annotations:
            row = annotations[key]
            organ_agrees = (row.get("organ_target") in ("fruit", "mixed", "uncertain")
                            if decision["eligibility"] == "non_leaf"
                            else row.get("organ_target") == decision["eligibility"])
            if row.get("annotator_id") != annotation_doc["annotator_id"] or not organ_agrees:
                raise ValueError("annotation person/organ conflicts with adjudication")
            # Authenticate the same bytes subsequently decoded for oriented size.
            image_bytes = safe_image_path(item, inventory["image_root"]).read_bytes()
            if hashlib.sha256(image_bytes).hexdigest() != item["image_sha256"]:
                raise ValueError(f"image_sha256 mismatch: {key}")
            try:
                with Image.open(BytesIO(image_bytes)) as image:
                    oriented = ImageOps.exif_transpose(image)
                    validated[key] = validate_annotation(row, item, oriented.size)
            except (OSError, Image.DecompressionBombError) as exc:
                raise ValueError(f"cannot decode annotation image: {key}") from exc
        if decision["eligibility"] == "leaf" and _role_matches(item, role):
            kept.append({**item, "eligibility": "leaf"})
        else:
            excluded.append({**decision, "role_excluded": decision["eligibility"] == "leaf"})
    if not kept:
        raise ValueError("empty leaf population for requested role; no support")
    support = []
    for dataset, split in sorted({(r["dataset_id"], r["split"]) for r in items if _role_matches(r, role)}):
        for label in LABELS:
            rows = [r for r in kept if (r["dataset_id"], r["split"], r["label_id"]) == (dataset, split, label)]
            support.append(dict(dataset_id=dataset, split=split, label_id=label, images=len(rows),
                                groups=len({r["group_id"] for r in rows}),
                                usable_references=sum(validated[r["image_id"]]["reference_status"] == "usable" for r in rows)))
    derivative = {**inventory, "items": kept, "exclusions": excluded, "support": support,
                  "admission": dict(status="human_adjudicated_leaf_derivative", role=role,
                      full_candidate_decisions=True, training_authorized=False,
                      parent_manifest_sha256=binding, decisions_sha256=decision_sha,
                      annotations_sha256=annotation_sha, reviewer_id=decision_doc["reviewer_id"])}
    manifest_text = json.dumps(derivative, indent=2, sort_keys=True) + "\n"
    rebound = dict(schema_version=1, annotator_id=annotation_doc["annotator_id"],
                   manifest_sha256=hashlib.sha256(manifest_text.encode()).hexdigest(),
                   parent_manifest_sha256=binding, parent_annotations_sha256=annotation_sha,
                   annotations=[validated[r["image_id"]] for r in kept], revisions=[])
    output = Path(output_path)
    paths = {"manifest": output, "annotations": output.with_name(output.stem + ".annotations.json")}
    payloads = {"manifest": manifest_text, "annotations": json.dumps(rebound, indent=2, sort_keys=True) + "\n"}
    for name, path in paths.items():
        if path.is_symlink() or (path.exists() and path.read_text(encoding="utf-8") != payloads[name]):
            raise ValueError(f"existing output immutable: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    for name, path in paths.items():
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(payloads[name])
    return paths


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "admit":
        parser = argparse.ArgumentParser(description="Import full human decisions and annotations; no automatic admission")
        parser.add_argument("--inventory", type=Path, required=True)
        parser.add_argument("--decisions", type=Path, required=True)
        parser.add_argument("--annotations", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        parser.add_argument("--role", choices=("all", "source", "validation", "external"), default="all")
        args = parser.parse_args(sys.argv[2:])
        paths = admit(args.inventory, args.decisions, args.annotations, args.output, role=args.role)
        print(json.dumps({key: str(value) for key, value in paths.items()}, indent=2))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20260921)
    args = parser.parse_args()
    paths = prepare(args.cohort, args.output, args.seed)
    summary = {name: {"path": str(path), "count": len(load_manifest(path)["items"])} for name, path in paths.items()}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
