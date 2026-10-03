"""Fresh leaf-only specialist contracts, generated inputs and tiny CPU fakes."""
import hashlib
import importlib
import json
from pathlib import Path

import pytest
from PIL import Image

LABELS = ["early_blight", "late_blight", "leaf_mold"]
CONDITIONS = ["resnet50", "efficientnet_b0", "handcrafted_svm"]


def mod():
    return importlib.import_module("experiments.leaf_reference.matched_specialists")


def fixture(root):
    items = []
    for d, dataset in enumerate(("plantvillage", "plantseg")):
        for s, split in enumerate(("train", "validation")):
            for c, label in enumerate(LABELS):
                name = f"{dataset}-{split}-{c}"
                p = root / (name + ".png")
                Image.new("RGB", (32, 40), (30+70*c, 40+12*d, 60+s)).save(p)
                items.append(dict(image_id=name, dataset_id=dataset, group_id=name, split=split,
                    image_path=p.name, image_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                    label_id=label, eligibility="leaf"))
    doc = dict(schema_version=1, synthetic=True, labels=LABELS, workflow="automatic_leaf_whole_image_v1",
               input_kind="whole_image", image_root=str(root), items=items)
    source = root / "source.json"; source.write_text(json.dumps(doc))
    validation = root / "validation.json"
    validation.write_text(json.dumps(dict(doc, items=[i for i in items if i["split"] == "validation"])))
    return source, validation


def tiny(condition, initializer=None):
    import torch
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.head = torch.nn.Linear(3, 3)
        def forward(self, rgb):
            return self.head(rgb.mean((2, 3)))
    return Tiny()


def args(condition):
    return dict(condition=condition, encoder_weights=None, synthetic=True, epochs=2, batch_size=3, threads=1)


@pytest.mark.parametrize("condition", CONDITIONS)
def test_fresh_fit_selected_predict_and_no_work_resume(tmp_path, monkeypatch, condition):
    m = mod(); source, validation = fixture(tmp_path)
    monkeypatch.setattr(m, "_build_cnn", tiny)
    root = tmp_path / "fit"
    summary = m.fit_specialist(source, root, **args(condition))
    assert summary["status"] == "complete" and summary["condition"] == condition
    import torch
    saved = torch.load(root / "selected.pt", weights_only=True)
    assert saved["labels"] == LABELS
    assert saved["binding"]["source_manifest_sha256"] == m._sha(source)
    assert saved["binding"]["recipe"]["seed"] == 20260921
    assert "optimizer_state" not in saved
    before = {p.name:p.read_bytes() for p in root.iterdir()}
    monkeypatch.setattr(m, "_build_cnn", lambda *a, **k: pytest.fail("complete resume loads model"))
    monkeypatch.setattr(m, "_fit_svm", lambda *a, **k: pytest.fail("complete resume refits SVM"))
    m.fit_specialist(source, root, **args(condition), resume=True)
    assert before == {p.name:p.read_bytes() for p in root.iterdir()}
    monkeypatch.setattr(m, "_build_cnn", tiny)
    output = tmp_path / "predictions.jsonl"
    result = m.predict_specialist(root / "selected.pt", validation, output, source_manifest=source, synthetic=True)
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert result["count"] == 6 and len(rows) == 6
    assert [r["image_id"] for r in rows] == [i["image_id"] for i in json.loads(validation.read_text())["items"]]
    assert all(r["status"] == "valid" and r["condition"] == condition for r in rows)
    assert all(not {"label_id", "true_label", "truth"} & r.keys() for r in rows)
    for r in rows:
        vector = r["decision_scores"] if condition == "handcrafted_svm" else r["probabilities"]
        assert len(vector) == 3 and r["predicted_label"] == LABELS[max(range(3), key=vector.__getitem__)]
    side = json.loads(output.with_suffix(".jsonl.binding.json").read_text())
    assert side["checkpoint_sha256"] == m._sha(root / "selected.pt")
    assert side["manifest_sha256"] == m._sha(validation)
    assert side["source_manifest_sha256"] == m._sha(source)
    assert side["labels"] == LABELS and side["output_sha256"] == m._sha(output)
    monkeypatch.setattr(m, "_build_cnn", lambda *a, **k: pytest.fail("complete prediction loads model"))
    m.predict_specialist(root / "selected.pt", validation, output, source_manifest=source, synthetic=True)


