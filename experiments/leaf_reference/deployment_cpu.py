"""Fixed laptop CPU benchmark: three warmups, twenty measured single-image calls."""
import argparse
import json
import math
from pathlib import Path
import statistics
import time

from .cross_source_train import load_cross_source, _views, _check_time
from .cross_source_runtime import _state, _environment
from .train import _sha, _atomic, _json_bytes


def benchmark(checkpoint, image):
    """Strict selected-state reload, never initialize from acquired base weights."""
    import torch
    checkpoint, image = Path(checkpoint), Path(image)
    if any(not p.is_file() or p.is_symlink() for p in (checkpoint, image)):
        raise ValueError('regular checkpoint and image required')
    image_sha = _sha(image); target = torch.device('cpu'); deadline = time.monotonic()+120
    record = dict(path=image, item=dict(image_sha256=image_sha))
    with _state(target):
        start = time.perf_counter()
        model, meta = load_cross_source(checkpoint, device='cpu')
        load_seconds = time.perf_counter()-start
        def predict(rows):
            _check_time(deadline,target)
            values = model(_views(rows,224,target,deadline))['fusion_probs']
            if (values.shape!=(len(rows),3) or not torch.isfinite(values).all()
                    or (values<0).any() or not torch.allclose(values.sum(1),torch.ones(len(rows)),atol=1e-6)):
                raise ValueError('finite normalized three-class scores required')
            return values
        times=[]
        with torch.inference_mode():
            for _ in range(3):predict([record])
            for _ in range(20):
                start=time.perf_counter();scores=predict([record]);times.append(time.perf_counter()-start)
            paired=predict([record,record])
            difference=float((paired-scores).abs().max())
            if difference>1e-6:raise ValueError('single/batch prediction parity failed')
        if _sha(image)!=image_sha or _sha(checkpoint)!=meta['checkpoint_sha256']:
            raise ValueError('benchmark inputs changed')
        _check_time(deadline,target)
        return dict(schema_version=1,method_id='leaf_deployment_cpu_benchmark_v1',complete=True,
            arm=meta['arm'],seed=meta['config']['seed'],labels=meta['labels'],
            checkpoint_sha256=meta['checkpoint_sha256'],checkpoint_bytes=checkpoint.stat().st_size,
            total_parameters=meta['total_parameters'],trainable_parameters=meta['parameter_count'],
            image_sha256=image_sha,image_size=224,view_count=10,device='cpu',threads=2,
            warmup_repeats=3,repeats=20,latency_seconds=times,mean_seconds=statistics.mean(times),
            median_seconds=statistics.median(times),p95_seconds=sorted(times)[math.ceil(.95*len(times))-1],
            load_seconds=load_seconds,probabilities=scores[0].tolist(),
            batch_parity_max_abs_diff=difference,batch_parity_tolerance=1e-6,
            timing_scope='file hashes + decode + normalized ten views + FP32 forward + score validation; load and warmup excluded',
            environment=_environment(target),limitation='One fixed source-training image; not throughput or field accuracy.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint',type=Path,required=True)
    parser.add_argument('--image',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args(argv)
    if args.output and (args.output.exists() or args.output.is_symlink() or args.output.absolute().resolve()!=args.output.absolute()):
        parser.error('fresh nonsymlink output required')
    result=benchmark(args.checkpoint,args.image)
    if args.output:_atomic(args.output,lambda f:f.write(_json_bytes(result)))
    else:print(json.dumps(result,indent=2,sort_keys=True))


if __name__=='__main__':main()
