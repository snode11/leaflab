"""Generated metadata/images only; no real annotation decisions (Member A)."""
import importlib
import json
import hashlib
import subprocess
import sys
from collections import Counter

import pytest


@pytest.fixture
def data():
    return importlib.import_module("experiments.leaf_reference.data")


def test_data_module_exists():
    assert importlib.util.find_spec("experiments.leaf_reference.data") is not None


@pytest.fixture
def cohort(tmp_path):
    records = []
    root = tmp_path / "source"
    root.mkdir()
    (root / "images").mkdir()
    for source in ("plantvillage", "plantseg"):
        for label in ("early_blight", "late_blight", "leaf_mold"):
            for number in range(12):
                image_id = f"{source}-{label}-{number}"
                relative = f"images/{image_id}.jpg"
                (root / relative).write_bytes(b"not decoded by metadata preparation")
                records.append(dict(image_id=image_id, dataset_id=source,
                    group_id=image_id, label_id=label, split="train",
                    image_path=relative, image_sha256="a" * 64))
    for split in ("validation", "test", "external"):
        records.append({**records[0], "image_id": split, "group_id": split, "split": split})
    path = root / "cohort.json"
    path.write_text(json.dumps({"synthetic": False, "records": records}))
    return path


def test_prepare_balanced_pending_and_idempotent(data, cohort, tmp_path):
    out = tmp_path / "prepared"
    result = data.prepare(cohort, out)
    assert set(result) == {"inventory", "pilot"}
    inventory = data.load_manifest(result["inventory"])
    pilot = data.load_manifest(result["pilot"])
    assert len(inventory["items"]) == 75
    assert len(pilot["items"]) == 60
    assert len({r["group_id"] for r in pilot["items"]}) == 60
    assert set(Counter((r["dataset_id"], r["label_id"]) for r in pilot["items"]).values()) == {10}
    assert all(r["eligibility"] == "pending" and r["split"] == "train" for r in pilot["items"])
    assert pilot["synthetic"] is False
    assert pilot["image_root"] == str(cohort.parent)
    before = result["pilot"].read_bytes()
    data.prepare(cohort, out)
    assert result["pilot"].read_bytes() == before


def test_pilot_independent_of_input_order_and_keeps_existing_ids(data, cohort, tmp_path):
    out = tmp_path / "prepared"
    result = data.prepare(cohort, out)
    before = result["pilot"].read_bytes()
    content = json.loads(cohort.read_text())
    content["records"].reverse()
    cohort.write_text(json.dumps(content))
    # Existing manifests must not be rewritten under changed provenance/seed.
    with pytest.raises(ValueError, match="existing|immutable"):
        data.prepare(cohort, out, seed=123)
    assert result["pilot"].read_bytes() == before
    second = data.prepare(cohort, tmp_path / "second")
    assert [r["image_id"] for r in data.load_manifest(second["pilot"])["items"]] == [r["image_id"] for r in json.loads(before)["items"]]


def test_insufficient_unique_group_support_refused_before_writes(data, cohort, tmp_path):
    content = json.loads(cohort.read_text())
    for r in content["records"]:
        if r["label_id"] == "early_blight":
            r["group_id"] = "one-group"
    cohort.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="support|groups"):
        data.prepare(cohort, tmp_path / "out")
    assert not (tmp_path / "out" / "pilot.json").exists()


@pytest.mark.parametrize("bad", ["../outside.jpg", "/tmp/outside.jpg", "images/../outside.jpg", "images/evil\x00.jpg"])
def test_unsafe_paths_refused(data, cohort, tmp_path, bad):
    content = json.loads(cohort.read_text())
    content["records"][0]["image_path"] = bad
    cohort.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="path"):
        data.prepare(cohort, tmp_path / "out")


def test_symlink_escape_refused(data, cohort, tmp_path):
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"x")
    (cohort.parent / "images" / "link.jpg").symlink_to(outside)
    content = json.loads(cohort.read_text())
    content["records"][0]["image_path"] = "images/link.jpg"
    cohort.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="path|symlink"):
        data.prepare(cohort, tmp_path / "out")


def test_duplicate_ids_and_invalid_hash_refused(data, cohort, tmp_path):
    content = json.loads(cohort.read_text())
    content["records"].append(content["records"][0])
    cohort.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="duplicate"):
        data.prepare(cohort, tmp_path / "out")
    content["records"].pop()
    content["records"][0]["image_sha256"] = "bad"
    cohort.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="sha256"):
        data.prepare(cohort, tmp_path / "out")


