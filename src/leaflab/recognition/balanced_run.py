"""Fixed v2 comparison. Source preparation never starts or rents a GPU.

Native execution requires a fresh explicit request on the authorized Linux host;
an independent GNU timeout owns the worker group. No downloads or implicit resume.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shutil
import signal
import socket
import subprocess
import sys
import time

from .balanced import CONDITIONS, METHOD, SEEDS, class_weights
from .data import LABELS, fit_rows
from .training import check_manifest, json_bytes

MANIFEST_SHA = 'bd43a01b35807f5937bd360eb3989a5b1b072a0a36fc4a0080b8740fded45089'
SCORER_SHA = 'cc18749fea23b02d8c3cdbc694bb617f6934ab2cb15769bba0ed0112b7548b42'


def write(path, value):
    with Path(path).open('xb') as stream:
        stream.write(json_bytes(value))


def readback_checkpoint(path, expected):
    """Verify the serialized checkpoint before publishing its evaluation."""
    import torch
    actual = torch.load(path, map_location='cpu', weights_only=True)

    def compare(a, b):
        if isinstance(b, torch.Tensor):
            if (not isinstance(a, torch.Tensor) or a.dtype != b.dtype or a.shape != b.shape
                    or not torch.isfinite(a).all() or not torch.equal(a, b.detach().cpu())):
                raise ValueError('checkpoint tensor readback differs')
        elif isinstance(b, dict):
            if not isinstance(a, dict) or a.keys() != b.keys():
                raise ValueError('checkpoint fields differ')
            for key in b:
                compare(a[key], b[key])
        elif isinstance(b, (list, tuple)):
            if type(a) is not type(b) or len(a) != len(b):
                raise ValueError('checkpoint sequence differs')
            for av, bv in zip(a, b):
                compare(av, bv)
        elif type(a) is not type(b) or a != b:
            raise ValueError('checkpoint metadata differs')

    compare(actual, expected)


def metrics(rows):
    if not rows or any(r['truth'] not in LABELS or r['label'] not in (*LABELS, None) for r in rows):
        raise ValueError('invalid evaluation rows')
    classes = {}
    for label in LABELS:
        count = sum(r['truth'] == label for r in rows)
        tp = sum(r['truth'] == r['label'] == label for r in rows)
        predicted = sum(r['label'] == label for r in rows)
        classes[label] = dict(rows=count, correct=tp, recall=tp/count if count else None,
                             f1=2*tp/(count+predicted) if count+predicted else None)
    # The cohort must support each class; never silently macro-average survivors.
    if any(c['rows'] == 0 for c in classes.values()):
        raise ValueError('all three evaluation classes required')
    correct = sum(r['label'] == r['truth'] for r in rows)
    return dict(rows=len(rows), correct=correct, accuracy=correct/len(rows),
        invalid=sum(r['label'] is None for r in rows), by_class=classes,
        macro_recall=sum(c['recall'] for c in classes.values())/3,
        macro_f1=sum(c['f1'] for c in classes.values())/3)


def paired(first, second):
    if [(r['image_id'], r['truth']) for r in first] != [(r['image_id'], r['truth']) for r in second]:
        raise ValueError('unpaired comparison')
    counts = dict(improved=0, regressed=0, both_correct=0, both_wrong=0)
    for a, b in zip(first, second):
        aa, bb = a['label'] == a['truth'], b['label'] == b['truth']
        counts['both_correct' if aa and bb else 'both_wrong' if not aa and not bb else 'improved' if aa else 'regressed'] += 1
    return counts


def fit_experiment(recognizer, manifest, loader, output, *, kind, scorer_sha,
                   seeds=SEEDS, epochs=3, deadline=None):
    import torch
    if (kind not in ('real', 'generated') or manifest.get('kind') != kind
            or not seeds or len(set(seeds)) != len(seeds) or not set(seeds) <= set(SEEDS)
            or type(epochs) is not int or not 1 <= epochs <= 3
            or kind == 'real' and (tuple(seeds) != SEEDS or epochs != 3 or deadline is None)):
        raise ValueError('unfrozen v2 queue or generated/real mismatch')
    check_manifest(manifest)
    weights = class_weights(manifest)
    if recognizer.weights != weights:
        raise ValueError('recognizer Fit weights differ')
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    digest = hashlib.sha256(json_bytes(manifest)).hexdigest()
    fit = fit_rows(manifest); evaluation = [r for r in manifest['items'] if r['role'] != 'fit']
    started = dict(method=METHOD, kind=kind, held_test=False, seeds=list(seeds), epochs=epochs,
        conditions=CONDITIONS, class_weights=weights, manifest_sha256=digest,
        scorer_source_sha256=scorer_sha, batch_size=8, learning_rate=.0001,
        rank=8, alpha=16, gate_strength=.5, scorer_retrained=False,
        execution='microbatch8_equal_image_loss_linear_patch_fp32_v4')
    write(out/'started.json', started); write(out/'manifest.json', manifest)
    progress = dict(kind=kind, stage='starting')
    runs = []; pairs = {}

    def guard():
        if deadline is not None and time.time() >= deadline:
            raise TimeoutError('absolute research deadline reached')

    def report(**values):
        progress.update(values, observed_epoch=time.time())
        temp = out/'progress.tmp'; temp.write_bytes(json_bytes(progress)); temp.replace(out/'progress.json')
        print(json.dumps(progress, sort_keys=True), flush=True)

    try:
        for seed in seeds:
            predictions = {}
            for condition in CONDITIONS:
                guard(); recognizer.reset(seed, condition)
                parameters = [p for a in recognizer.adapters for p in (a.a, a.b)]
                optimizer = torch.optim.AdamW(parameters, lr=.0001, weight_decay=0.)
                if kind == 'real': torch.cuda.reset_peak_memory_stats()
                before = time.monotonic(); losses = []
                report(stage='training', seed=seed, condition=condition, fit_examples=0,
                       fit_total=len(fit)*epochs, evaluation_done=0, epoch=0, train_seconds=0.)
                for epoch in range(epochs):
                    order = list(fit); random.Random(seed+epoch).shuffle(order)
                    for start in range(0, len(order), 8):
                        guard(); batch = order[start:start+8]
                        optimizer.zero_grad(set_to_none=True)
                        values = recognizer.backward_batch([loader(r) for r in batch], [r['label_id'] for r in batch])
                        if len(values) != len(batch) or not all(math.isfinite(v) for v in values):
                            raise ValueError('invalid training loss record')
                        losses.extend(values)
                        torch.nn.utils.clip_grad_norm_(parameters, 1., error_if_nonfinite=True)
                        optimizer.step()
                        if start == 0 or start % 80 == 0 or start+len(batch) == len(order):
                            report(epoch=epoch+1, fit_examples=len(losses), train_seconds=time.monotonic()-before)
                training_seconds = time.monotonic()-before
                name = f'{seed}-{condition}'
                checkpoint = recognizer.snapshot(digest, scorer_sha, kind=kind)
                torch.save(checkpoint, out/(name+'.pt'))
                readback_checkpoint(out/(name+'.pt'), checkpoint)
                report(stage='evaluation', fit_examples=len(losses))
                before = time.monotonic(); rows = []
                for item in evaluation:
                    guard(); prediction = recognizer.predict(loader(item))
                    rows.append(dict(prediction, image_id=item['image_id'], truth=item['label_id'],
                                     role=item['role'], dataset_id=item['dataset_id']))
                    if len(rows) % 20 == 0: report(evaluation_done=len(rows))
                summary = dict(metrics(rows), seed=seed, condition=condition, train_examples=len(losses),
                    train_seconds=training_seconds, evaluation_seconds=time.monotonic()-before,
                    final_unweighted_image_loss=losses[-1],
                    checkpoint_readback='pass',
                    peak_cuda_bytes=torch.cuda.max_memory_allocated() if kind == 'real' else None,
                    trainable_parameters=sum(p.numel() for p in parameters))
                for field, key in (('role', 'by_role'), ('dataset_id', 'by_dataset')):
                    summary[key] = {group: metrics([r for r in rows if r[field] == group])
                                    for group in sorted({r[field] for r in rows})}
                write(out/(name+'.json'), dict(summary=summary, predictions=rows))
                predictions[condition] = rows; runs.append(summary)
                report(stage='condition_completed', evaluation_done=len(rows))
            pairs[str(seed)] = {f'balanced_guided_vs_{other}': paired(predictions['balanced_guided'], predictions[other])
                               for other in CONDITIONS if other != 'balanced_guided'}
        report(stage='completed')
        aggregate = {}
        for condition in CONDITIONS:
            values = [r for r in runs if r['condition'] == condition]
            aggregate[condition] = dict(seeds=[r['seed'] for r in values])
            for metric in ('macro_recall', 'macro_f1', 'accuracy'):
                numbers = [r[metric] for r in values]
                aggregate[condition][metric] = dict(mean=sum(numbers)/len(numbers), min=min(numbers), max=max(numbers))
            recalls = [r['by_class']['early_blight']['recall'] for r in values]
            aggregate[condition]['early_blight_recall'] = dict(mean=sum(recalls)/len(recalls), min=min(recalls), max=max(recalls))
        primary = {}
        for seed in seeds:
            selected = {r['condition']: r for r in runs if r['seed'] == seed}
            a, b = selected['balanced_guided'], selected['balanced_uniform']
            primary[str(seed)] = {metric: a[metric]-b[metric] for metric in ('macro_recall','macro_f1','accuracy')}
            primary[str(seed)]['early_blight_recall'] = a['by_class']['early_blight']['recall']-b['by_class']['early_blight']['recall']
        result = dict(started, runs=runs, paired=pairs,
                      aggregate=aggregate, primary_deltas=primary,
                      limitation='Exposed development only; seeds are not independent photos; no automatic promotion.')
        write(out/'completed.json', result)
        inventory = [dict(path=p.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                     for p in sorted(out.iterdir()) if p.is_file()]
        write(out/'inventory.json', dict(kind=kind, files=inventory))
        return result
    except BaseException as exc:
        report(stage='failed')
        write(out/'failed.json', dict(error_type=type(exc).__name__, error=str(exc), automatic_retry=False))
        raise


def check_request(request, observed, now):
    required = {'schema','execute','issued_epoch','research_end_epoch','compute_end_epoch',
                'host','manifest','source_root','native_root','snapshot','scorer_checkpoint','output','instance_id'}
    if set(request) != required or request['schema'] != 'leaflab_balanced_run_request_v2' or request['execute'] is not True:
        raise ValueError('explicit complete v2 execution request required')
    times = [request[k] for k in ('issued_epoch','research_end_epoch','compute_end_epoch')]
    if (any(type(v) not in (int,float) or not math.isfinite(v) for v in times)
            or not 0 <= now-times[0] <= 600 or not 60 < times[1]-now <= 8*3600
            or times[1]-times[0] > 8*3600 or times[2]-times[1] < 1200
            or type(request['instance_id']) is not int or request['instance_id'] <= 0
            or request['host'] != observed):
        raise ValueError('fresh identity, fixed clock and preservation reserve required')
    for key in ('manifest','source_root','native_root','snapshot','scorer_checkpoint','output'):
        value = request[key]
        if type(value) is not str or not Path(value).is_absolute() or '..' in Path(value).parts:
            raise ValueError('absolute resolved asset/output paths required')
    return times[1]-now


def host_identity():
    gpu = subprocess.check_output(['nvidia-smi','--query-gpu=uuid','--format=csv,noheader'], text=True, timeout=10).strip().splitlines()
    if len(gpu) != 1:
        raise ValueError('one explicitly bound GPU required')
    return dict(hostname=socket.gethostname(), boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), gpu_uuid=gpu[0])


def read_request(path, expected_sha=None):
    path = Path(path)
    if not path.is_file() or path.resolve() != path.absolute() or path.stat().st_size > 16384:
        raise ValueError('small regular request file required')
    raw = path.read_bytes(); digest = hashlib.sha256(raw).hexdigest()
    if expected_sha is not None and digest != expected_sha:
        raise ValueError('request changed after release')
    return json.loads(raw), digest


def native_worker(request):
    from .training import load_image
    from .balanced_native import BalancedRecognizer
    from .continuation import reuse_scorer
    import torch
    if sys.platform != 'linux': raise ValueError('native worker requires Linux')
    check_request(request, host_identity(), time.time())
    manifest_path = Path(request['manifest']); scorer_path = Path(request['scorer_checkpoint'])
    for path, digest, bound in ((manifest_path, MANIFEST_SHA, 2**20), (scorer_path, SCORER_SHA, 4*2**20)):
        if path.resolve() != path or not path.is_file() or path.stat().st_size > bound or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('retained manifest/scorer checkpoint identity differs')
    manifest = json.loads(manifest_path.read_text()); check_manifest(manifest)
    out = Path(request['output'])
    if out.exists(): raise FileExistsError('fresh v2 output required')
    if (shutil.disk_usage(out.parent).free < 10*2**30 or not torch.cuda.is_available()
            or not torch.cuda.is_bf16_supported() or torch.cuda.get_device_properties(0).total_memory < 70*2**30):
        raise ValueError('existing CUDA BF16 80GB-class host and 10GiB disk headroom required')
    roots = dict(source=request['source_root'], native=request['native_root'])
    for row in manifest['items']:
        if time.time() >= request['research_end_epoch']: raise TimeoutError('preflight deadline')
        load_image(row['image'], roots)  # authenticates actual bytes/geometry; no audit mask access
    recognizer = BalancedRecognizer.from_local(request['snapshot'], class_weights(manifest))
    reuse_scorer(recognizer, scorer_path, 'whole_lora', MANIFEST_SHA)
    return fit_experiment(recognizer, manifest, lambda r: load_image(r['image'], roots), out,
                          kind='real', scorer_sha=SCORER_SHA, deadline=request['research_end_epoch'])


def execute_request(path):
    if sys.platform != 'linux': raise ValueError('native v2 execution requires Linux; Mac is preparation only')
    request, digest = read_request(path)
    seconds = check_request(request, host_identity(), time.time())
    if not shutil.which('timeout'): raise ValueError('independent GNU timeout required')
    out = Path(request['output'])
    if out.exists() or not out.parent.is_dir() or out.parent.resolve() != out.parent:
        raise ValueError('fresh output in an existing real directory required')
    # Exclusive marker is a one-shot release, not a resume signal.
    write(str(out)+'.launch.json', dict(request=request, request_sha256=digest, epoch=time.time(), automatic_retry=False))
    command = ['timeout','--signal=INT','--kill-after=10',str(int(seconds)-15)+'s',sys.executable,
               '-u','-B','-m','leaflab.recognition.balanced_run','--request',str(Path(path).absolute()),'--worker-sha',digest]
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false',
               OMP_NUM_THREADS='4', MKL_NUM_THREADS='4', CUDA_VISIBLE_DEVICES='0')
    child = None; status = 'failed'; error = None
    try:
        with Path(str(out)+'.log').open('xb') as log:
            child = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            write(str(out)+'.process.json', dict(pid=child.pid, stat=Path(f'/proc/{child.pid}/stat').read_text(), command=command))
            code = child.wait(timeout=seconds)
            if code: raise RuntimeError(f'worker exit {code}; details retained in {out.name}.log')
            status = 'completed'
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc))
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError: pass
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                child.wait()
        raise
    finally:
        write(str(out)+'.exit.json', dict(status=status, error=error, epoch=time.time(), automatic_retry=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', required=True)
    parser.add_argument('--worker-sha', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_sha:
        if sys.platform != 'linux': raise ValueError('native worker requires Linux')
        request, _ = read_request(args.request, args.worker_sha); native_worker(request)
    else:
        execute_request(args.request)


if __name__ == '__main__': main()
