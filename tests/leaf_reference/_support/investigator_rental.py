import hashlib
import importlib
import json


def module():
    assert importlib.util.find_spec('experiments.leaf_reference.investigator_rental') is not None, 'rental runner missing'
    return importlib.import_module('experiments.leaf_reference.investigator_rental')


def generated_root(tmp_path):
    m=module()
    from PIL import Image
    from experiments.leaf_reference.data import LABELS
    # A portable generated kit exercises real optimizer and inference, not disease efficacy.
    root=tmp_path; images=root/'data/images'; images.mkdir(parents=True)
    rows=[]
    for split,sources in [('train',('plantseg','plantvillage')),('validation',('plantseg','plantvillage')),
                          ('external',('plantcity','imtiaz')),('test',('plantseg',))]:
        for source in sources:
            for label in LABELS:
                key=f'{source}-{split}-{label}'; file=images/(key+'.png')
                Image.new('RGB',(72,80),(20+len(rows)*8,60,100)).save(file)
                rows.append(dict(image_id=key,group_id=key,dataset_id=source,split=split,label_id=label,
                    eligibility='leaf',image_path=file.name,image_sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
    (root/'cohort.json').write_text('{"generated":true}\n')
    base=dict(schema_version=1,synthetic=True,workflow='automatic_leaf_whole_image_v1',
              input_kind='whole_image',image_root=str(images),labels=list(LABELS),
              source_cohort=str(root/'cohort.json'),source_cohort_sha256=m.digest(root/'cohort.json'))
    for name,items in [('source',[r for r in rows if r['split'] in ('train','validation')]),
                       ('validation',[r for r in rows if r['split']=='validation']),
                       ('heldout',[r for r in rows if r['split'] in ('external','test')])]:
        m.write_json(root/f'data/manifests/{name}.json',dict(base,items=items))
    m.write_json(root/'experiments/leaf_reference/investigator_rental/recipe.json',
        dict(schema_version=1,synthetic=True,fit={**m.RECIPE,'epochs':1,'policy_epochs':1,'image_size':64,'threads':1}))
    m.write_json(root/'data/manifests/receipt.json',dict(schema_version=1,outputs={
        name:dict(filename=name+'.json',count=len(json.loads((root/f'data/manifests/{name}.json').read_text())['items']),
                  sha256=m.digest(root/f'data/manifests/{name}.json')) for name in ('source','validation','heldout')}))
    return root
