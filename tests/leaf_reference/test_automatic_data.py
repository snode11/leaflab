"""Whole-image metadata contracts, using generated non-image placeholder files."""
import hashlib
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest


def module():
    assert importlib.util.find_spec("experiments.leaf_reference.automatic_data") is not None
    return importlib.import_module("experiments.leaf_reference.automatic_data")


@pytest.fixture
def inputs(tmp_path):
    root=tmp_path/"original"; root.mkdir()
    records=[]
    for source,split in (("plantvillage","train"),("plantseg","validation"),("plantseg","test"),("plantcity","external"),("imtiaz","external")):
        for label in ("early_blight","late_blight","leaf_mold"):
            key=f"{source}-{split}-{label}"
            (root/(key+".jpg")).write_bytes(b"not an image; metadata must not decode or hash pixels")
            records.append(dict(image_id=key,dataset_id=source,split=split,label_id=label,group_id=key,
                                image_path=key+".jpg",image_sha256=hashlib.sha256(key.encode()).hexdigest()))
    key="excluded-generic"
    (root/(key+".jpg")).write_bytes(b"untouched")
    records.append({**records[0],"image_id":key,"group_id":key,"image_path":key+".jpg","image_sha256":"e"*64})
    cohort=root/"cohort.json"; cohort.write_text(json.dumps(dict(synthetic=False,records=records)))
    inventory=tmp_path/"inventory.json"
    inventory.write_text(json.dumps(dict(schema_version=1,synthetic=False,source_cohort=str(cohort),
        source_cohort_sha256=hashlib.sha256(cohort.read_bytes()).hexdigest(),image_root=str(root),
        labels=["early_blight","late_blight","leaf_mold"],items=[{**r,"eligibility":"pending"} for r in records])))
    decisions=tmp_path/"decisions.json"
    decisions.write_text(json.dumps(dict(schema_version=1,manifest_sha256=hashlib.sha256(inventory.read_bytes()).hexdigest(),
        reviewer_id="fixture-reviewer",provenance={"coverage_confirmed":True,"reviewed_images":16},
        decisions=[dict(image_id=r["image_id"],eligibility="non_leaf" if r["image_id"]==key else "leaf",
                        human_confirmed=True,reason="generated fixture decision") for r in records])))
    return inventory,decisions,tmp_path/"prepared"


def test_partition_provenance_and_immutable_rerun(inputs):
    m=module(); inventory,decisions,out=inputs
    before=inventory.read_bytes()
    paths=m.admit_whole_image(inventory,decisions,out)
    assert set(paths)=={"source","validation","heldout","receipt"}
    source=m.load_whole_image_manifest(paths["source"],purpose="train")
    assert len(source["items"])==6
    assert len(m.load_whole_image_manifest(paths["validation"],purpose="predict")["items"])==3
    assert len(m.load_whole_image_manifest(paths["heldout"],purpose="predict")["items"])==9
    assert source["admission"]["training_authorized"] is False
    assert source["workflow"]=="automatic_leaf_whole_image_v1"
    assert source["input_kind"]=="whole_image"
    assert "annotations_sha256" not in source["admission"]
    assert all(set(r)==set(json.loads(before)["items"][0]) and r["eligibility"]=="leaf" for r in source["items"])
    receipt=json.loads(paths["receipt"].read_text())
    assert receipt["excluded_count"]==1 and receipt["retained_count"]==15
    original={k:p.read_bytes() for k,p in paths.items()}
    m.admit_whole_image(inventory,decisions,out)
    assert all(p.read_bytes()==original[k] for k,p in paths.items())
    assert inventory.read_bytes()==before
    paths["source"].write_text("changed")
    with pytest.raises(ValueError,match="immutable"):
        m.admit_whole_image(inventory,decisions,out)


@pytest.mark.parametrize("fault",["missing","duplicate","binding","not_human","coverage","invented_organ"])
def test_invalid_decision_authority_refused(inputs,fault):
    m=module(); inv,dp,out=inputs; d=json.loads(dp.read_text())
    if fault=="missing":d["decisions"].pop()
    if fault=="duplicate":d["decisions"].append(d["decisions"][0])
    if fault=="binding":d["manifest_sha256"]="0"*64
    if fault=="not_human":d["decisions"][0]["human_confirmed"]=False
    if fault=="coverage":d["provenance"]["coverage_confirmed"]=False
    if fault=="invented_organ":d["decisions"][0]["eligibility"]="healthy"
    dp.write_text(json.dumps(d))
    with pytest.raises(ValueError):m.admit_whole_image(inv,dp,out)
    assert not out.exists()


