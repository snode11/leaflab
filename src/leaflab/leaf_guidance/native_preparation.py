"""Remote-only feature preparation. No downloads, retraining or bank rewriting."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

from .contracts import canonical,identity,require,validate_pack
from .inventory import pinned,unique
from .preparation import ReferenceIndex
from leaflab.storage.files import read_bytes,safe_path


def prepare(roles,predictions,backend,*,batch_size,checkpoint,publish):
    require(type(batch_size) is int and 1<=batch_size<=64,'batch size 1..64 required')
    def references():
        for record in roles['references']:
            checkpoint();yield backend.reference(record)
    index=ReferenceIndex(references());result=[]
    for start in range(0,len(roles['queries']),batch_size):
        checkpoint();records=roles['queries'][start:start+batch_size]
        captures=backend.extract(records);require(len(captures)==len(records),'capture count differs')
        checkpoint()
        for record,capture in zip(records,captures):
            require(all(capture[k]==record[k] for k in ('sample_id','group_id','image_sha256','label')),'capture identity differs')
            scores=predictions.get(record['sample_id'])
            if scores is None:checkpoint();scores=backend.prediction(record)
            row=index.prepare(capture,source=record['source'],role=record['role'],exposed=record['exposed'],probabilities=scores)
            publish(row);result.append(row)
    return result


class NativeBackend:
    def __init__(self,config,root,profile):
        require(platform.system()=='Linux','real feature work requires the approved remote Linux host')
        import torch
        require(torch.cuda.is_available(),'CUDA host required; no local fallback')
        from experiments.leaf_refinement.cache import FeatureCache
        from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
        from experiments.leaf_refinement.assets import digest,ENCODER_SHA256
        self.root=root;self.config=config;self.profile=profile;self.torch=torch
        self.images=safe_path(Path(config['image_root']));self.encoder=None;self.classifier=None
        manifest=pinned(config['reference_manifest'],root)
        ref=manifest['reference']
        cache_identity=dict(schema_version=1,encoder_identity=ref['encoder_identity'],preprocess_identity=ref['preprocess_identity'])
        require(ref['preprocess_identity']==PREPROCESS_IDENTITY and digest(cache_identity)==ref['cache_identity_sha256'],
                'original cache preprocessing/identity differs')
        require(ref['encoder_identity']['weights_sha256']==profile['encoder_sha256']==ENCODER_SHA256,'encoder weight lineage differs')
        self.cache=FeatureCache(safe_path(Path(config['reference_cache'])),cache_identity)
        self.encoder_identity=ref['encoder_identity']
        self.loads=0;self.captures=0;self.fresh_predictions=0
        torch.set_num_threads(2);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False

    def raw(self,record):
        relative=Path(record['image_path'])
        require(not relative.is_absolute() and '..' not in relative.parts,'unsafe image path')
        return read_bytes(self.images/relative,8*2**20,record['image_sha256'])

    def reference(self,record):
        cls,patches=self.cache.get(dict(image_id=record['sample_id'],image_sha256=record['image_sha256']))
        return dict(record,cls=cls.tolist(),patches=patches.tolist())

    def extract(self,records):
        from experiments.leaf_refinement.assets import load_encoder
        from experiments.leaf_refinement.runtime import decode_image,preprocess
        from experiments.leaf_refinement.model import validate_tokens
        # Decode/verify actual requested images before paying for the first model load.
        images=[]
        try:
            for record in records:images.append(decode_image(self.raw(record)))
            tensors=[preprocess(image) for image in images]
        finally:
            for image in images:image.close()
        if self.encoder is None:
            self.encoder,observed=load_encoder(safe_path(Path(self.config['encoder_admission'])))
            require(observed==self.encoder_identity,'fresh encoder differs from retained references')
            self.encoder=self.encoder.to('cuda');self.loads+=1
        with self.torch.inference_mode():
            output=self.encoder.forward_features(self.torch.cat(tensors).to('cuda'))
            cls=output['x_norm_clstoken'];patches=output['x_norm_patchtokens'];validate_tokens(cls,patches)
            cls,patches=cls.cpu(),patches.cpu()
        self.captures+=len(records)
        return [dict(r,cls=cls[i].tolist(),patches=patches[i].tolist()) for i,r in enumerate(records)]

    def prediction(self,record):
        if self.classifier is None:
            from experiments.leaf_inference.backends import create_backend
            self.classifier=create_backend(self.profile['classifier'],self.root)
            require(self.classifier.identity['checkpoint_sha256']==self.profile['classifier_sha256'],'frozen classifier differs')
        output=self.classifier.predict_bytes(self.raw(record));self.fresh_predictions+=1
        from .contracts import LABELS
        require(output['labels']==list(LABELS),'classifier label order differs')
        return output['probabilities']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True);parser.add_argument('--sha256',required=True)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--max-seconds',type=int,default=3600)
    args=parser.parse_args();require(1<=args.max_seconds<=14400,'finite 1..14400 second preparation required')
    root=safe_path(args.root.absolute());out=safe_path(args.output.absolute());started=time.monotonic()
    config=json.loads(read_bytes(args.config.absolute(),2**20,args.sha256),object_pairs_hook=unique)
    roles=pinned(config['roles'],root);predictions=pinned(config['predictions'],root)
    require(roles['kind']=='development' and roles['test_status']=='not_admitted','development roles required')
    require(all(r['role'] in ('fit','tune','calibration') and r['exposed'] is True for r in roles['queries']),'closed exposed development population required')
    profile=config['profile'];cached=predictions[profile['classifier']]
    require(cached['checkpoint_sha256']==profile['classifier_sha256'],'cached classifier differs')
    # Full row/profile validation happens before the final pack is published.
    backend=NativeBackend(config,root,profile)
    out.mkdir(parents=True,exist_ok=False)
    def write(name,value):
        raw=(canonical(value)+'\n').encode()
        with (out/name).open('xb') as f:f.write(raw)
        return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    def checkpoint():
        require(time.monotonic()-started<args.max_seconds,'preparation deadline exceeded')
    write('started.json',dict(config_sha256=args.sha256,kind='development',device='cuda',native_entered=False))
    try:
        with (out/'rows.jsonl').open('x',buffering=1) as stream:
            rows=prepare(roles,cached['available'],backend,batch_size=config.get('batch_size',16),checkpoint=checkpoint,
                publish=lambda row:stream.write(canonical(row)+'\n'))
        pack=validate_pack(dict(schema_version=1,kind='development',profile=profile,rows=rows))
        info=write('features.json',pack)
        write('completion.json',dict(status='complete',features=info,config_sha256=args.sha256,
            backbone_loads=backend.loads,query_captures=backend.captures,fresh_predictions=backend.fresh_predictions,
            reference_cache_count=len(roles['references']),elapsed_seconds=time.monotonic()-started,
            runtime=dict(torch=str(backend.torch.__version__),cuda=backend.torch.version.cuda,device='cuda',dtype='float32',tf32=False),
            note='Reference tokens retain historical CPU lineage; new query tokens are CUDA FP32. No numerical identity is claimed.',
            teachers_run=False,student_trained=False,test_evaluation='not_run'))
    except BaseException as exc:
        write('failure.json',dict(error_type=type(exc).__name__,message=str(exc)[:2000],
            backbone_loads=backend.loads,query_captures=backend.captures,fresh_predictions=backend.fresh_predictions))
        raise


if __name__=='__main__':main()