@pytest.mark.parametrize("fault", ["heldout", "labels", "image_sha", "group", "old_root", "weights", "recipe"])
def test_fit_fail_closed_before_model(tmp_path, monkeypatch, fault):
    m = mod(); source, _ = fixture(tmp_path); root = tmp_path / "out"
    doc = json.loads(source.read_text()); kw = args("resnet50")
    if fault == "heldout": doc["items"][0].update(dataset_id="plantcity", split="external")
    if fault == "labels": doc["labels"] = list(reversed(LABELS))
    if fault == "image_sha": doc["items"][0]["image_sha256"] = "0"*64
    if fault == "group": doc["items"][3]["group_id"] = doc["items"][0]["group_id"]
    if fault == "old_root": root.mkdir(); (root / "selected.pt").write_bytes(b"historical fitted weights")
    if fault == "weights":
        p=tmp_path / "bad.pth"; p.write_bytes(b"not pinned"); kw["encoder_weights"]=p
    if fault == "recipe": kw["synthetic"] = False; kw["epochs"] = 4
    source.write_text(json.dumps(doc))
    monkeypatch.setattr(m, "_build_cnn", lambda *a, **k: pytest.fail("invalid preflight loaded model"))
    with pytest.raises(ValueError): m.fit_specialist(source, root, **kw)
    assert fault == "old_root" or not root.exists()


@pytest.mark.parametrize("condition", CONDITIONS[:2])
def test_local_original_head_strict_load_before_replacement(tmp_path, monkeypatch, condition):
    import torch
    m = mod(); calls = []
    class Original(torch.nn.Module):
        def __init__(self):
            super().__init__()
            if condition == "resnet50": self.fc = torch.nn.Linear(3, 1000)
            else: self.classifier = torch.nn.Sequential(torch.nn.Dropout(.2), torch.nn.Linear(3, 1000))
        def load_state_dict(self, state, strict=True):
            head = self.fc if condition == "resnet50" else self.classifier[-1]
            calls.append((head.out_features, strict))
            return super().load_state_dict(state, strict=strict)
        def forward(self, x):
            x = x.mean((2, 3))
            return self.fc(x) if condition == "resnet50" else self.classifier(x)
    monkeypatch.setattr(m, "_new_model", lambda c: Original())
    import io
    b = io.BytesIO(); torch.save(Original().state_dict(), b)
    model = m._build_cnn(condition, b.getvalue())
    assert calls == [(1000, True)]
    assert model(torch.zeros(2, 3, 224, 224)).shape == (2, 3)


def test_interrupted_epoch_publication_resumes_exactly(tmp_path, monkeypatch):
    import torch
    m = mod(); source, _ = fixture(tmp_path)
    monkeypatch.setattr(m, "_build_cnn", tiny)
    kw = args("efficientnet_b0")
    m.fit_specialist(source, tmp_path / "full", **kw)
    original = m._atomic
    def stop(path, writer):
        original(path, writer)
        if Path(path).name == "last.pt": raise OSError("fixture interruption after state publication")
    monkeypatch.setattr(m, "_atomic", stop)
    with pytest.raises(OSError): m.fit_specialist(source, tmp_path / "partial", **kw)
    monkeypatch.setattr(m, "_atomic", original)
    m.fit_specialist(source, tmp_path / "partial", **kw, resume=True)
    a=torch.load(tmp_path / "full/last.pt", weights_only=True)
    b=torch.load(tmp_path / "partial/last.pt", weights_only=True)
    assert a["history"] == b["history"]
    assert all(torch.equal(v, b["model_state"][k]) for k,v in a["model_state"].items())
    (tmp_path / "partial/selected.pt").write_bytes(b"tampered")
    with pytest.raises(ValueError): m.fit_specialist(source, tmp_path / "partial", **kw, resume=True)


def test_svm_training_only_scaler_ps_selector_and_smaller_c_tie(tmp_path, monkeypatch):
    m=mod(); source,_=fixture(tmp_path)
    from sklearn.preprocessing import StandardScaler
    original=StandardScaler.fit; seen=[]
    def fit(self, x, *a, **k):
        seen.append(len(x)); return original(self,x,*a,**k)
    monkeypatch.setattr(StandardScaler,"fit",fit)
    summary=m.fit_specialist(source,tmp_path / "svm",**args("handcrafted_svm"))
    assert seen == [6,6,6]
    assert summary["selected_c"] == .1
    assert [r["c"] for r in summary["candidate_diagnostics"]] == [.1,1.,10.]
    assert summary["selection_count"] == 3


