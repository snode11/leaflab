"""Actual model/optimizer/prediction/export integration on generated photos only."""
import hashlib
import json
from pathlib import Path
import runpy


def test_generated_24_fit_campaign_and_completed_resume(tmp_path):
    from PIL import Image
    from experiments.leaf_reference.data import LABELS
    from experiments.leaf_reference.cross_source_campaign import run_campaign
    from experiments.leaf_reference.cross_source_campaign_export import verify_campaign_archive
    factory=runpy.run_path(str(Path(__file__).with_name('test_challenger_run.py')))['source_fixture']
    source=factory(tmp_path/'images'); doc=json.loads(source.read_text()); targets=[]
    for dataset,split in (('plantseg','test'),('plantcity','external'),('imtiaz','external')):
        for label in LABELS:
            name=f'target-{dataset}-{label}'; path=source.parent/(name+'.png')
            Image.new('RGB',(76,82),(30+len(targets)*13,130,210)).save(path)
            targets.append(dict(image_id=name,dataset_id=dataset,group_id=name,label_id=label,
                split=split,eligibility='leaf',image_path=path.name,
                image_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    doc['items']=targets; target=source.parent/'heldout.json';target.write_text(json.dumps(doc))
    out=tmp_path/'campaign'
    kwargs=dict(image_root=source.parent,synthetic=True,epochs=1,image_size=64,max_seconds=300)
    result=run_campaign(source,target,None,out,**kwargs)
    assert result['ready_for_backup'] and result['completed_fits']==24 and result['prediction_streams']==12
    assert len(list(out.rglob('selected.pt')))==24
    assert len(list((out/'predictions').glob('*.jsonl')))==12
    for path in (out/'predictions').glob('*.jsonl'):
        assert len(path.read_text().splitlines())==9
    checked=verify_campaign_archive(tmp_path/'campaign.tar.gz')
    assert checked['verified'] and checked['selected_checkpoints']==24
    before={p.name:p.read_bytes() for p in (out/'queue.json',out/'queue-state.json',out/'completion.json')}
    again=run_campaign(source,target,None,out,resume=True,**kwargs)
    assert again==result
    assert before=={p.name:p.read_bytes() for p in (out/'queue.json',out/'queue-state.json',out/'completion.json')}
