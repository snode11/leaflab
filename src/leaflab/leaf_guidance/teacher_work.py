"""Finite Fit-only teacher queue and checked target join. No acquisition on import."""
import copy
from .contracts import canonical,digest,identity,require,validate_pack,TEACHERS
from .preparation import teacher_request,parse_teacher


def bind_pixels(task,pins):
    require(type(pins) is list and len(pins)==4,'four prepared pixel pins required')
    for pin in pins:identity(pin)
    task={k:v for k,v in task.items() if k!='request_sha256'}
    task['prepared_pixel_sha256']=pins
    return dict(task,request_sha256=digest(task))


def prompt(task):
    """Only image order/region geometry/class context; no query labels/filenames."""
    regions=[]
    for i,c in enumerate(task['comparisons']):
        regions.append(dict(index=i,query_image=1,query_box=c['query_box'],reference_image=2+i//4,
            reference_box=c['reference_box'],reference_disease=c['reference_disease']))
    return task['prompt']+'\nImages: query first, then early-blight, late-blight, leaf-mold references. '+\
        'Boxes are normalized [left,top,right,bottom] on each provided image.\n'+canonical(regions)+\
        '\nCopy this request_sha256 exactly: '+task['request_sha256']


def acquire(pack,teacher,image_loader,generate,*,batch_size,checkpoint,publish):
    validate_pack(pack);require(teacher in TEACHERS,'teacher differs')
    require(type(batch_size) is int and 1<=batch_size<=8,'teacher batch size 1..8 required')
    fit=[r for r in pack['rows'] if r['role']=='fit']
    for start in range(0,len(fit),batch_size):
        checkpoint();rows=fit[start:start+batch_size];batch=[]
        try:
            for row in rows:
                images,pixels=image_loader(row)
                task=bind_pixels(teacher_request(row,teacher,pack['profile']['teacher_pins'][teacher]),pixels)
                batch.append((task,images))
            checkpoint();raw=generate(batch)
            require(type(raw) is list and len(raw)==len(rows),'teacher batch count differs')
            for row,(task,_),text in zip(rows,batch,raw):
                target,receipt=parse_teacher(text,task)
                publish(dict(sample_id=row['sample_id'],request=task,target=target,receipt=receipt))
            checkpoint()
        finally:
            for _,images in batch:
                for image in images:
                    if hasattr(image,'close'):image.close()


def join(pack,records):
    validate_pack(pack);require(records and set(records)<=set(TEACHERS),'explicit teacher records required')
    result=copy.deepcopy(pack);fit={r['sample_id']:r for r in result['rows'] if r['role']=='fit'}
    # Do not carry previous/generated guidance through a supposedly fresh join.
    for row in result['rows']:row['guidance']={}
    for family,items in records.items():
        seen=set()
        for item in items:
            sid=item['sample_id'];require(sid in fit and sid not in seen,'unique Fit target required');seen.add(sid)
            expected=bind_pixels(teacher_request(fit[sid],family,pack['profile']['teacher_pins'][family]),item['request']['prepared_pixel_sha256'])
            require(canonical(item['request'])==canonical(expected),'teacher request changed')
            target,receipt=parse_teacher(item['receipt']['raw_text'],expected)
            require(canonical(item['target'])==canonical(target) and canonical(item['receipt'])==canonical(receipt),'teacher target/receipt changed')
            fit[sid]['guidance'][family]=target
        require(seen==set(fit),'complete Fit teacher stream required')
    return validate_pack(result)