def test_prediction_partial_resume_invalids_and_authority(tmp_path, monkeypatch):
    import torch
    m=mod(); source,val=fixture(tmp_path); root=tmp_path / "fit"
    monkeypatch.setattr(m,"_build_cnn",tiny)
    m.fit_specialist(source,root,**args("resnet50"))
    dest=tmp_path / "p.jsonl"; checkpoint=root / "selected.pt"
    m.predict_specialist(checkpoint,val,dest,source_manifest=source,synthetic=True)
    full=dest.read_bytes(); side=dest.with_suffix(".jsonl.binding.json")
    binding=json.loads(side.read_text());binding.pop("output_sha256")
    side.write_text(json.dumps(binding));dest.write_bytes(full.splitlines(keepends=True)[0])
    calls=[]
    def tracked(*a,**k):
        model=tiny(*a,**k);model.register_forward_hook(lambda m,a,r:calls.append(1));return model
    monkeypatch.setattr(m,"_build_cnn",tracked)
    m.predict_specialist(checkpoint,val,dest,source_manifest=source,synthetic=True)
    assert len(calls)==5 and dest.read_bytes()==full
    dest.write_bytes(full+b"\n")
    with pytest.raises(ValueError):m.predict_specialist(checkpoint,val,dest,source_manifest=source,synthetic=True)
    saved=torch.load(checkpoint,weights_only=True);saved["labels"]=list(reversed(LABELS))
    wrong=tmp_path / "old.pt";torch.save(saved,wrong)
    with pytest.raises(ValueError):m.predict_specialist(wrong,val,tmp_path / "wrong.jsonl",source_manifest=source,synthetic=True)
    def invalid(*a,**k):
        model=tiny(*a,**k)
        model.register_forward_hook(lambda m,a,r: torch.full_like(r,float("nan")))
        return model
    monkeypatch.setattr(m,"_build_cnn",invalid)
    errors=tmp_path / "errors.jsonl"
    m.predict_specialist(checkpoint,val,errors,source_manifest=source,synthetic=True)
    rows=[json.loads(s) for s in errors.read_text().splitlines()]
    assert len(rows)==6 and all(r["status"]=="error" and r["predicted_label"] is None for r in rows)


def test_prediction_source_binding_and_target_overlap_refused(tmp_path,monkeypatch):
    m=mod();source,val=fixture(tmp_path);root=tmp_path / "fit"
    monkeypatch.setattr(m,"_build_cnn",tiny)
    m.fit_specialist(source,root,**args("resnet50"))
    changed=tmp_path / "changed.json";changed.write_bytes(source.read_bytes()+b" ")
    with pytest.raises(ValueError):m.predict_specialist(root/"selected.pt",val,tmp_path/"p.jsonl",source_manifest=changed,synthetic=True)
    doc=json.loads(val.read_text());doc["items"][0].update(dataset_id="plantcity",split="external")
    val.write_text(json.dumps(doc))
    with pytest.raises(ValueError):m.predict_specialist(root/"selected.pt",val,tmp_path/"p.jsonl",source_manifest=source,synthetic=True)


def test_lazy_cli_import():
    import subprocess,sys
    code="from experiments.leaf_reference.matched_specialists import main; import sys; assert not {'torch','torchvision','sklearn','skimage'} & sys.modules.keys(); main(['--help'])"
    p=subprocess.run([sys.executable,"-B","-c",code],capture_output=True,text=True)
    assert p.returncode==0,p.stderr


@pytest.mark.parametrize("fault", ["boolean_schema", "duplicate", "wrong_order", "truth", "nan", "wrong_winner", "error_scores"])
def test_public_row_validator_rejects_invalid_retained_rows(tmp_path, fault):
    m=mod();source,_=fixture(tmp_path);items=json.loads(source.read_text())["items"][:2]
    rows=[]
    for item in items:
        row={k:item[k] for k in m.IDENTITY_FIELDS}
        row.update(schema_version=1,method_id=m.METHOD_ID,condition="resnet50",synthetic=True,
                   status="valid",predicted_label=LABELS[0],probabilities=[.5,.5,0.],decision_scores=None)
        rows.append(row)
    if fault=="boolean_schema":rows[0]["schema_version"]=True
    if fault=="duplicate":rows[1]=dict(rows[0])
    if fault=="wrong_order":rows.reverse()
    if fault=="truth":rows[0]["label_id"]=LABELS[0]
    if fault=="nan":rows[0]["probabilities"][0]=float("nan")
    if fault=="wrong_winner":rows[0]["predicted_label"]=LABELS[1]
    if fault=="error_scores":rows[0].update(status="error",reason="invalid_model_output",predicted_label=None)
    with pytest.raises(ValueError):m.validate_rows(items,rows,"resnet50",True)


