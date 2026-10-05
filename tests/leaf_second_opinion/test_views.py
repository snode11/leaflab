from dataclasses import replace
import hashlib
import io
import json

from PIL import Image, ImageEnhance, ImageFilter
import pytest

from experiments.leaf_second_opinion.contracts import CollectionError
from experiments.leaf_second_opinion.views import prepare_source_views


def image_bytes():
    image = Image.new("RGB", (448, 448), (80, 120, 200))
    image.putpixel((3, 7), (255, 0, 0))
    stream = io.BytesIO()
    image.save(stream, format="JPEG")
    return stream.getvalue()


def test_fixed_views_exact(admitted):
    raw = image_bytes()
    item = replace(admitted.source_items[0], image_sha256=hashlib.sha256(raw).hexdigest())
    views = prepare_source_views(raw, item)
    metadata = [json.loads(v.metadata_json) for v in views]
    assert len(views) == 5
    assert views[0].data == raw
    assert metadata[0]["rgb_sha256"] == metadata[1]["rgb_sha256"]
    original = Image.open(io.BytesIO(raw)).convert("RGB")
    expected = [original, original, ImageEnhance.Brightness(original).enhance(.85),
                ImageEnhance.Brightness(original).enhance(1.15),
                original.filter(ImageFilter.GaussianBlur(448/384))]
    for view, pixels in zip(views, expected):
        assert Image.open(io.BytesIO(view.data)).convert("RGB").tobytes() == pixels.tobytes()
    assert metadata[-1]["parameters"] == {"radius": 448/384}


@pytest.mark.parametrize("raw", [b"invalid", b"x"*(8*2**20+1)])
def test_malformed_refused(admitted, raw):
    item = replace(admitted.source_items[0], image_sha256=hashlib.sha256(raw).hexdigest())
    with pytest.raises(CollectionError):
        prepare_source_views(raw, item)


def test_changed_original_refused(admitted):
    with pytest.raises(CollectionError):
        prepare_source_views(image_bytes(), admitted.source_items[0])


def test_original_only_dispatch_does_not_prepare_probes(admitted, monkeypatch):
    from experiments.leaf_second_opinion.collector import SourceDispatch
    from experiments.leaf_second_opinion.contracts import AttemptKey
    from leaflab.testbench import transforms

    raw = image_bytes()
    item = replace(admitted.source_items[0], image_sha256=hashlib.sha256(raw).hexdigest())
    admission = replace(admitted, source_items=(item,))
    counts = {"original": 0, "full": 0}
    original, full = transforms.prepare_original, transforms.prepare_views

    def original_spy(data):
        counts["original"] += 1
        return original(data)

    def full_spy(data):
        counts["full"] += 1
        return full(data)

    monkeypatch.setattr(transforms, "prepare_original", original_spy)
    monkeypatch.setattr(transforms, "prepare_views", full_spy)
    dispatch = SourceDispatch(admission, lambda _: raw)
    qwen = AttemptKey("production", "qwen", item.image_id, item.fold, "original")
    prepared = dispatch(qwen)
    assert counts == {"original": 1, "full": 0}
    assert prepared["data"] == raw
    assert prepared["view"] == original(raw)["view"]
    cold = AttemptKey("cold", "compact", item.image_id, item.fold, "original")
    assert dispatch(cold) == prepared
    assert counts == {"original": 1, "full": 0}
    specialist = AttemptKey("production", "compact", item.image_id, item.fold, "original")
    assert dispatch(specialist) == prepared
    assert counts == {"original": 1, "full": 1}
    dispatch(replace(specialist, view="darker"))
    assert counts == {"original": 1, "full": 1}
    dispatch(qwen)
    assert counts == {"original": 2, "full": 1}
    bad = replace(admission, source_items=(replace(item, image_sha256="0"*64),))
    with pytest.raises(CollectionError):
        SourceDispatch(bad, lambda _: raw)(qwen)
