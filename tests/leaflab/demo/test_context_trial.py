"""Tiny generated images only; no retained data, model, Torch or network."""
import hashlib
import importlib
import importlib.util
import io

from PIL import Image
import pytest


def module():
    assert importlib.util.find_spec("experiments.context_trial") is not None, "Context runner not implemented"
    return importlib.import_module("experiments.context_trial")


def source_rows():
    items, originals = [], []
    for label in ("early_blight", "late_blight", "leaf_mold"):
        for i in range(6):
            image_id = f"{label}-{i:02}"
            items.append(dict(image_id=image_id, label_id=label, dataset_id="plantvillage",
                              group_id=f"{label}-g{max(0, i-1)}", split="train",
                              image_path=f"images/{image_id}.jpg", image_sha256="a"*64))
            originals.append(dict(image_id=image_id, label_id=label, group_id=items[-1]["group_id"],
                                  split="train", image_path=f"data/{image_id}.jpg",
                                  image_sha256="b"*64, historical_roles=["train"], local_use_cleared=True))
    return items[::-1], originals


def test_selection_is_four_distinct_groups_per_label_and_uses_original_identity():
    m = module()
    items, originals = source_rows()
    rows = m.select_cohort(items, originals)
    assert len(rows) == 12
    for label in m.LABELS:
        part = [r for r in rows if r["label_id"] == label]
        assert len(part) == len({r["group_id"] for r in part}) == 4
        assert [r["image_id"] for r in part] == [f"{label}-{i:02}" for i in (0,2,3,4)]
        assert all(r["original"]["sha256"] == "b"*64 for r in part)


def test_selection_refuses_insufficient_groups_or_wrong_raw_label():
    m = module()
    items, originals = source_rows()
    with pytest.raises(ValueError):
        m.select_cohort(items[:3], originals)
    originals[0]["label_id"] = "late_blight"
    with pytest.raises(ValueError):
        m.select_cohort(items, originals)


def test_compositing_preserves_all_foreground_rgb_including_brown_pixels():
    m = module()
    original = Image.new("RGB", (8,8), (12,24,36))
    original.putpixel((3,3), (80,55,30))
    polygon = [[2,2],[6,2],[6,6],[2,6]]
    mask = m.outline_mask(original.size, polygon)
    for fill in (128,32):
        changed = m.composite(original, mask, fill)
        assert changed.size == original.size
        for xy in ((2,2),(3,3),(6,6)):
            assert changed.getpixel(xy) == original.getpixel(xy)
        assert changed.getpixel((0,0)) == (fill,)*3
        assert original.getpixel((0,0)) == (12,24,36)
        encoded = m.png_bytes(changed)
        with Image.open(io.BytesIO(encoded)) as decoded:
            assert decoded.tobytes() == changed.tobytes()


@pytest.mark.parametrize("polygon", [[], [[1,1],[2,2]], [[-1,0],[3,0],[3,3]],
    [[0,0],[8,0],[3,3]], [[1.5,1],[4,1],[3,4]], [[1,1],[5,5],[1,5],[5,1]]])
def test_bad_outlines_fail_before_scoring(polygon):
    with pytest.raises(ValueError):
        module().outline_mask((8,8), polygon)


def test_outline_binding_requires_exact_ids_hashes_and_review():
    m = module()
    cohort = [dict(image_id="a", original=dict(sha256="a"*64))]
    good = dict(records=[dict(image_id="a", original_sha256="a"*64,
                             polygon=[[0,0],[4,0],[4,4]], reviewed=True)])
    assert m.bind_outlines(cohort, good)["a"]["reviewed"]
    for change in (dict(image_id="b"), dict(original_sha256="b"*64), dict(reviewed=False)):
        bad = dict(records=[{**good["records"][0], **change}])
        with pytest.raises(ValueError):
            m.bind_outlines(cohort, bad)
    with pytest.raises(ValueError):
        m.bind_outlines(cohort, dict(records=good["records"]*2))