@pytest.mark.parametrize("condition",CONDITIONS)
def test_fresh_heldout_prediction_complete_and_separate_from_source(tmp_path,monkeypatch,condition):
    m=mod();source,_=fixture(tmp_path)
    monkeypatch.setattr(m,"_build_cnn",tiny)
    root=tmp_path/"fit";m.fit_specialist(source,root,**args(condition))
    doc=json.loads(source.read_text());items=[]
    for n,(dataset,split) in enumerate((("plantseg","test"),("plantcity","external"),("imtiaz","external"))):
        path=tmp_path/f"heldout-{n}.png";Image.new("RGB",(32,40),(100,120,n)).save(path)
        items.append(dict(image_id=f"heldout-{n}",group_id=f"heldout-{n}",dataset_id=dataset,split=split,
            image_path=path.name,image_sha256=m._sha(path),label_id=LABELS[n],eligibility="leaf"))
    target=tmp_path/"heldout.json";target.write_text(json.dumps(dict(doc,items=items)))
    output=tmp_path/"heldout.jsonl"
    m.predict_specialist(root/"selected.pt",target,output,source_manifest=source,synthetic=True)
    rows=[json.loads(s) for s in output.read_text().splitlines()]
    assert [r["dataset_id"] for r in rows]==["plantseg","plantcity","imtiaz"]
    assert len(rows)==3 and all(r["status"]=="valid" for r in rows)


def test_epoch_zero_owned_root_retry_and_svm_publication_retry(tmp_path,monkeypatch):
    m=mod();source,_=fixture(tmp_path);root=tmp_path/"retry"
    def failed(*a,**k):raise RuntimeError("injected failure before first update")
    monkeypatch.setattr(m,"_build_cnn",failed)
    with pytest.raises(RuntimeError):m.fit_specialist(source,root,**args("resnet50"))
    assert set(p.name for p in root.iterdir())=={"fit.json",".lock"}
    monkeypatch.setattr(m,"_build_cnn",tiny)
    m.fit_specialist(source,root,**args("resnet50"),resume=True)
    original=m._atomic
    def interrupted(path,writer):
        original(path,writer)
        if Path(path).name=="last.pt":raise OSError("publication interrupted")
    monkeypatch.setattr(m,"_atomic",interrupted)
    with pytest.raises(OSError):m.fit_specialist(source,tmp_path/"svm",**args("handcrafted_svm"))
    monkeypatch.setattr(m,"_atomic",original)
    monkeypatch.setattr(m,"_fit_svm",lambda *a,**k:pytest.fail("published SVM state must not refit"))
    m.fit_specialist(source,tmp_path/"svm",**args("handcrafted_svm"),resume=True)
    assert (tmp_path/"svm/selected.pt").exists()


def test_initializer_symlink_and_hash_refusal(tmp_path):
    m=mod();source,_=fixture(tmp_path);p=tmp_path/"weights.pth";p.write_bytes(b"not-pinned")
    link=tmp_path/"link.pth";link.symlink_to(p)
    for path in (p,link):
        with pytest.raises(ValueError):m.fit_specialist(source,tmp_path/"out",**dict(args("resnet50"),encoder_weights=path))
        assert not (tmp_path/"out").exists()


def test_checkpoint_recipe_and_source_change_refuse(tmp_path,monkeypatch):
    import torch
    m=mod();source,val=fixture(tmp_path);root=tmp_path/"fit"
    monkeypatch.setattr(m,"_build_cnn",tiny);m.fit_specialist(source,root,**args("resnet50"))
    saved=torch.load(root/"selected.pt",weights_only=True)
    saved["binding"]["recipe"]["learning_rate"]=.2
    torch.save(saved,root/"selected.pt")
    monkeypatch.setattr(m,"_build_cnn",lambda *a,**k:pytest.fail("tampered checkpoint reached model"))
    with pytest.raises(ValueError):m.predict_specialist(root/"selected.pt",val,tmp_path/"p.jsonl",source_manifest=source,synthetic=True)
    source.write_bytes(source.read_bytes()+b" ")
    with pytest.raises(ValueError):m.fit_specialist(source,root,**args("resnet50"),resume=True)
