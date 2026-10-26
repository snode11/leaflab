"""One finite remote family acquisition, with raw answers and no automatic retry."""
import argparse
import hashlib
import json
from pathlib import Path
import time
from .contracts import canonical,require,validate_pack,TEACHERS
from .inventory import unique,pinned
from .teacher_work import acquire
from leaflab.storage.files import read_bytes,safe_path


class PixelLoader:
    def __init__(self,root,rows):
        self.root=safe_path(root);self.rows={r['sample_id']:r for r in rows}
        require(len(self.rows)==len(rows),'duplicate governed image identity')

    def __call__(self,row):
        from PIL import Image
        from experiments.leaf_refinement.runtime import decode_image
        images=[];pins=[]
        try:
            for value in [row]+row['references']:
                record=self.rows[value['sample_id']]
                require(record['image_sha256']==value['image_sha256'],'teacher raw image identity differs')
                relative=Path(record['image_path']);require(not relative.is_absolute() and '..' not in relative.parts,'unsafe teacher image path')
                original=decode_image(read_bytes(self.root/relative,8*2**20,record['image_sha256']))
                try:prepared=original.resize((280,280),Image.Resampling.BICUBIC)
                finally:original.close()
                images.append(prepared);pins.append(hashlib.sha256(prepared.tobytes()).hexdigest())
            return images,pins
        except BaseException:
            for image in images:image.close()
            raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('config','features','root','output'):parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--config-sha256',required=True);parser.add_argument('--features-sha256',required=True)
    parser.add_argument('--teacher',choices=TEACHERS,required=True);parser.add_argument('--max-seconds',type=int,default=7200)
    args=parser.parse_args();require(1<=args.max_seconds<=43200,'finite teacher budget required')
    start=time.monotonic();root=safe_path(args.root.absolute());out=safe_path(args.output.absolute())
    config=json.loads(read_bytes(args.config.absolute(),2**20,args.config_sha256),object_pairs_hook=unique)
    pack=validate_pack(json.loads(read_bytes(args.features.absolute(),256*2**20,args.features_sha256),object_pairs_hook=unique))
    require(pack['kind']=='development','real teachers require development features')
    roles=pinned(config['roles'],root);teacher=config['teachers'][args.teacher]
    require(teacher['assets']['sha256']==pack['profile']['teacher_pins'][args.teacher],'teacher asset profile differs')
    assets=pinned(teacher['assets'],root);runtime=pinned(teacher['runtime'],root,limit=8*2**20)
    pixels=PixelLoader(safe_path(Path(config['image_root'])),roles['queries']+roles['references'])
    batch_size=teacher.get('batch_size',4);out.mkdir(parents=True,exist_ok=False)
    def write(name,value):
        with (out/name).open('x') as stream:stream.write(canonical(value)+'\n')
    def checkpoint():require(time.monotonic()-start<args.max_seconds,'teacher deadline exceeded')
    write('started.json',dict(family=args.teacher,features_sha256=args.features_sha256,config_sha256=args.config_sha256,
        asset_receipt_sha256=teacher['assets']['sha256'],runtime_receipt_sha256=teacher['runtime']['sha256'],native_entered=False))
    count=0;valid=0
    try:
        from .native_teachers import load
        checkpoint();generator=load(assets,runtime,args.teacher,batch_size=batch_size);checkpoint()
        write('model-loaded.json',dict(family=args.teacher,device='cuda',precision='bfloat16',loads=1))
        with (out/'targets.jsonl').open('x',buffering=1) as stream:
            def publish(record):
                nonlocal count,valid
                stream.write(canonical(record)+'\n');count+=1;valid+=record['receipt']['status']=='valid'
                print(json.dumps(dict(family=args.teacher,completed=count,valid=valid)),flush=True)
            acquire(pack,args.teacher,pixels,generator,batch_size=batch_size,checkpoint=checkpoint,publish=publish)
        raw=read_bytes(out/'targets.jsonl',64*2**20)
        write('completion.json',dict(status='complete',family=args.teacher,count=count,valid=valid,
            features_sha256=args.features_sha256,config_sha256=args.config_sha256,
            targets=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),elapsed_seconds=time.monotonic()-start,
            invalid_handling='retained and masked; no retry',student_trained=False))
    except BaseException as exc:
        write('failure.json',dict(error_type=type(exc).__name__,message=str(exc)[:2000],completed=count,valid=valid))
        raise


if __name__=='__main__':main()
