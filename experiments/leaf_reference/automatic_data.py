"""Metadata-only admission for reviewed leaves with automatic whole-image input."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from .data import LABELS, SOURCES, FIELDS, _items, _check_leakage, load_manifest

WORKFLOW = "automatic_leaf_whole_image_v1"
STATUS = "human_organ_reviewed_whole_image"


def _read(path):
    def pairs(entries):
        result = {}
        for key, value in entries:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result
    raw = Path(path).read_bytes()
    document = json.loads(raw, object_pairs_hook=pairs)
    if not isinstance(document, dict):
        raise ValueError("JSON document must be an object")
    return document, hashlib.sha256(raw).hexdigest()


def _digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _belongs(item, role):
    if role == "source":
        return item["dataset_id"] in SOURCES and item["split"] in ("train", "validation")
    if role == "validation":
        return item["dataset_id"] in SOURCES and item["split"] == "validation"
    return ((item["dataset_id"] == "plantseg" and item["split"] == "test")
            or (item["dataset_id"] in ("plantcity", "imtiaz") and item["split"] == "external"))


def _validate(manifest, purpose):
    if purpose not in ("train", "predict"):
        raise ValueError("purpose must be train or predict")
    admission = manifest.get("admission")
    if (manifest.get("workflow") != WORKFLOW or manifest.get("input_kind") != "whole_image"
            or manifest.get("labels") != list(LABELS) or not isinstance(admission, dict)
            or admission.get("status") != STATUS or admission.get("role") not in ("source", "validation", "heldout")
            or admission.get("full_candidate_decisions") is not True
            or admission.get("training_authorized") is not False
            or not _text(admission.get("reviewer_id"))
            or any(not _digest(admission.get(key)) for key in
                   ("parent_manifest_sha256", "source_cohort_sha256", "decisions_sha256"))
            or admission["source_cohort_sha256"] != manifest.get("source_cohort_sha256")):
        raise ValueError("whole-image workflow/admission/provenance contract mismatch")
    forbidden = {"annotations", "annotations_sha256", "annotator_id", "concern_box", "reference_box"}
    if forbidden & (set(manifest) | set(admission)):
        raise ValueError("manual annotation authority is not part of this workflow")
    items = manifest["items"]
    if any(r["eligibility"] != "leaf" or not _belongs(r, admission["role"]) for r in items):
        raise ValueError("items must be reviewed leaves in the declared source/split role")
    _check_leakage(items)
    if purpose == "train":
        if admission["role"] != "source":
            raise ValueError("training requires the source manifest, never heldout or validation-only")
        for split in ("train", "validation"):
            if {r["label_id"] for r in items if r["split"] == split} != set(LABELS):
                raise ValueError(f"three-class support required in {split}")
    return manifest


def load_whole_image_manifest(path, purpose="train") -> dict:
    """Validate metadata and existing safe paths, never decode/hash image bytes.

    Parent digest identities travel with the derivative; trainer binds its exact
    file bytes and authenticates image content before use. This is not paid-run
    permission, biological label certification or a passed manual-reference gate.
    """
    raw, _ = _read(path)
    for item in raw.get("items", []):
        if not isinstance(item, dict) or set(item) != set(FIELDS) | {"eligibility"}:
            raise ValueError("whole-image item fields must preserve the original contract")
    return _validate(load_manifest(path), purpose)


def relocate_whole_image_manifest(manifest_path, image_root, output_path) -> Path:
    """Rebind only image_root on a new host; historical paths remain provenance.

    Destination files must exist, but their bytes are verified by the runtime,
    not by this metadata-only relocation. Original source_cohort is never read.
    """
    source, output, root = Path(manifest_path), Path(output_path), Path(image_root)
    if source.resolve() == output.resolve():
        raise ValueError("relocation must preserve the original manifest, not edit in place")
    original, digest = _read(source)
    if (type(original.get("schema_version")) is not int or original["schema_version"] != 1
            or original.get("synthetic") is not False
            or not _text(original.get("source_cohort"))
            or not _text(original.get("image_root"))
            or not Path(original["image_root"]).is_absolute()):
        raise ValueError("invalid original manifest schema/provenance")
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise ValueError("destination image_root must be an absolute real directory")
    relocated = {**original, "image_root": str(root),
                 "relocation": {"original_manifest_sha256": digest,
                                "original_image_root": original["image_root"],
                                "image_bytes_authenticated": False}}
    for item in original.get("items", []):
        if not isinstance(item, dict) or set(item) != set(FIELDS) | {"eligibility"}:
            raise ValueError("whole-image item fields must remain unchanged")
    _items(relocated.get("items"), root)  # Validate destination paths without reordering output.
    purpose = "train" if relocated.get("admission", {}).get("role") == "source" else "predict"
    _validate(relocated, purpose)
    text = json.dumps(relocated, indent=2, sort_keys=True) + "\n"
    if output.is_symlink() or (output.exists() and output.read_text(encoding="utf-8") != text):
        raise ValueError(f"existing relocation output is immutable: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    if not output.exists():
        with output.open("x", encoding="utf-8") as stream:
            stream.write(text)
    return output


def _support(items):
    result = []
    for source, split in sorted({(r["dataset_id"], r["split"]) for r in items}):
        for label in LABELS:
            rows = [r for r in items if (r["dataset_id"], r["split"], r["label_id"]) == (source, split, label)]
            result.append(dict(dataset_id=source, split=split, label_id=label,
                               images=len(rows), observed_groups=len({r["group_id"] for r in rows})))
    return result


def admit_whole_image(inventory_path, decisions_path, output_dir) -> dict[str, Path]:
    """Honor full organ review; emit disjoint source/heldout and validation subset."""
    _, inventory_sha = _read(inventory_path)
    inventory = load_manifest(inventory_path)
    if inventory.get("labels") != list(LABELS):
        raise ValueError("ordered labels mismatch")
    cohort, cohort_sha = _read(inventory["source_cohort"])
    if cohort.get("synthetic") is not False or cohort_sha != inventory.get("source_cohort_sha256"):
        raise ValueError("canonical source cohort binding mismatch")
    source_items = _items(cohort.get("records"), inventory["image_root"], fresh=True)
    project = lambda rows: [{k: r[k] for k in FIELDS} for r in rows]
    if project(source_items) != project(inventory["items"]):
        raise ValueError("complete unchanged canonical inventory required")
    _check_leakage(inventory["items"])
    document, decisions_sha = _read(decisions_path)
    provenance = document.get("provenance", {})
    if (type(document.get("schema_version")) is not int or document["schema_version"] != 1
            or document.get("manifest_sha256") != inventory_sha or not _text(document.get("reviewer_id"))
            or not isinstance(provenance, dict) or provenance.get("coverage_confirmed") is not True
            or type(provenance.get("reviewed_images")) is not int
            or provenance["reviewed_images"] != len(source_items) or not isinstance(document.get("decisions"), list)):
        raise ValueError("confirmed full human review and exact inventory binding required")
    decisions = {}
    for row in document["decisions"]:
        if (not isinstance(row, dict) or set(row) != {"image_id", "eligibility", "human_confirmed", "reason"}
                or not _text(row["image_id"]) or row["image_id"] in decisions
                or row["eligibility"] not in ("leaf", "non_leaf")
                or row["human_confirmed"] is not True or not _text(row["reason"])):
            raise ValueError("unique explicit leaf/non_leaf human organ decisions required")
        decisions[row["image_id"]] = row
    if set(decisions) != {r["image_id"] for r in source_items}:
        raise ValueError("decision coverage must equal complete original inventory")
    kept = [{**r, "eligibility": "leaf"} for r in source_items if decisions[r["image_id"]]["eligibility"] == "leaf"]
    if any(not (_belongs(r, "source") or _belongs(r, "heldout")) for r in kept):
        raise ValueError("retained source/split role is unsupported; no silent omission")
    _check_leakage(kept)
    base = dict(schema_version=1, synthetic=False, workflow=WORKFLOW, input_kind="whole_image",
                labels=list(LABELS), image_root=inventory["image_root"], source_cohort=inventory["source_cohort"],
                source_cohort_sha256=cohort_sha,
                admission=dict(status=STATUS, full_candidate_decisions=True, training_authorized=False,
                    parent_manifest_sha256=inventory_sha, source_cohort_sha256=cohort_sha,
                    decisions_sha256=decisions_sha, reviewer_id=document["reviewer_id"], organ_review_provenance=provenance))
    manifests = {}
    for role in ("source", "validation", "heldout"):
        items = [r for r in kept if _belongs(r, role)]
        if not items or {r["label_id"] for r in items} != set(LABELS):
            raise ValueError(f"empty or missing class support in {role}")
        manifest = {**base, "admission": {**base["admission"], "role": role}, "items": items, "support": _support(items)}
        _validate(manifest, "train" if role == "source" else "predict")
        manifests[role] = manifest
    texts = {name: json.dumps(value, indent=2, sort_keys=True) + "\n" for name, value in manifests.items()}
    receipt = dict(schema_version=1, workflow=WORKFLOW, input_kind="whole_image", parent_manifest_sha256=inventory_sha,
                   source_cohort_sha256=cohort_sha, decisions_sha256=decisions_sha,
                   original_count=len(source_items), retained_count=len(kept), excluded_count=len(source_items)-len(kept),
                   exclusions=[r for r in document["decisions"] if r["eligibility"] == "non_leaf"],
                   outputs={name: dict(filename=name+".json", count=len(manifests[name]["items"]),
                                       sha256=hashlib.sha256(text.encode()).hexdigest()) for name,text in texts.items()},
                   checks=dict(full_human_organ_decisions=True, original_ids_labels_splits_preserved=True,
                               declared_group_sha_conflicts_checked=True, image_bytes_authenticated=False,
                               manual_reference_gate="not_applicable", training_authorized=False))
    texts["receipt"] = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    root = Path(output_dir)
    if root.is_symlink():
        raise ValueError("output cannot be a symlink")
    paths = {name: root/(name+".json") for name in texts}
    for name,path in paths.items():
        if path.is_symlink() or (path.exists() and path.read_text(encoding="utf-8") != texts[name]):
            raise ValueError(f"existing output is immutable: {path}")
    root.mkdir(parents=True, exist_ok=True)
    for name,path in paths.items():
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(texts[name])
    return paths


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "relocate":
        parser = argparse.ArgumentParser(description="Relocate automatic whole-image metadata to existing destination images")
        parser.add_argument("--manifest", type=Path, required=True)
        parser.add_argument("--image-root", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        args = parser.parse_args(sys.argv[2:])
        print(relocate_whole_image_manifest(args.manifest, args.image_root, args.output))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps({name:str(path) for name,path in admit_whole_image(args.inventory,args.decisions,args.output).items()}, indent=2))


if __name__ == "__main__":
    main()
