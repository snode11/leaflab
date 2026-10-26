"""Invented geometric leaves AND scripted outputs, never scientific evidence."""
import hashlib
from pathlib import Path
from . import protocol as p
from .workflow import prepare,collect
from .saved import admit,BASE


def create_example(root):
    from PIL import Image,ImageDraw
    work=Path(root).absolute()/BASE/'generated-workflow';work.mkdir(parents=True,exist_ok=False)
    inputs=work/'inputs';inputs.mkdir();items=[]
    def save(name,image):
        path=inputs/name;image.save(path);return dict(path=name,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    for i,label in enumerate(p.LABELS):
        image=Image.new('RGB',(360,300),(233,229-i*8,214+i*5));draw=ImageDraw.Draw(image)
        leaf=Image.new('L',image.size);ld=ImageDraw.Draw(leaf);ld.ellipse((70,22,290,277),fill=255)
        draw.ellipse((70,22,290,277),fill=(65+i*9,133+i*8,67));draw.line((180,268,180,32),fill=(177,202,126),width=4)
        disease=Image.new('L',image.size);dd=ImageDraw.Draw(disease)
        for x,y in [(130,95),(212,146),(152,207)][:i+1]:
            box=(x-15,y-12,x+15,y+12);dd.ellipse(box,fill=255);draw.ellipse(box,fill=(143,89+i*6,45))
        items.append(dict(id=f'example_{i+1}',group_id=f'invented_leaf_{i+1}',source='Generated illustration',label=label,
            image=save(f'leaf{i}.png',image),leaf_mask=save(f'leafmask{i}.png',leaf),disease_mask=save(f'disease{i}.png',disease),
            annotation=dict(reviewed=True,reviewer='Generated illustration; no human annotation',uncertainty='All images, labels, masks and predictions here are invented for interface demonstration.')))
    manifest=dict(schema_version=1,kind='generated',scope='development_only',items=items,conditions=[
        dict(id=key,title=title,model_id='Scripted example — no model loaded',checkpoint_sha256=str(i+1)*64,recipe_sha256='3'*64)
        for i,(key,title) in enumerate([('before','Pretrained · illustration'),('after','Adapted · illustration')])])
    b=prepare(manifest,inputs,work/'bundle');iterator=iter(b['slots']);truth={x['id']:x['label'] for x in items}
    def invented(path,prompt,condition):
        slot=next(iterator);label=truth[slot['item_id']]
        p.require(prompt==slot['prompt'] and condition['id']==slot['condition'])
        # Explicitly scripted examples include improvements AND failure/shortcut cases.
        if (condition['id']=='before' and slot['item_id']=='example_2') or slot['variant'] in ('disease_removed','mismatched'):
            label=p.LABELS[(p.LABELS.index(label)+1)%3]
        if slot['variant']=='blank':return 'I cannot tell.'
        return 'ABC'[slot['order'].index(label)] if slot['answer_format']=='ids' else label
    collect(work/'bundle',work/'attempt',invented)
    return admit(root,work/'bundle',work/'attempt/records.jsonl',example=True)
