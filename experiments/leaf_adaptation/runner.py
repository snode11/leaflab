"""Metadata-only check and explicit, bounded local execution. No implicit resume."""
import argparse
from decimal import Context, Decimal, InvalidOperation, localcontext
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from experiments.leaf_refinement.assets import local_path, read_bytes, valid_sha

CONFIG_FIELDS = {'schema_version', 'execution_authorized', 'prepared_root',
    'inventory_sha256', 'admission_path', 'admission_sha256', 'image_root',
    'output_root', 'device', 'producer_sha256', 'resource'}
CLOCK_FIELDS = {'started_at', 'deadline', 'max_campaign_seconds', 'fit_seconds',
                'evaluation_seconds', 'preservation_seconds'}
MONEY_FIELDS = {'cumulative_ceiling', 'observed_spend', 'outstanding', 'reserve',
                'hourly_rate', 'storage_transfer'}


def workload():
    return dict(fits=6, order=[f'fold-{f}-{a}' for f in range(3) for a in ('B', 'R')],
                final_fits=0, target_predictions=0, automatic_promotion=False)


def resource_stop(resource, now, *, remaining=0):
    """Preserve the original absolute clock and cumulative, not incremental, cap."""
    if type(resource) is not dict or set(resource) != CLOCK_FIELDS | MONEY_FIELDS:
        raise ValueError('closed resource fields required')
    for key in CLOCK_FIELDS:
        value = resource[key]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError('positive finite original clock bounds required')
    if type(now) not in (int, float) or not math.isfinite(now):
        raise ValueError('finite clock required')
    stop = min(resource['deadline'], resource['started_at'] + resource['max_campaign_seconds'])
    if now < resource['started_at'] or now + remaining + resource['preservation_seconds'] > stop:
        raise ValueError('original deadline exhausted')
    try:
        with localcontext(Context(prec=50)):
            values = {}
            for key in MONEY_FIELDS:
                raw = resource[key]
                if type(raw) is not str or len(raw) > 40:
                    raise ValueError('explicit decimal strings required')
                value = Decimal(raw)
                if not value.is_finite() or value < 0:
                    raise ValueError('finite nonnegative cost required')
                values[key] = value
            if not 0 < values['cumulative_ceiling'] <= 300 or values['reserve'] < 120:
                raise ValueError('cumulative ceiling/reserve authority exceeded')
            if values['observed_spend'] + values['outstanding'] < 20:
                raise ValueError('prior obligations cannot be erased')
            cost = sum(values[k] for k in ('observed_spend','outstanding','reserve','storage_transfer'))
            cost += values['hourly_rate'] * Decimal(str(resource['max_campaign_seconds'])) / 3600
            if cost > values['cumulative_ceiling']:
                raise ValueError('cumulative budget exceeded')
    except InvalidOperation as exc:
        raise ValueError('invalid decimal resource bound') from exc
    return stop - resource['preservation_seconds']


def validate_config(config, *, now):
    if type(config) is not dict or set(config) != CONFIG_FIELDS:
        raise ValueError('closed campaign configuration required')
    if type(config['schema_version']) is not int or config['schema_version'] != 1:
        raise ValueError('configuration version required')
    if type(config['execution_authorized']) is not bool or config['device'] not in ('cpu','cuda'):
        raise ValueError('explicit authorization and device required')
    for key in ('prepared_root','admission_path','image_root','output_root'):
        if type(config[key]) is not str:
            raise ValueError('absolute path string required')
        local_path(config[key])
    for key in ('inventory_sha256','admission_sha256','producer_sha256'):
        if not valid_sha(config[key]):
            raise ValueError('identity digest required')
    r = config['resource']
    resource_stop(r, now)
    resource_stop(r, r['started_at'], remaining=6*r['fit_seconds'] + r['evaluation_seconds'])
    return config


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate configuration field')
        result[key] = value
    return result


def load_config(path, expected_sha256, *, now):
    raw = read_bytes(path, maximum=64*1024)
    if not valid_sha(expected_sha256) or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError('configuration digest conflict')
    try:
        config = json.loads(raw, object_pairs_hook=_unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('valid configuration JSON required') from exc
    return validate_config(config, now=now)


def supervise(command, log_path, seconds):
    """Bound this owned process group; do not kill unrelated machine processes."""
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds <= 0:
        raise ValueError('positive worker bound required')
    with open(local_path(log_path), 'xb') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        try:
            code = process.wait(timeout=seconds)
        except BaseException as exc:
            try: os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            process.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                raise ValueError('worker deadline exhausted') from None
            raise
    if code != 0:
        raise ValueError('worker failed; preserve output, no automatic retry')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check','run','worker-fit','worker-evaluate'))
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('--execute', action='store_true', help='explicit operator opt-in; not spending approval')
    parser.add_argument('--fold', type=int, choices=(0,1,2), help=argparse.SUPPRESS)
    parser.add_argument('--arm', choices=('B','R'), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    from .campaign import preflight, execute_campaign
    prepared = preflight(args.config, args.config_sha256)
    if args.command == 'check':
        print(json.dumps(dict(workload(), execution_authorized=prepared['config']['execution_authorized'],
                              output_created=False), sort_keys=True))
    elif args.command == 'run':
        execute_campaign(prepared, execute=args.execute)
        from .export import export_campaign
        from experiments.leaf_refinement.assets import write_new, json_bytes
        root=local_path(prepared['config']['output_root'])
        receipt=export_campaign(root,root/'selected.tar.gz')
        write_new(root/'export_receipt.json',json_bytes(receipt)+b'\n')
        print(json.dumps(receipt,sort_keys=True))
    else:
        _worker(args,prepared)
    return 0


def _worker(args, prepared):
    """Private subprocess entry; a live parent must hold the fresh campaign lock."""
    import fcntl
    from .campaign import JOBS, validate_receipt, _publish
    from experiments.leaf_refinement.assets import read_json
    config=prepared['config']; root=local_path(config['output_root'])
    if args.execute is not True or config['execution_authorized'] is not True:
        raise ValueError('worker explicit opt-in and execution authority required')
    with open(root/'.lock','rb') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: pass
        else: raise ValueError('worker requires active campaign owner')
    if read_json(root/'campaign.json')['config_sha256'] != prepared['config_sha256']:
        raise ValueError('worker campaign configuration conflict')
    if args.command == 'worker-fit':
        if (args.fold,args.arm) not in JOBS:
            raise ValueError('exact fit job required')
        from .train import fit_fold
        fit_fold(prepared['authority'],Path(config['admission_path']),Path(config['image_root']),
                 root/'jobs'/f'fold-{args.fold}-{args.arm}',arm=args.arm,fold=args.fold,
                 max_seconds=config['resource']['fit_seconds'],device=config['device'])
    else:
        from .evaluate import evaluate
        streams={'B':[],'R':[]}
        for job in JOBS:
            _,rows=validate_receipt(root/'jobs'/f'fold-{job[0]}-{job[1]}',job,prepared)
            streams[job[1]].extend(rows)
        result=evaluate(prepared['authority'],streams,incumbent=prepared['incumbent']['rows'])
        _publish(root/'evaluation.json',result)


if __name__ == '__main__':
    raise SystemExit(main())
