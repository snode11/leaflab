"""Generated prediction contract; no original images or model state."""
import dataclasses
import hashlib
import importlib
import json

import pytest

LABELS = ("early_blight", "late_blight", "leaf_mold")


def api():
    try:
        return importlib.import_module("leaflab.inference.contracts")
    except ModuleNotFoundError:
        pytest.fail("prediction contract missing")


def identity():
    return {"model": "compact", "backend": {"recipe": {"views": [1, 2]}},
            "decoder": "generated", "producer": {"generated.py": "b"*64},
            "runtime": {"device": "cpu", "dtype": "float32", "threads": 2},
            "score_semantics": "uncalibrated_closed_set"}


def output():
    return dict(labels=list(LABELS), probabilities=[0.2, 0.7, 0.1], predicted_label="late_blight")


def test_success_is_frozen_detached_and_preserves_exact_scores():
    m=api(); source=identity(); raw=output()
    result=m.success_result("compact",b"generated",raw,source)
    assert result.schema_version==1 and result.status=="success"
    assert result.image_sha256==hashlib.sha256(b"generated").hexdigest()
    assert result.labels==LABELS and result.probabilities==(0.2,0.7,0.1)
    assert result.predicted_label=="late_blight"
    source["backend"]["recipe"]["views"].append(3);raw["probabilities"][0]=0
    exported=result.to_dict();exported["identity"]["backend"]["recipe"]["views"].append(4)
    assert result.to_dict()["identity"]["backend"]["recipe"]["views"]==[1,2]
    assert json.loads(json.dumps(result.to_dict()))==result.to_dict()
    with pytest.raises(dataclasses.FrozenInstanceError):result.status="invalid_image"


@pytest.mark.parametrize("change",[
    {"labels":list(reversed(LABELS))},{"probabilities":[True,0,0]},
    {"probabilities":[float("nan"),.7,.3]},{"probabilities":[.1,.1,.1]},
    {"probabilities":[-.1,.7,.4]},{"probabilities":[.2,.8]},
    {"predicted_label":"leaf_mold"},{"predicted_label":"healthy"},
])
def test_bad_output_is_fatal_not_an_image_error(change):
    m=api()
    with pytest.raises(m.OutputError):m.success_result("compact",b"x",dict(output(),**change),identity())


def test_tie_order_and_near_sum_not_rewritten():
    m=api(); raw=dict(labels=list(LABELS),probabilities=[.5,.5,.000001],predicted_label=LABELS[0])
    assert m.success_result("compact",b"x",raw,identity()).probabilities==(.5,.5,.000001)


@pytest.mark.parametrize("data,hashed",[(b"bad",True),(b"",False),(bytearray(b"x"),False),(b"x"*(8*2**20+1),False)],ids=['bad','empty','type','oversize'])
def test_invalid_input_has_no_fabricated_prediction_or_loaded_identity(data,hashed):
    r=api().invalid_result("compact",data)
    assert r.status=="invalid_image" and r.error=="invalid_image"
    assert r.probabilities is None and r.predicted_label is None and r.to_dict()["identity"] is None
    assert (r.image_sha256 is not None)==hashed


def test_invalid_identity_and_model_refuse():
    m=api()
    for model in ("best",True):
        with pytest.raises(m.ConfigurationError):m.invalid_result(model,b"x")
    bad=identity();bad["backend"]["recipe"]["views"]=[float("nan")]
    with pytest.raises(m.OutputError):m.success_result("compact",b"x",output(),bad)
