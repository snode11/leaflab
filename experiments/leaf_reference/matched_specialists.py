"""Fresh leaf-only ResNet/EfficientNet/SVM fits; offline, no historical fits.

Reuse leaf admission, transforms and atomic selected/resume publication. The
small HOG/LBP/HSV helper preserves tomato_study.specialists' accepted numerical
recipe without packaging that historical experiment or its fitted artifacts.
SVM pickle bytes are trusted-local artifacts, never arbitrary uploaded models.
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import warnings

import numpy as np
from PIL import Image

from .automatic_train import load_automatic_inputs, _restore_exports
from .blindfold_train import _images, code_hashes as leaf_code_hashes
from .data import LABELS, _items, _check_leakage
from .train import _atomic, _chunks, _device, _json_bytes, _sha, validate_fit_config

METHOD_ID = "matched_leaf_specialists_v1"
CONDITIONS = ("resnet50", "efficientnet_b0", "handcrafted_svm")
INITIALIZERS = {
    "resnet50": "11ad3fa62ca79e40addfd354a8ec4b7c75143b3038b8d2a807fbc68deab379ca",
    "efficientnet_b0": "7f5810bc96def8f7552d5b7e68d53c4786f81167d28291b21c0d90e1fca14934",
}
IDENTITY_FIELDS = ("image_id", "dataset_id", "group_id", "image_sha256", "split")


def recipe(condition):
    if condition not in CONDITIONS:
        raise ValueError("unknown matched specialist condition")
    common = dict(seed=20260921, labels=list(LABELS), selection="pooled-source-validation-macro-f1-earliest-tie")
    if condition == "handcrafted_svm":
        return dict(common, features="HOG-LBP-HSV-8166-v1", image_size=128, resize="lanczos",
                    scaler="train-only-standard", candidates=[.1, 1., 10.], solver_seed=0,
                    solver="LinearSVC-dual-auto", max_iter=10000, tol=.0001,
                    selection="plantseg-validation-only-macro-f1-smaller-C-tie", validation_refit=False)
    return dict(common, epochs=10, batch_size=16, learning_rate=.001, weight_decay=.0001,
                optimizer="AdamW", precision="float32", image_size=224, threads=2,
                resize="exif-rgb-direct-bilinear", flip="blindfold-seed-id-epoch-p0.5",
                normalization="ImageNet", initial_weights="IMAGENET1K_V2" if condition == "resnet50" else "IMAGENET1K_V1")


def code_hashes():
    return {**leaf_code_hashes(), "matched_specialists.py": _sha(__file__)}


def _read_local(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("local artifact must not be a symlink")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("local artifact must be a regular file")
        raw = stream.read()
        after = os.fstat(stream.fileno())
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("local artifact changed while reading")
    return raw, hashlib.sha256(raw).hexdigest()


def _metadata(path, *, purpose, synthetic):
    if type(synthetic) is not bool:
        raise ValueError("synthetic must be explicit boolean")
    if synthetic:
        doc = json.loads(Path(path).read_text())
        if doc.get("synthetic") is not True:
            raise ValueError("synthetic fixture marker required")
        _items(doc.get("items"), Path(doc["image_root"]))
        _check_leakage(doc["items"])
    else:
        from .automatic_data import load_whole_image_manifest
        doc = load_whole_image_manifest(path, purpose=purpose)
    if (doc.get("labels") != list(LABELS) or doc.get("workflow") != "automatic_leaf_whole_image_v1"
            or doc.get("input_kind") != "whole_image"):
        raise ValueError("exact leaf-only label order/workflow required")
    if purpose == "train":
        for split in ("train", "validation"):
            rows = [r for r in doc["items"] if r["split"] == split]
            if {r["label_id"] for r in rows} != set(LABELS):
                raise ValueError("source requires all three labels per split")
        if any(r["split"] not in ("train", "validation") or r["dataset_id"] not in ("plantvillage", "plantseg") for r in doc["items"]):
            raise ValueError("source-only fitting required")
        if not synthetic and [sum(r["split"] == s for r in doc["items"]) for s in ("train", "validation")] != [580, 138]:
            raise ValueError("exact admitted 580/138 leaf source required")
    return doc


def _target_metadata(manifest, source, synthetic):
    target = _metadata(manifest, purpose="predict", synthetic=synthetic)
    items = target["items"]
    if all(i["split"] == "validation" for i in items):
        expected = {i["image_id"]: i for i in source["items"] if i["split"] == "validation"}
        if {i["image_id"]: i for i in items} != expected:
            raise ValueError("prediction requires exact source-validation population")
    else:
        if any(not ((i["dataset_id"] == "plantseg" and i["split"] == "test") or
                    (i["dataset_id"] in ("plantcity", "imtiaz") and i["split"] == "external")) for i in items):
            raise ValueError("prediction requires validation or governed heldout roles")
        for key in ("image_id", "image_sha256", "group_id"):
            if {i[key] for i in items} & {i[key] for i in source["items"]}:
                raise ValueError("heldout/source identity overlap")
        if not synthetic and {d:sum(i["dataset_id"] == d for i in items) for d in ("plantseg", "plantcity", "imtiaz")} != {"plantseg":39,"plantcity":842,"imtiaz":59}:
            raise ValueError("exact admitted 940 heldout records required")
    if not synthetic:
        for key in ("parent_manifest_sha256", "source_cohort_sha256", "decisions_sha256"):
            if target["admission"][key] != source["admission"][key]:
                raise ValueError("target admission parent differs from source")
    return target


def _new_model(condition):
    from torchvision import models
    return getattr(models, condition)(weights=None)


def _build_cnn(condition, initializer=None):
    import torch
    model = _new_model(condition)
    if initializer is not None:
        model.load_state_dict(torch.load(io.BytesIO(initializer), map_location="cpu", weights_only=True), strict=True)
    # Strict ImageNet state precedes replacing the original 1000-class head.
    if condition == "resnet50":
        model.fc = torch.nn.Linear(model.fc.in_features, 3)
    else:
        model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, 3)
    class Normalized(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.model = model
            self.register_buffer("mean", torch.tensor([.485,.456,.406])[None,:,None,None])
            self.register_buffer("std", torch.tensor([.229,.224,.225])[None,:,None,None])
        def forward(self, rgb):
            return self.model((rgb - self.mean) / self.std)
    return Normalized()


def _logits(model, inputs):
    import torch
    values = model(inputs)
    if not isinstance(values, torch.Tensor) or values.shape != (len(inputs), 3) or not torch.isfinite(values).all():
        raise ValueError("invalid_model_output")
    return values


def _macro(truth, predicted):
    values = []
    for c in range(3):
        tp = sum(a == c and b == c for a,b in zip(truth,predicted))
        denominator = sum(a == c for a in truth) + sum(b == c for b in predicted)
        values.append(2*tp/denominator if denominator else 0.)
    return sum(values)/3


def _validation(model, records, settings, device):
    import torch
    predicted=[]
    model.eval()
    with torch.inference_mode():
        for indices in _chunks(list(range(len(records))), settings["batch_size"]):
            batch=[records[i] for i in indices]
            values=_logits(model,_images(batch,seed=settings["seed"],epoch=0,training=False,device=device))
            predicted.extend(values.softmax(1).argmax(1).cpu().tolist())
    return _macro([LABELS.index(r["item"]["label_id"]) for r in records],predicted)


@contextmanager
def _fit_root(root, binding, resume):
    if root.is_symlink() or any((root / n).is_symlink() for n in ("fit.json","last.pt","selected.pt","history.json",".lock")):
        raise ValueError("fit paths must not be symlinks")
    allowed={"fit.json","last.pt","selected.pt","history.json",".lock"}
    if root.exists() and (set(p.name for p in root.iterdir()) - allowed or
            (any(root.iterdir()) and (not resume or not (root/"fit.json").exists()))):
        raise ValueError("existing/foreign output requires bound resume")
    root.mkdir(parents=True,exist_ok=True)
    fd=os.open(root/".lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=root/"fit.json"
        if path.exists():
            if json.loads(path.read_text()) != binding:
                raise ValueError("fit source/recipe/initializer/code identity changed")
        else:
            _atomic(path,lambda f:f.write(_json_bytes(binding)))
        yield
    finally:
        os.close(fd)


def _features(record):
    from skimage import color, feature
    raw,digest=_read_local(record["path"])
    if digest != record["item"]["image_sha256"]:
        raise ValueError("image changed after preflight")
    with Image.open(io.BytesIO(raw)) as image:
        rgb=np.asarray(image.convert("RGB").resize((128,128),Image.Resampling.LANCZOS),dtype=np.float32)/255
    gray=color.rgb2gray(rgb)
    hog=feature.hog(gray,orientations=9,pixels_per_cell=(8,8),cells_per_block=(2,2),block_norm="L2-Hys",feature_vector=True)
    lbp=feature.local_binary_pattern((gray*255).astype(np.uint8),16,2,method="uniform")
    hsv=color.rgb2hsv(rgb)
    values=np.concatenate([hog,np.histogram(lbp,bins=18,range=(0,18),density=True)[0]]+
                          [np.histogram(hsv[:,:,c],bins=16,range=(0,1),density=True)[0] for c in range(3)]).astype(np.float32)
    if values.shape != (8166,) or not np.isfinite(values).all():
        raise ValueError("invalid handcrafted features")
    return values


def _fit_svm(records, binding):
    import pickle
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import LinearSVC
    from sklearn.exceptions import ConvergenceWarning
    train=[r for r in records if r["item"]["split"] == "train"]
    validation=[r for r in records if r["item"]["split"] == "validation" and r["item"]["dataset_id"] == "plantseg"]
    if {r["item"]["label_id"] for r in validation} != set(LABELS):
        raise ValueError("SVM selector requires all three PlantSeg validation labels")
    x=np.stack([_features(r) for r in train]); v=np.stack([_features(r) for r in validation])
    y=[LABELS.index(r["item"]["label_id"]) for r in train]
    truth=[LABELS.index(r["item"]["label_id"]) for r in validation]
    best,score,selected=None,-1.,None
    diagnostics=[]
    for c in binding["recipe"]["candidates"]:
        model=make_pipeline(StandardScaler(),LinearSVC(C=c,random_state=0,dual="auto",max_iter=10000,tol=.0001))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            model.fit(x,y)
        current=_macro(truth,model.predict(v).tolist())
        diagnostics.append(dict(c=c,validation_macro_f1=current,iterations=int(np.max(model[-1].n_iter_)),
                                converged=not any(issubclass(w.category,ConvergenceWarning) for w in caught),
                                warnings=[str(w.message) for w in caught]))
        if current > score:
            best,score,selected=model,current,c
    return dict(pickle=pickle.dumps(best),selected_c=selected,validation_macro_f1=score,
                candidate_diagnostics=diagnostics,selection_count=len(validation))


def fit_specialist(manifest_path, output_dir, *, condition, encoder_weights=None, epochs=10,
                   batch_size=16, threads=2, seed=20260921, device="cpu", resume=False, synthetic=False):
    settings=recipe(condition)
    if (seed != 20260921 or (not synthetic and (epochs,batch_size,threads) != (10,16,2))):
        raise ValueError("fixed source-screen recipe required")
    validate_fit_config(mode="raw_crop",epochs=epochs,batch_size=batch_size,learning_rate=.001,image_size=224,seed=seed,threads=threads)
    doc=_metadata(manifest_path,purpose="train",synthetic=synthetic)
    source_sha=_sha(manifest_path)
    _,records=load_automatic_inputs(manifest_path,purpose="train",synthetic=synthetic)
    if source_sha != _sha(manifest_path):
        raise ValueError("source manifest changed during preflight")
    initializer=None; digest=None
    if condition in INITIALIZERS:
        if encoder_weights is not None:
            initializer,digest=_read_local(encoder_weights)
        if digest != INITIALIZERS[condition] and not (synthetic and encoder_weights is None):
            raise ValueError("pinned local ImageNet initializer required; no download/random fallback")
        settings.update(epochs=epochs,batch_size=batch_size,threads=threads)
    elif encoder_weights is not None:
        raise ValueError("SVM must fit fresh without any supplied model")
    import torch
    versions=dict(torch=str(torch.__version__),numpy=np.__version__)
    if condition == "handcrafted_svm":
        import sklearn, skimage
        versions.update(sklearn=sklearn.__version__,skimage=skimage.__version__)
    binding=dict(method_id=METHOD_ID,condition=condition,labels=list(LABELS),source_manifest_sha256=source_sha,
                 recipe=settings,initializer_sha256=digest,code_sha256s=code_hashes(),synthetic=synthetic,
                 device=device,versions=versions)
    out=Path(output_dir)
    with _fit_root(out,binding,resume):
        state=None
        if (out/"last.pt").exists():
            raw,_=_read_local(out/"last.pt")
            state=torch.load(io.BytesIO(raw),map_location="cpu",weights_only=True)
            if state.get("binding") != binding:
                raise ValueError("resume binding changed")
            _restore_exports(out,state)
            if state["summary"]["status"] == "complete":
                return state["summary"]
        elif (out/"selected.pt").exists() or (out/"history.json").exists():
            raise ValueError("selected files without resumable state")
        if condition == "handcrafted_svm":
            result=_fit_svm(records,binding)
            selected=dict(schema_version=1,method_id=METHOD_ID,condition=condition,labels=list(LABELS),
                          synthetic=synthetic,binding=binding,**result)
            buffer=io.BytesIO();torch.save(selected,buffer);payload=buffer.getvalue()
            summary={k:v for k,v in selected.items() if k not in ("pickle","binding")}
            summary.update(status="complete",source_manifest_sha256=source_sha,selected_sha256=hashlib.sha256(payload).hexdigest())
            state=dict(binding=binding,summary=summary,history=result["candidate_diagnostics"],selected_payload=payload,
                       selected_sha256=summary["selected_sha256"],previous_selected_sha256=None)
            _atomic(out/"last.pt",lambda f:torch.save(state,f));_restore_exports(out,state)
            return summary
        return _fit_cnn(records,out,binding,initializer,state)


def _fit_cnn(records,out,binding,initializer,state):
    import torch
    settings=binding["recipe"];old_threads=torch.get_num_threads()
    torch.set_num_threads(settings["threads"])
    try:
        torch.manual_seed(settings["seed"])
        device=_device(binding["device"])
        model=_build_cnn(binding["condition"],initializer).to(device)
        optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.0001)
        shuffle=torch.Generator().manual_seed(settings["seed"])
        start,history,best,payload=0,[],-1.,None
        if state:
            model.load_state_dict(state["model_state"],strict=True)
            optimizer.load_state_dict(state["optimizer_state"])
            torch.set_rng_state(state["torch_rng_state"]);shuffle.set_state(state["shuffle_state"])
            if device.type == "cuda":torch.cuda.set_rng_state_all(state["cuda_rng_state"])
            start,history,best,payload=state["epochs_done"],state["history"],state["best_metric"],state["selected_payload"]
        train=[r for r in records if r["item"]["split"] == "train"]
        validation=[r for r in records if r["item"]["split"] == "validation"]
        for epoch in range(start,settings["epochs"]):
            model.train();total=0.
            for indices in _chunks(torch.randperm(len(train),generator=shuffle).tolist(),settings["batch_size"]):
                batch=[train[i] for i in indices]
                x=_images(batch,seed=settings["seed"],epoch=epoch,training=True,device=device)
                y=torch.tensor([LABELS.index(r["item"]["label_id"]) for r in batch],device=device)
                optimizer.zero_grad(set_to_none=True)
                loss=torch.nn.functional.cross_entropy(_logits(model,x),y)
                if not torch.isfinite(loss):raise ValueError("nonfinite loss")
                loss.backward()
                if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                    raise ValueError("nonfinite gradient")
                optimizer.step();total+=float(loss.detach())*len(batch)
            metric=_validation(model,validation,settings,device)
            history.append(dict(epoch=epoch+1,loss=total/len(train),validation_macro_f1=metric))
            common=dict(schema_version=1,method_id=METHOD_ID,condition=binding["condition"],labels=list(LABELS),
                        synthetic=binding["synthetic"],binding=binding,
                        model_state={k:v.detach().cpu() for k,v in model.state_dict().items()})
            if metric > best:
                best=metric;buffer=io.BytesIO()
                torch.save(dict(common,selected_epoch=epoch+1,validation_macro_f1=metric),buffer);payload=buffer.getvalue()
            summary=dict(schema_version=1,method_id=METHOD_ID,condition=binding["condition"],synthetic=binding["synthetic"],
                         status="complete" if epoch+1 == settings["epochs"] else "running",epochs_done=epoch+1,
                         source_manifest_sha256=binding["source_manifest_sha256"],best_validation_macro_f1=best,
                         recipe=settings,selected_sha256=hashlib.sha256(payload).hexdigest())
            state=dict(common,optimizer_state=optimizer.state_dict(),epochs_done=epoch+1,best_metric=best,
                       history=history,summary=summary,torch_rng_state=torch.get_rng_state(),shuffle_state=shuffle.get_state(),
                       cuda_rng_state=torch.cuda.get_rng_state_all() if device.type == "cuda" else [],
                       selected_payload=payload,selected_sha256=summary["selected_sha256"],
                       previous_selected_sha256=_sha(out/"selected.pt") if (out/"selected.pt").exists() else None)
            _atomic(out/"last.pt",lambda f:torch.save(state,f));_restore_exports(out,state)
        return summary
    finally:
        torch.set_num_threads(old_threads)


def validate_rows(items, rows, condition, synthetic):
    """Pure metadata validation; resumable rows must form an exact ordered prefix."""
    if condition not in CONDITIONS or len(rows)>len(items):
        raise ValueError("invalid prediction condition/population")
    for item,row in zip(items,rows):
        if (not isinstance(row,dict) or any(k in row for k in ("label_id","true_label","true_label_id","truth"))
                or any(row.get(k)!=item[k] for k in IDENTITY_FIELDS)
                or type(row.get("schema_version")) is not int or row["schema_version"] != 1 or row.get("method_id") != METHOD_ID
                or row.get("condition") != condition or row.get("synthetic") is not synthetic):
            raise ValueError("prediction identity/order mismatch")
        if row.get("status") == "error":
            if (row.get("reason") != "invalid_model_output" or any(row.get(k) is not None for k in
                    ("predicted_label","probabilities","decision_scores"))):
                raise ValueError("invalid error row")
            continue
        svm=condition == "handcrafted_svm"
        values=row.get("decision_scores" if svm else "probabilities")
        other=row.get("probabilities" if svm else "decision_scores")
        if (row.get("status") != "valid" or other is not None or not isinstance(values,list) or len(values)!=3
                or any(type(v) not in (int,float) or not math.isfinite(v) for v in values)
                or (not svm and (any(not 0<=v<=1 for v in values) or abs(sum(values)-1)>1e-5))
                or row.get("predicted_label") != LABELS[max(range(3),key=values.__getitem__)]):
            raise ValueError("invalid prediction scores/decision")


def predict_specialist(checkpoint, manifest_path, output_path, *, source_manifest, device="cpu", synthetic=False):
    source=_metadata(source_manifest,purpose="train",synthetic=synthetic)
    target=_target_metadata(manifest_path,source,synthetic)
    raw,checkpoint_sha=_read_local(checkpoint)
    import torch
    saved=torch.load(io.BytesIO(raw),map_location="cpu",weights_only=True)
    binding=saved.get("binding",{});condition=saved.get("condition")
    if (condition not in CONDITIONS or saved.get("method_id") != METHOD_ID or saved.get("labels") != list(LABELS)
            or saved.get("synthetic") is not synthetic or binding.get("method_id") != METHOD_ID
            or binding.get("condition") != condition or binding.get("labels") != list(LABELS)
            or binding.get("source_manifest_sha256") != _sha(source_manifest)
            or binding.get("code_sha256s") != code_hashes() or binding.get("synthetic") is not synthetic):
        raise ValueError("fresh leaf checkpoint/source/code/label identity mismatch")
    expected=recipe(condition)
    if synthetic and condition in INITIALIZERS:
        for k in ("epochs","batch_size","threads"):expected[k]=binding.get("recipe",{}).get(k)
    if binding.get("recipe") != expected or (not synthetic and condition in INITIALIZERS and binding.get("initializer_sha256")!=INITIALIZERS[condition]):
        raise ValueError("checkpoint recipe/initializer changed")
    history=json.loads((Path(checkpoint).parent/"history.json").read_text())
    if history.get("status") != "complete" or history.get("selected_sha256") != checkpoint_sha:
        raise ValueError("checkpoint must be the complete retained selected artifact")
    prediction_binding=dict(schema_version=1,method_id=METHOD_ID,condition=condition,labels=list(LABELS),
        source_manifest_sha256=_sha(source_manifest),manifest_sha256=_sha(manifest_path),checkpoint_sha256=checkpoint_sha,
        code_sha256s=code_hashes(),recipe=expected,synthetic=synthetic,device=device)
    output=Path(output_path);side=output.with_suffix(output.suffix+".binding.json")
    if output.is_symlink() or side.is_symlink():raise ValueError("prediction symlink refused")
    completed=None
    if side.exists():
        old=json.loads(side.read_text());completed=old.pop("output_sha256",None)
        if old != prediction_binding:raise ValueError("prediction binding changed")
        if completed is not None and (not output.exists() or _sha(output)!=completed):
            raise ValueError("completed prediction bytes changed")
    elif output.exists():raise ValueError("prediction missing binding")
    content=output.read_bytes() if output.exists() else b""
    if content and not content.endswith(b"\n"):raise ValueError("partial line requires explicit recovery")
    rows=[json.loads(line) for line in content.splitlines()]
    validate_rows(target["items"],rows,condition,synthetic)
    if completed is not None and len(rows)!=len(target["items"]):raise ValueError("completed population incomplete")
    if len(rows)<len(target["items"]):
        _,records=load_automatic_inputs(manifest_path,purpose="predict",synthetic=synthetic)
        if _sha(manifest_path)!=prediction_binding["manifest_sha256"]:raise ValueError("target manifest changed")
        if condition == "handcrafted_svm":
            import pickle
            model=pickle.loads(saved["pickle"])
            if list(model.classes_)!=[0,1,2]:raise ValueError("SVM class order changed")
            target_device=None
        else:
            target_device=_device(device)
            model=_build_cnn(condition);model.load_state_dict(saved["model_state"],strict=True)
            model.to(target_device).eval()
        output.parent.mkdir(parents=True,exist_ok=True)
        if not side.exists():_atomic(side,lambda f:f.write(_json_bytes(prediction_binding)))
        for record in records[len(rows):]:
            row={k:record["item"][k] for k in IDENTITY_FIELDS}
            row.update(schema_version=1,method_id=METHOD_ID,condition=condition,synthetic=synthetic,
                       status="error",predicted_label=None,probabilities=None,decision_scores=None,reason="invalid_model_output")
            if condition == "handcrafted_svm":
                values=np.asarray(model.decision_function([_features(record)]))
                valid=values.shape==(1,3) and np.isfinite(values).all()
                scores=values[0].tolist() if valid else None
            else:
                x=_images([record],seed=0,epoch=0,training=False,device=target_device)
                try:
                    with torch.inference_mode():scores=_logits(model,x).softmax(1)[0].cpu().tolist()
                    valid=True
                except ValueError:
                    scores=None;valid=False
            if valid:
                row.update(status="valid",predicted_label=LABELS[max(range(3),key=scores.__getitem__)])
                row["decision_scores" if condition=="handcrafted_svm" else "probabilities"]=scores
                row.pop("reason")
            validate_rows([record["item"]],[row],condition,synthetic)
            with output.open("a",encoding="utf-8") as stream:
                stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+"\n");stream.flush();os.fsync(stream.fileno())
            rows.append(row)
    _atomic(side,lambda f:f.write(_json_bytes(dict(prediction_binding,output_sha256=_sha(output)))))
    return dict(status="complete",method_id=METHOD_ID,condition=condition,count=len(rows),output_sha256=_sha(output))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    for name in ("fit","predict"):
        p=commands.add_parser(name)
        p.add_argument("--manifest",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
        p.add_argument("--device",default="cpu");p.add_argument("--synthetic",action="store_true")
        if name=="fit":
            p.add_argument("--condition",choices=CONDITIONS,required=True)
            p.add_argument("--encoder-weights",type=Path);p.add_argument("--resume",action="store_true")
        else:
            p.add_argument("--checkpoint",type=Path,required=True)
            p.add_argument("--source-manifest",type=Path,required=True)
    args=vars(parser.parse_args(argv));command=args.pop("command")
    manifest,output=args.pop("manifest"),args.pop("output")
    try:
        result=fit_specialist(manifest,output,**args) if command=="fit" else predict_specialist(args.pop("checkpoint"),manifest,output,**args)
    except (OSError,ValueError) as exc:parser.exit(2,f"validation: {exc}\n")
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