@pytest.fixture
def row():
    return dict(image_id="test", annotator_id="person-a", human_confirmed=True,
                organ_target="leaf", reference_status="usable", concern_box=[0, 0, .4, .4],
                reference_box=[.6, .6, 1, 1], elapsed_seconds=12.5)


def test_valid_annotation_and_unavailable_cases(data, row):
    assert data.validate_annotation(row, {"image_id": "test"}, (100, 80)) == row
    for organ in ("leaf", "fruit", "mixed", "uncertain"):
        unavailable = {**row, "organ_target": organ, "reference_status": "uncertain",
                       "concern_box": None, "reference_box": None}
        assert data.validate_annotation(unavailable, {"image_id": "test"}, (100, 80)) == unavailable


@pytest.mark.parametrize("change", [
    {"human_confirmed": False}, {"human_confirmed": 1}, {"annotator_id": " "},
    {"image_id": "different"}, {"organ_target": "fruit"}, {"reference_status": "unknown"},
    {"concern_box": None}, {"concern_box": [0, 0, .1, .1]},
    {"concern_box": [0, 0, float("nan"), .4]}, {"reference_box": [-.1, 0, .9, 1]},
    {"reference_box": [.3, .3, .8, .8]}, {"reference_box": [True, 0, 1, 1]},
    {"reference_box": [1, 1, 0, 0]}, {"elapsed_seconds": -1}, {"elapsed_seconds": True},
])
def test_annotation_invalid_fields_refused(data, row, change):
    with pytest.raises(ValueError):
        data.validate_annotation({**row, **change}, {"image_id": "test"}, (100, 80))


def test_pixel_rounding_overlap_refused(data, row):
    # Normalized boxes touch, but floor/ceil rasterization shares a column.
    row.update(concern_box=[0, 0, .405, 1], reference_box=[.405, 0, 1, 1])
    with pytest.raises(ValueError, match="overlap"):
        data.validate_annotation(row, {"image_id": "test"}, (100, 80))


def test_source_shortage_falls_back_without_duplicates(data, cohort, tmp_path):
    content = json.loads(cohort.read_text())
    content["records"] = [r for r in content["records"] if not (
        r["dataset_id"] == "plantseg" and int(r["image_id"].rsplit("-", 1)[-1]) >= 8)]
    cohort.write_text(json.dumps(content))
    pilot = data.load_manifest(data.prepare(cohort, tmp_path / "out")["pilot"])
    counts = Counter(r["dataset_id"] for r in pilot["items"])
    assert counts == {"plantseg": 24, "plantvillage": 36}


def test_group_with_validation_counterpart_never_selected(data, cohort, tmp_path):
    content = json.loads(cohort.read_text())
    content["records"][-1]["group_id"] = content["records"][0]["group_id"]
    forbidden = content["records"][0]["group_id"]
    cohort.write_text(json.dumps(content))
    pilot = data.load_manifest(data.prepare(cohort, tmp_path / "out")["pilot"])
    assert forbidden not in {r["group_id"] for r in pilot["items"]}


def test_load_manifest_rejects_bad_schema_and_changed_escape(data, cohort, tmp_path):
    path = data.prepare(cohort, tmp_path / "out")["pilot"]
    content = json.loads(path.read_text())
    content["schema_version"] = True
    path.write_text(json.dumps(content))
    with pytest.raises(ValueError):
        data.load_manifest(path)
    content["schema_version"] = 1
    content["items"][0]["image_path"] = "../outside.jpg"
    path.write_text(json.dumps(content))
    with pytest.raises(ValueError):
        data.load_manifest(path)


def test_sanitized_annotation_is_independent_and_json_boxes(data, row):
    row["concern_box"] = tuple(row["concern_box"])
    clean = data.validate_annotation(row, {"image_id": "test"}, (100, 80))
    assert isinstance(clean["concern_box"], list)
    clean["reference_box"][0] = 0
    assert row["reference_box"][0] == .6


