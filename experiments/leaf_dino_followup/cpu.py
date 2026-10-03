"""Future fixed-panel CPU engineering measurement; explicit execution only."""
import argparse
import hashlib
from pathlib import Path
import platform
import resource
import sys
import time

from experiments.leaf_adaptation.protocol import validate_authority, SOURCES, LABELS
from experiments.leaf_refinement.assets import digest,json_bytes,local_path,read_json,write_new
from .train import load_adapted,read_image,_bound,_time_check


def select_panel(authority):
    rows=validate_authority(authority).values();panel=[]
    for source in SOURCES:
        for label in LABELS:
            cell=sorted((r for r in rows if r['dataset_id']==source and r['label_id']==label),key=lambda r:r['image_id'])
            if len(cell)<2:raise ValueError('two source-fitting images per cell required')
            panel.extend(cell[:2])
    return panel


def _summary(values):
    ordered=sorted(values)
    def percentile(q):
        index=(len(values)-1)*q;low=int(index);high=min(low+1,len(values)-1)
        return ordered[low]+(ordered[high]-ordered[low])*(index-low)
    return dict(n=len(values),raw=values,p50=percentile(.5),p95=percentile(.95),
        percentile_method='linear interpolation at (n-1)*q')


def measure_cpu(authority,admission_path,image_root,fit_dir,output,*,max_seconds,execute=False):
    if execute is not True:raise ValueError('explicit CPU measurement execution required')
    deadline=_bound(max_seconds);output=local_path(output);root=local_path(image_root)
    if output.exists() or not output.parent.is_dir() or not root.is_dir():
        raise ValueError('fresh output with existing parent and image root required')
    panel=select_panel(authority)
    import torch
    old_threads=torch.get_num_threads();old_matmul=torch.backends.cuda.matmul.allow_tf32;old_cudnn=torch.backends.cudnn.allow_tf32
    try:
        torch.set_num_threads(2);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        started=time.perf_counter();model,receipt=load_adapted(admission_path,fit_dir);cold=time.perf_counter()-started
        expected=dict(stage='final',job_id='final-20260926-R',arm='R',base_seed=20260926,actual_seed=20260926,fold=None,
            authority_sha256=digest(authority),fit_image_ids=sorted(r['image_id'] for r in authority['records']),held_image_ids=[],complete=True)
        if any(receipt.get(k)!=v for k,v in expected.items()):raise ValueError('prespecified final R/source authority required')
        if any(p.device.type!='cpu' or p.dtype!=torch.float32 for p in model.parameters()):
            raise ValueError('CPU FP32 restored model required')
        model.eval();end_to_end=[];model_only=[];pixels=[]
        with torch.inference_mode():
            for row in panel:
                _time_check(deadline);image=read_image(row,root)[None];pixels.append(image)
                if not torch.isfinite(model(image)).all():raise ValueError('nonfinite CPU warmup')
            for _ in range(2):
                for row in panel:
                    _time_check(deadline);start=time.perf_counter();value=model(read_image(row,root)[None])
                    end_to_end.append((time.perf_counter()-start)*1000)
                    if not torch.isfinite(value).all():raise ValueError('nonfinite CPU result')
            for _ in range(2):
                for image in pixels:
                    _time_check(deadline);start=time.perf_counter();value=model(image)
                    model_only.append((time.perf_counter()-start)*1000)
                    if not torch.isfinite(value).all():raise ValueError('nonfinite CPU result')
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result=dict(schema_version=1,kind='leaf_dino_followup_cpu',complete=True,engineering=True,accuracy_measured=False,
            automatic_promotion=False,source_authority_sha256=digest(authority),panel_image_ids=[r['image_id'] for r in panel],
            panel_sha256=digest(panel),selection='two minimum sorted image IDs per source/class fitting cell',
            job_id=receipt['job_id'],checkpoint_sha256=receipt['outputs']['adapted.pt'],checkpoint_bytes=receipt['adapted_bytes'],
            fit_receipt_sha256=digest(receipt),cpu_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            parameter_count=sum(p.numel() for p in model.parameters()),cold_restore_seconds=cold,warmup_calls=12,
            timed_passes=2,end_to_end_ms=_summary(end_to_end),model_only_ms=_summary(model_only),
            peak_process_rss_bytes=rss if sys.platform=='darwin' else rss*1024,
            environment=dict(python=sys.version,torch=str(torch.__version__),platform=platform.platform(),
                # Linux may return no processor description; never invent one.
                machine=platform.machine(),processor=platform.processor() or 'unavailable',cpu_threads=torch.get_num_threads(),device='cpu',dtype='float32'),
            limits='One fixed source panel; no accuracy, thermal, UI, concurrent-load or deployment claim. Peak RSS includes restore/process overhead.')
        _time_check(deadline);write_new(output,json_bytes(result)+b'\n');return result
    finally:
        torch.set_num_threads(old_threads);torch.backends.cuda.matmul.allow_tf32=old_matmul;torch.backends.cudnn.allow_tf32=old_cudnn


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('authority','admission','image-root','fit-dir','output'):parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--max-seconds',required=True,type=float);parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    measure_cpu(read_json(args.authority),args.admission,args.image_root,args.fit_dir,args.output,
        max_seconds=args.max_seconds,execute=args.execute)


if __name__=='__main__':main()