def test_summary_keeps_flips_repairs_harms_and_wrong_to_wrong_distinct():
    m = module()
    rows = []
    for image_id, truth, original, light, dark in (
        ("a","early_blight","early_blight","late_blight","early_blight"),
        ("b","late_blight","early_blight","late_blight","leaf_mold"),
        ("c","leaf_mold","leaf_mold","leaf_mold","leaf_mold")):
        for condition, predicted in zip(m.CONDITIONS, (original,light,dark)):
            rows.append(dict(image_id=image_id, label_id=truth, condition=condition, predicted_label=predicted))
    data = m.summarise(rows)
    assert data["original"]["correct"] == 2
    assert data["light"]["correct"] == 2
    assert data["light"]["repairs"] == data["light"]["harms"] == 1
    assert data["light"]["flips"] == 2
    assert data["dark"]["flips"] == 1
    assert data["dark"]["repairs"] == data["dark"]["harms"] == 0
    assert data["dark"]["wrong_to_different_wrong"] == 1
    assert data["original"]["macro_recall"] == pytest.approx(2/3)
    with pytest.raises(ValueError):
        m.summarise(rows[:-1])
    with pytest.raises(ValueError):
        m.summarise(rows + [rows[0]])


def test_original_file_hash_is_checked_before_decode(tmp_path):
    m = module()
    p = tmp_path/"one.png"
    p.write_bytes(m.png_bytes(Image.new("RGB", (8,8), "green")))
    record = dict(original=dict(path="one.png", sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    assert m.load_original(tmp_path, record).size == (8,8)
    record["original"]["sha256"] = "f"*64
    with pytest.raises(ValueError):
        m.load_original(tmp_path, record)


def tiny_cohort(tmp_path):
    m = module()
    records, outlines = [], []
    for label in m.LABELS:
        for i in range(4):
            image_id = f"{label}-{i}"
            path = tmp_path/f"{image_id}.png"
            path.write_bytes(m.png_bytes(Image.new("RGB", (8,8), (80,55,30))))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            records.append(dict(image_id=image_id,label_id=label,group_id=image_id,split="train",
                original=dict(path=path.name,sha256=digest)))
            outlines.append(dict(image_id=image_id,original_sha256=digest,reviewed=True,
                                 polygon=[[2,2],[6,2],[6,6],[2,6]]))
    return dict(records=records),dict(records=outlines)


def fake_result(probabilities=None):
    p = probabilities if probabilities is not None else [.8,.1,.1]
    return dict(prediction=dict(probabilities=p,label="early_blight"),
        execution=dict(student_forward_calls=1,teacher_forward_calls=0,controller_calls=0),
        runtime=dict(device="cpu",dtype="float32",threads=2),
        model=dict(id="generated-only-fixture"),uncertainty=dict(status="not_calibrated"))


def test_exactly_36_calls_with_identical_foregrounds_and_complete_rows(tmp_path):
    m = module()
    cohort, outlines = tiny_cohort(tmp_path)
    calls, progress = [], []
    def scorer(raw, request_id):
        calls.append((raw,request_id))
        return fake_result()
    rows = m.score_records(tmp_path,cohort,outlines,scorer,progress.append)
    assert len(calls) == len(rows) == len(progress) == 36
    assert len({call[1] for call in calls}) == 36
    for i in range(12):
        part = rows[3*i:3*i+3]
        assert [r["condition"] for r in part] == list(m.CONDITIONS)
        assert len({r["foreground_rgb_sha256"] for r in part}) == 1
        assert len({r["rgb_sha256"] for r in part}) == 3
        assert all(r["execution"]["student_forward_calls"] == 1 for r in part)
    assert m.summarise(rows)["original"]["correct"] == 4


def test_entire_cohort_is_validated_before_first_model_call(tmp_path):
    m = module()
    cohort, outlines = tiny_cohort(tmp_path)
    outlines["records"][-1]["polygon"] = []
    calls = []
    with pytest.raises(ValueError):
        m.score_records(tmp_path,cohort,outlines,lambda *args:calls.append(args))
    assert calls == []
    cohort["records"][-1]["group_id"] = cohort["records"][-2]["group_id"]
    with pytest.raises(ValueError):
        m.score_records(tmp_path,cohort,outlines,lambda *args:calls.append(args))
    assert calls == []


@pytest.mark.parametrize("change", ["nan", "cuda", "teacher", "label"])
def test_scoring_refuses_bad_native_result_without_retry_or_fallback(tmp_path, change):
    m = module()
    cohort, outlines = tiny_cohort(tmp_path)
    result = fake_result()
    if change == "nan": result["prediction"]["probabilities"][0] = float("nan")
    elif change == "cuda": result["runtime"]["device"] = "cuda:0"
    elif change == "teacher": result["execution"]["teacher_forward_calls"] = 1
    elif change == "label": result["prediction"]["label"] = "leaf_mold"
    calls = []
    def scorer(*args):
        calls.append(args)
        return result
    with pytest.raises(ValueError):
        m.score_records(tmp_path,cohort,outlines,scorer)
    assert len(calls) == 1