@pytest.fixture
def admission_inputs(data, cohort, tmp_path, row):
    from PIL import Image
    content = json.loads(cohort.read_text())
    # Generate actual distinct files for integrity/geometry admission checks.
    for i, item in enumerate(content["records"]):
        relative = f"images/admission-{i}.png"
        image = cohort.parent / relative
        Image.new("RGB", (100, 80), (i, 30, 100)).save(image)
        item.update(image_path=relative, image_sha256=hashlib.sha256(image.read_bytes()).hexdigest())
    cohort.write_text(json.dumps(content))
    inventory = data.prepare(cohort, tmp_path / "prepared")["inventory"]
    manifest = data.load_manifest(inventory)
    binding = hashlib.sha256(inventory.read_bytes()).hexdigest()
    decisions = dict(schema_version=1, manifest_sha256=binding, reviewer_id="reviewer-a",
        decisions=[dict(image_id=r["image_id"], eligibility="leaf", human_confirmed=True,
                        reason="test fixture judgement") for r in manifest["items"]])
    annotations = dict(schema_version=1, manifest_sha256=binding, annotator_id="person-a",
        annotations=[{**row, "image_id": r["image_id"]} for r in manifest["items"]])
    dp, ap = tmp_path / "decisions.json", tmp_path / "annotations.json"
    dp.write_text(json.dumps(decisions))
    ap.write_text(json.dumps(annotations))
    return inventory, dp, ap, tmp_path / "admitted.json"