@pytest.mark.parametrize("fault",["workflow","input_kind","admission","hash","role","labels","eligibility","groups","sha","class","annotations"])
def test_loader_rejects_wrong_workflow_or_training_authority(inputs,fault):
    m=module(); inv,dp,out=inputs; paths=m.admit_whole_image(inv,dp,out)
    p=paths["source"]; d=json.loads(p.read_text())
    if fault=="workflow":d["workflow"]="manual"
    if fault=="input_kind":d["input_kind"]="regions"
    if fault=="admission":d["admission"]["status"]="human_adjudicated_leaf_derivative"
    if fault=="hash":d["admission"]["decisions_sha256"]="bad"
    if fault=="role":d["admission"]["role"]="heldout"
    if fault=="labels":d["labels"].reverse()
    if fault=="eligibility":d["items"][0]["eligibility"]="pending"
    train=next(r for r in d["items"] if r["split"]=="train")
    val=next(r for r in d["items"] if r["split"]=="validation")
    if fault=="groups":val["group_id"]=train["group_id"]
    if fault=="sha":val["image_sha256"]=train["image_sha256"]
    if fault=="class":d["items"].remove(val)
    if fault=="annotations":d["annotations"]=[]
    p.write_text(json.dumps(d))
    with pytest.raises(ValueError):m.load_whole_image_manifest(p,purpose="train")


def test_training_refuses_validation_and_heldout_manifests(inputs):
    m=module(); paths=m.admit_whole_image(*inputs)
    for role in ("validation","heldout"):
        with pytest.raises(ValueError):m.load_whole_image_manifest(paths[role],purpose="train")


def test_canonical_cohort_mismatch_refused(inputs):
    m=module(); inv,dp,out=inputs; d=json.loads(inv.read_text())
    Path(d["source_cohort"]).write_text('{}')
    with pytest.raises(ValueError):m.admit_whole_image(inv,dp,out)


def test_relocation_preserves_authority_without_historical_path_access(inputs,tmp_path):
    m=module(); paths=m.admit_whole_image(*inputs)
    source=paths["source"]; original=json.loads(source.read_text())
    destination=tmp_path/"remote_images"; destination.mkdir()
    for item in original["items"]:
        (destination/item["image_path"]).write_bytes(b"metadata-only destination placeholder")
    # The copied metadata's old machine paths are deliberately unavailable.
    original["image_root"]="/not-present-on-this-host/images"
    original["source_cohort"]="/not-present-on-this-host/cohort.json"
    source.write_text(json.dumps(original))
    before=source.read_bytes(); out=tmp_path/"relocated.json"
    result=m.relocate_whole_image_manifest(source,destination,out)
    assert result==out
    actual=m.load_whole_image_manifest(out,purpose="train")
    assert actual["items"]==original["items"]
    assert actual["admission"]==original["admission"]
    assert actual["source_cohort"]==original["source_cohort"]
    assert actual["image_root"]==str(destination)
    assert actual["relocation"]["original_manifest_sha256"]==hashlib.sha256(before).hexdigest()
    assert actual["relocation"]["original_image_root"]==original["image_root"]
    after=out.read_bytes()
    m.relocate_whole_image_manifest(source,destination,out)
    assert out.read_bytes()==after and source.read_bytes()==before
    out.write_text("conflicting output")
    with pytest.raises(ValueError,match="immutable"):
        m.relocate_whole_image_manifest(source,destination,out)


@pytest.mark.parametrize("fault",["missing","escape","symlink","workflow","in_place"])
def test_relocation_rejects_unsafe_destination_or_identity(inputs,tmp_path,fault):
    m=module(); source=m.admit_whole_image(*inputs)["source"]
    d=json.loads(source.read_text()); root=tmp_path/"destination"; root.mkdir()
    for r in d["items"]:(root/r["image_path"]).write_bytes(b"x")
    out=tmp_path/"relocated.json"
    if fault=="missing":root=tmp_path/"missing"
    if fault=="escape":d["items"][0]["image_path"]="../outside.jpg"
    if fault=="symlink":
        alias=tmp_path/"alias"; alias.symlink_to(root,target_is_directory=True); root=alias
    if fault=="workflow":d["workflow"]="manual"
    if fault=="in_place":out=source
    source.write_text(json.dumps(d))
    before=source.read_bytes()
    with pytest.raises(ValueError):m.relocate_whole_image_manifest(source,root,out)
    assert source.read_bytes()==before


def test_relocation_cli_and_original_prepare_cli(inputs,tmp_path):
    module(); inv,decisions,out=inputs
    prepare=subprocess.run([sys.executable,"-B","-m","experiments.leaf_reference.automatic_data",
        "--inventory",str(inv),"--decisions",str(decisions),"--output",str(out)],capture_output=True,text=True)
    assert prepare.returncode==0,prepare.stderr
    source=out/"source.json"; doc=json.loads(source.read_text()); relocated=tmp_path/"relocated.json"
    run=subprocess.run([sys.executable,"-B","-m","experiments.leaf_reference.automatic_data","relocate",
        "--manifest",str(source),"--image-root",doc["image_root"],"--output",str(relocated)],capture_output=True,text=True)
    assert run.returncode==0,run.stderr
    assert Path(run.stdout.strip())==relocated
