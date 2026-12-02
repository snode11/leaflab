from pathlib import Path

from .investigator_evaluate import canonical, save, sha

LABELS=['early_blight','late_blight','leaf_mold']


def authority(tmp_path):
    from PIL import Image
    root=tmp_path/'images';root.mkdir()
    records=[]
    roles=[(s,r) for s in ('plantseg','plantvillage') for r in ('train','validation')]
    roles += [('plantseg','test'),('plantcity','external'),('imtiaz','external')]
    for s,r in roles:
        for label in LABELS:
            name=f'{s}-{r}-{label}';p=root/(name+'.png')
            Image.new('RGB',(16,16),(len(records)*9,10,20)).save(p)
            records.append(dict(image_id=name,dataset_id=s,split=r,group_id=name,label_id=label,
                eligibility='leaf',image_path=p.name,image_sha256=sha(p.read_bytes())))
    base=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',input_kind='whole_image',
              labels=LABELS,image_root=str(root),source_cohort='generated',source_cohort_sha256='a'*64)
    paths={}
    for kind in ('source','validation','external'):
        items=[r for r in records if (r['split'] in ('train','validation') if kind=='source' else
                 r['split']=='validation' if kind=='validation' else r['split'] in ('test','external'))]
        paths[kind]=tmp_path/(kind+'.json');save(paths[kind],dict(base,items=sorted(items,key=lambda r:r['image_id'])))
    return paths


def publish(path,rows,binding):
    raw=b''.join(canonical(r)+b'\n' for r in rows);path.write_bytes(raw)
    save(Path(str(path)+'.binding.json'),dict(binding,output_sha256=sha(raw)))