def test_admission_retains_ids_and_unavailable_rows_without_training_approval(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    annotations = json.loads(ap.read_text())
    annotations["annotations"][0].update(reference_status="none", concern_box=None, reference_box=None)
    ap.write_text(json.dumps(annotations))
    data.admit(inv, dp, ap, out)
    admitted = data.load_manifest(out)
    original = data.load_manifest(inv)
    assert len(admitted["items"]) == len(original["items"]) == 75
    assert all(item["eligibility"] == "leaf" for item in admitted["items"])
    assert [{k: r[k] for k in data.FIELDS} for r in admitted["items"]] == [{k: r[k] for k in data.FIELDS} for r in original["items"]]
    assert sum(r["usable_references"] for r in admitted["support"]) == 74
    assert admitted["admission"]["full_candidate_decisions"] is True
    assert admitted["admission"]["training_authorized"] is False
    before = out.read_bytes()
    data.admit(inv, dp, ap, out)
    assert before == out.read_bytes()


@pytest.mark.parametrize("problem", ["missing", "duplicate", "not_human", "binding", "pending"])
def test_admission_requires_complete_bound_human_decisions(data, admission_inputs, problem):
    inv, dp, ap, out = admission_inputs
    doc = json.loads(dp.read_text())
    if problem == "missing": doc["decisions"].pop()
    if problem == "duplicate": doc["decisions"].append(doc["decisions"][0])
    if problem == "not_human": doc["decisions"][0]["human_confirmed"] = False
    if problem == "binding": doc["manifest_sha256"] = "0" * 64
    if problem == "pending": doc["decisions"][0]["eligibility"] = "pending"
    dp.write_text(json.dumps(doc))
    with pytest.raises(ValueError): data.admit(inv, dp, ap, out)
    assert not out.exists()


def test_admission_does_not_infer_leaf_from_annotation(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    decisions, annotations = json.loads(dp.read_text()), json.loads(ap.read_text())
    decisions["decisions"][0]["eligibility"] = "fruit"
    annotations["annotations"][0].update(organ_target="fruit", reference_status="none", concern_box=None, reference_box=None)
    dp.write_text(json.dumps(decisions)); ap.write_text(json.dumps(annotations))
    data.admit(inv, dp, ap, out)
    doc = data.load_manifest(out)
    assert len(doc["items"]) == 74
    assert doc["exclusions"][0]["eligibility"] == "fruit"


def test_admission_refuses_missing_annotation_and_image_tampering(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    doc = json.loads(ap.read_text())
    original = ap.read_text()
    doc["annotations"].pop()
    ap.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="annotation"): data.admit(inv, dp, ap, out)
    ap.write_text(original)
    manifest = data.load_manifest(inv)
    data.safe_image_path(manifest["items"][0], manifest["image_root"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="sha256"): data.admit(inv, dp, ap, out)


@pytest.mark.parametrize("key", ["group_id", "image_sha256"])
def test_admission_refuses_cross_split_leakage(data, admission_inputs, key):
    inv, dp, ap, out = admission_inputs
    doc = json.loads(inv.read_text())
    train = next(r for r in doc["items"] if r["split"] == "train")
    test = next(r for r in doc["items"] if r["split"] == "test")
    test[key] = train[key]
    inv.write_text(json.dumps(doc))
    for p in (dp, ap):
        envelope = json.loads(p.read_text())
        envelope["manifest_sha256"] = hashlib.sha256(inv.read_bytes()).hexdigest()
        p.write_text(json.dumps(envelope))
    with pytest.raises(ValueError, match="split|group|duplicate"):
        data.admit(inv, dp, ap, out)


@pytest.mark.parametrize("role,expected", [("all", 75), ("source", 73), ("validation", 1), ("external", 0)])
def test_role_projection_rebinds_only_genuine_unchanged_annotations(data, admission_inputs, role, expected):
    inv, dp, ap, out = admission_inputs
    if not expected:
        with pytest.raises(ValueError, match="empty|support"):
            data.admit(inv, dp, ap, out, role=role)
        return
    paths = data.admit(inv, dp, ap, out, role=role)
    manifest = data.load_manifest(paths["manifest"])
    annotations = json.loads(paths["annotations"].read_text())
    assert len(manifest["items"]) == expected
    assert annotations["manifest_sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert annotations["parent_manifest_sha256"] == hashlib.sha256(inv.read_bytes()).hexdigest()
    assert annotations["parent_annotations_sha256"] == hashlib.sha256(ap.read_bytes()).hexdigest()
    original = {r["image_id"]: r for r in json.loads(ap.read_text())["annotations"]}
    assert annotations["annotations"] == [original[r["image_id"]] for r in manifest["items"]]


def test_headless_admission_cli(admission_inputs):
    inv, dp, ap, out = admission_inputs
    result = subprocess.run([sys.executable, "-B", "-m", "experiments.leaf_reference.data", "admit",
        "--inventory", str(inv), "--decisions", str(dp), "--annotations", str(ap),
        "--output", str(out), "--role", "source"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["manifest"] == str(out)
    assert out.with_name("admitted.annotations.json").is_file()


def test_pilot_cannot_claim_full_cohort_audit(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    pilot = inv.with_name("pilot.json")
    with pytest.raises(ValueError, match="full source inventory|pilot"):
        data.admit(pilot, dp, ap, out)


def test_support_table_retains_fully_excluded_source_split(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    decisions, annotations = json.loads(dp.read_text()), json.loads(ap.read_text())
    for row in decisions["decisions"]:
        if row["image_id"] == "test": row["eligibility"] = "fruit"
    for row in annotations["annotations"]:
        if row["image_id"] == "test":
            row.update(organ_target="fruit", reference_status="none", concern_box=None, reference_box=None)
    dp.write_text(json.dumps(decisions)); ap.write_text(json.dumps(annotations))
    data.admit(inv, dp, ap, out)
    support = [r for r in data.load_manifest(out)["support"] if r["split"] == "test"]
    assert len(support) == 3
    assert all(r["images"] == 0 for r in support)


@pytest.fixture
def leaf_pilot_inputs(data, admission_inputs, tmp_path):
    inventory, _, _, _ = admission_inputs
    old = inventory.with_name("pilot.json")
    original = data.load_manifest(old)
    removed = set()
    for source in data.SOURCES:
        for label in data.LABELS:
            rows = [r for r in original["items"] if (r["dataset_id"],r["label_id"]) == (source,label)]
            removed.update(r["image_id"] for r in rows[:2 if source == "plantvillage" else 1])
    leaf = data.load_manifest(inventory)
    leaf.update(coverage={"coverage_confirmed": True}, status="human_organ_filter_only", training_ready=False)
    leaf["items"] = [{**r,"eligibility":"leaf"} for r in leaf["items"] if r["image_id"] not in removed]
    path = tmp_path / "leaf.json"
    path.write_text(json.dumps(leaf))
    return path, old, tmp_path / "leaf_pilot_v2", removed


def test_leaf_pilot_preserves_51_replaces_nine_and_emits_blank_templates(data, leaf_pilot_inputs):
    leaf, old, out, removed = leaf_pilot_inputs
    original_bytes = old.read_bytes()
    paths = data.prepare_leaf_pilot(leaf, old, out)
    pilot = data.load_manifest(paths["pilot"])
    old_ids = {r["image_id"] for r in json.loads(original_bytes)["items"]}
    ids = {r["image_id"] for r in pilot["items"]}
    assert len(ids) == 60 and len(ids & old_ids) == 51
    assert not ids & removed
    assert len({r["group_id"] for r in pilot["items"]}) == 60
    assert Counter((r["dataset_id"],r["label_id"]) for r in pilot["items"]) == {
        (s,l):10 for s in data.SOURCES for l in data.LABELS}
    assert all(r["split"] == "train" and r["eligibility"] == "leaf" for r in pilot["items"])
    assert "admission" not in pilot and pilot["training_ready"] is False
    replacement = json.loads(paths["replacements"].read_text())
    assert len(replacement["replacements"]) == 9
    for name in ("person_a_template", "person_b_template"):
        doc = json.loads(paths[name].read_text())
        assert doc["annotator_id"] == "" and doc["annotations"] == []
        assert doc["manifest_sha256"] == hashlib.sha256(paths["pilot"].read_bytes()).hexdigest()
    assert old.read_bytes() == original_bytes
    before = {k:p.read_bytes() for k,p in paths.items()}
    data.prepare_leaf_pilot(leaf,old,out)
    assert all(p.read_bytes() == before[k] for k,p in paths.items())
    with pytest.raises(ValueError, match="immutable"):
        data.prepare_leaf_pilot(leaf,old,out,seed=9)


def test_leaf_pilot_refuses_unconfirmed_or_insufficient_support(data, leaf_pilot_inputs):
    leaf, old, out, _ = leaf_pilot_inputs
    doc = json.loads(leaf.read_text())
    doc["coverage"]["coverage_confirmed"] = False
    leaf.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="confirm"):
        data.prepare_leaf_pilot(leaf,old,out)
    doc["coverage"]["coverage_confirmed"] = True
    doc["items"] = [r for r in doc["items"] if r["label_id"] != "early_blight"]
    leaf.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="support"):
        data.prepare_leaf_pilot(leaf,old,out)
    assert not out.exists()


def test_leaf_pilot_rejects_changed_original_identity(data, leaf_pilot_inputs):
    leaf, old, out, _ = leaf_pilot_inputs
    doc = json.loads(leaf.read_text())
    old_ids = {r["image_id"] for r in json.loads(old.read_text())["items"]}
    next(r for r in doc["items"] if r["image_id"] in old_ids)["label_id"] = "changed"
    leaf.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        data.prepare_leaf_pilot(leaf,old,out)


def test_generic_non_leaf_exclusion_needs_no_fabricated_subtype(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    decisions = json.loads(dp.read_text()); annotations = json.loads(ap.read_text())
    key = decisions["decisions"][0]["image_id"]
    decisions["decisions"][0]["eligibility"] = "non_leaf"
    annotations["annotations"] = [r for r in annotations["annotations"] if r["image_id"] != key]
    dp.write_text(json.dumps(decisions)); ap.write_text(json.dumps(annotations))
    data.admit(inv,dp,ap,out)
    doc = data.load_manifest(out)
    assert len(doc["items"]) == 74
    assert next(r for r in doc["exclusions"] if r["image_id"]==key)["eligibility"] == "non_leaf"


def test_source_role_needs_only_source_leaf_annotations(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    manifest = data.load_manifest(inv)
    source_ids = {r["image_id"] for r in manifest["items"] if r["split"] in ("train","validation")}
    doc = json.loads(ap.read_text())
    doc["annotations"] = [r for r in doc["annotations"] if r["image_id"] in source_ids]
    ap.write_text(json.dumps(doc))
    for item in manifest["items"]:
        if item["image_id"] not in source_ids:
            data.safe_image_path(item, manifest["image_root"]).write_bytes(b"outside-role bytes must not be read")
    data.admit(inv,dp,ap,out,role="source")
    assert len(data.load_manifest(out)["items"])==73
    with pytest.raises(ValueError,match="missing leaf annotation"):
        data.admit(inv,dp,ap,out.with_name("all.json"),role="all")
    doc["annotations"].pop()
    ap.write_text(json.dumps(doc))
    with pytest.raises(ValueError,match="missing leaf annotation"):
        data.admit(inv,dp,ap,out.with_name("missing.json"),role="source")


def test_malformed_extra_outside_role_annotation_still_rejected(data, admission_inputs):
    inv, dp, ap, out = admission_inputs
    doc = json.loads(ap.read_text())
    next(r for r in doc["annotations"] if r["image_id"]=="external")["human_confirmed"] = False
    ap.write_text(json.dumps(doc))
    with pytest.raises(ValueError,match="human_confirmed"):
        data.admit(inv,dp,ap,out,role="source")
