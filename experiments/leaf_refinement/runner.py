"""Explicit SHA-bound local run boundary; no automatic rental/provider action."""
import argparse
from decimal import Decimal, InvalidOperation
import gc
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

FILE_KEYS = ('source_manifest','heldout_manifest','admission','cpu_receipt','budget','incumbent_inventory')
CODE_FILES = ('__init__.py','model.py','assets.py','runtime.py','cache.py','train.py',
              'evaluate.py','campaign.py','export.py','runner.py')
CONFIG_KEYS = {'schema_version','files','incumbent_root','cache_root','image_root',
               'campaign_root','archive_path','device','cache_max_seconds','code_sha256s'}


def effective_budget(value, *, now):
    """Other outstanding excludes the separately retained USD20 obligation."""
    from .campaign import _budget
    from .evaluate import require
    try:
        require(type(value) is dict and value.get('prior_obligation')=='20', 'explicit original USD20 obligation required')
        require(type(value.get('reserve')) is str and Decimal(value['reserve']).is_finite()
                and Decimal(value['reserve'])>=120, 'original USD120 reserve must be preserved')
        require(type(value.get('outstanding')) is str, 'explicit other outstanding required')
        require(Decimal(value['outstanding']).is_finite() and Decimal(value['outstanding'])>=0,
                'other outstanding cannot be negative or unknown')
        result=dict(value,outstanding=str(Decimal(value['outstanding'])+Decimal('20')))
        _budget(result,now)
        require(result['preservation_seconds']>=5, 'at least five seconds shutdown/preservation tail required')
        return result
    except (InvalidOperation,TypeError,KeyError) as exc:
        raise ValueError('invalid explicit original budget') from exc


def _path(value):
    from .campaign import _directory
    from .evaluate import require
    require(type(value) is str and Path(value).is_absolute(), 'explicit absolute local path required')
    path=Path(value)
    require(path.resolve()==path and not path.is_symlink(), 'real nonsymlink path required')
    _directory(path.parent)
    return path


def check(config_path, config_sha256):
    """Read/authenticate small metadata only; no image reads, writes or ML imports."""
    from .campaign import read_file, file_sha256, _budget
    from .evaluate import require, sha, prepare_incumbent, validate_cpu, identity_digest
    from .runtime import PREPROCESS_IDENTITY
    from .assets import SOURCE_REVISION, ENCODER_SHA256, ENCODER_BYTES
    from ..leaf_reference.cross_source_campaign_evaluate import admit_campaign
    config_path=_path(str(config_path))
    raw=read_file(config_path)
    require(sha(config_sha256) and hashlib.sha256(raw).hexdigest()==config_sha256, 'external config SHA mismatch')
    try:
        config=json.loads(raw)
        require(type(config) is dict and set(config)==CONFIG_KEYS
                and type(config['schema_version']) is int and config['schema_version']==1, 'closed versioned run configuration required')
        require(type(config['files']) is dict and set(config['files'])==set(FILE_KEYS), 'exact input file set required')
        paths={}; content={}
        for name,entry in config['files'].items():
            require(type(entry) is dict and set(entry)=={'path','sha256'} and sha(entry['sha256']), 'input path/digest required')
            paths[name]=_path(entry['path']);content[name]=read_file(paths[name])
            require(len(content[name])<=16*2**20 and hashlib.sha256(content[name]).hexdigest()==entry['sha256'], 'input digest mismatch')
        require(config['device'] in ('cpu','cuda'), 'explicit device required')
        require(type(config['cache_max_seconds']) in (int,float) and 0<config['cache_max_seconds']<float('inf'), 'finite cache duration required')
        for name in ('incumbent_root','cache_root','image_root','campaign_root','archive_path'):
            _path(config[name])
        require(Path(config['image_root']).is_dir() and Path(config['incumbent_root']).is_dir(), 'existing prepared input roots required')
        campaign=Path(config['campaign_root']);archive=Path(config['archive_path'])
        require(archive.parent.is_dir() and campaign.parent.is_dir(), 'existing output parents required')
        require(not campaign.exists() or campaign.is_dir(), 'campaign must be a directory')
        require(not Path(config['cache_root']).exists() or Path(config['cache_root']).is_dir(), 'cache must be a directory')
        require(archive!=campaign and campaign not in archive.parents, 'archive must be outside campaign')
        require(Path(config['cache_root'])!=campaign and Path(config['image_root']) not in campaign.parents,
                'distinct campaign/cache and input image roots required')
        code=config['code_sha256s']
        require(type(code) is dict and set(code)==set(CODE_FILES), 'complete pinned producer closure required')
        for name,digest in code.items():
            require(sha(digest) and file_sha256(Path(__file__).parent/name)==digest, 'producer code changed')
        inventory=json.loads(content['incumbent_inventory'])
        names={'inputs/source.json'}|{f'results/cross_source/fold-{f}/{n}' for f in range(3)
                                     for n in ('receipt.json','held_predictions.jsonl')}
        require(type(inventory) is dict and set(inventory)==names, 'exact prepared incumbent inventory required')
        members={name:read_file(Path(config['incumbent_root'])/name) for name in names}
        require(members['inputs/source.json']==content['source_manifest'], 'prepared source bytes differ')
        prepared=prepare_incumbent(members,expected_member_hashes=inventory)
        bundle=admit_campaign(paths['source_manifest'],paths['heldout_manifest'],synthetic=prepared['authority']['synthetic'])
        require(bundle['source_manifest_sha256']==prepared['authority']['source_manifest_sha256'], 'source authority differs')
        admission=json.loads(content['admission'])
        encoder={k:admission[k] for k in ('schema_version','architecture','source_revision','source_files',
                                        'weights_sha256','weights_bytes','license')}
        require(encoder['schema_version']==1 and encoder['architecture']=='dinov2_vits14'
                and encoder['source_revision']==SOURCE_REVISION and encoder['weights_sha256']==ENCODER_SHA256
                and encoder['weights_bytes']==ENCODER_BYTES and encoder['license']=='Apache-2.0', 'pinned encoder metadata required')
        encoder['implementation']='author_vit_small_cpu_sdpa_v1'
        labels=prepared['authority']['labels']
        expected={arm:dict(schema_version=1,model_identity=dict(schema_version=1,method='leaf_spatial_moments_v1',
            encoder=encoder,head=dict(arm=arm,initialization_seed=20260926,status='untrained'),labels=labels,
            preprocess_sha256=identity_digest(PREPROCESS_IDENTITY)),preprocess_identity=PREPROCESS_IDENTITY,
            labels=labels,engineering_only=True,device='cpu',dtype='float32') for arm in ('P','A','M')}
        cpu=json.loads(content['cpu_receipt']);validate_cpu(cpu,expected,prepared['authority'])
        original=json.loads(content['budget']);budget=effective_budget(original,now=time.time())
        bounds=budget['job_seconds']
        worst=config['cache_max_seconds']+9*bounds['source_fit']+bounds['decision']+6*(bounds['final_fit']+bounds['target_predict'])
        # Existing jobs are authenticated under the campaign lock, which then
        # reserves only unfinished reachable work. Do not reserve all22 again.
        _budget(budget,time.time(),job_seconds=worst if not campaign.exists() else 0)
        require(file_sha256(config_path)==config_sha256, 'config changed during validation')
        return dict(config=config,paths=paths,budget=budget,original_budget=original,prepared=prepared,bundle=bundle,
            encoder_identity=encoder,feature_identity=dict(schema_version=1,encoder_identity=encoder,preprocess_identity=PREPROCESS_IDENTITY),
            cpu_receipt=cpu,expected_cpu_identities=expected,campaign_identity=dict(schema_version=1,
                synthetic=prepared['authority']['synthetic'],protocol_sha256=config_sha256,
                source_sha256=prepared['authority']['source_manifest_sha256'],encoder_sha256=encoder['weights_sha256'],
                code_sha256=identity_digest(code),config_sha256=config_sha256))
    except (KeyError,TypeError,json.JSONDecodeError) as exc:
        raise ValueError('malformed prepared run configuration') from exc


def worker(config_path, config_sha256):
    """Execute concrete composition; parent owns its absolute watchdog."""
    from . import assets, cache, runtime, campaign, export
    checked=check(config_path,config_sha256);config=checked['config']
    feature_cache=cache.FeatureCache(Path(config['cache_root']),checked['feature_identity'])
    root=Path(config['campaign_root'])
    if not (root/'complete.json').exists():
        encoder,identity=assets.load_encoder(checked['paths']['admission'])
        if identity!=checked['encoder_identity']:raise ValueError('loaded encoder differs from admitted identity')
        predictor=runtime.engineering_predictor(encoder,identity,arm='P')
        cache.populate_cache(checked['prepared']['authority']['records'],predictor,feature_cache,
            image_root=Path(config['image_root']),max_seconds=config['cache_max_seconds'])
        del predictor,encoder
        gc.collect()  # Source extraction model is released before target construction.
    target=campaign.make_target_executor(checked['bundle'],checked['paths']['admission'],Path(config['image_root']),
                                        expected_encoder_identity=checked['encoder_identity'])
    executor=campaign.make_training_executor(checked['prepared']['authority'],feature_cache,
        checked['prepared']['incumbent'],checked['cpu_receipt'],expected_cpu_identities=checked['expected_cpu_identities'],
        target_predict=target,device=config['device'])
    identity=dict(checked['campaign_identity'],executor_sha256=executor.input_sha256)
    result=campaign.execute_campaign(root,identity,checked['budget'],executor)
    if result.get('complete') is not True:raise ValueError('cannot export incomplete campaign')
    receipt=export.export_campaign(root,Path(config['archive_path']))
    return dict(outcome=result['outcome'],archive=receipt)


def supervise(command, *, stop_at):
    """Cross-platform owned-child watchdog; never signal a PID supplied by a user."""
    if not isinstance(stop_at,(int,float)) or not time.time()<stop_at<float('inf'):
        raise ValueError('future finite original stop time required')
    child=subprocess.Popen(command)
    try:
        while True:
            remaining=stop_at-time.time()
            if remaining<=0:raise TimeoutError('original campaign deadline reached; incomplete outputs preserved')
            try:
                code=child.wait(timeout=min(.2,remaining))
            except subprocess.TimeoutExpired:
                continue
            if code!=0:raise ValueError(f'owned worker failed with exit {code}; outputs preserved')
            return code
    finally:
        if child.poll() is None:
            child.terminate()
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill();child.wait()


def run(config_path, config_sha256):
    checked=check(config_path,config_sha256)
    budget=checked['budget'];root=Path(checked['config']['campaign_root'])
    # O_EXCL covers cache/setup as well as the campaign's separate phase lock.
    # Failed/uncertain work retains this intent; stale locks are never auto-deleted.
    from .campaign import _directory
    _directory(root.parent)
    if not root.parent.is_dir():raise ValueError('existing output parent required')
    lock=root.parent/(root.name+'.runner.lock')
    try:fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError as exc:raise ValueError('runner already owned or uncertain; preserve lock') from exc
    marker=json.dumps(dict(pid=os.getpid(),config_sha256=config_sha256)).encode()
    with os.fdopen(fd,'wb') as handle:
        handle.write(marker);handle.flush();os.fsync(handle.fileno())
    stop=min(budget['deadline'],budget['started_at']+budget['max_compute_seconds'])-budget['preservation_seconds']
    command=[sys.executable,'-B','-m','experiments.leaf_refinement.runner','_worker',
             '--config',str(config_path),'--config-sha256',config_sha256]
    supervise(command,stop_at=stop)
    if lock.is_symlink() or lock.read_bytes()!=marker:raise ValueError('runner lock changed; not removed')
    lock.unlink()  # Only this invocation's exact successful marker; never run files.


def main(argv=None):
    parser=argparse.ArgumentParser(description='Explicit finite run; check reads metadata only. No provider actions.')
    parser.add_argument('command',choices=('check','run','_worker'))
    parser.add_argument('--config',required=True)
    parser.add_argument('--config-sha256',required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='check':
            checked=check(args.config,args.config_sha256)
            print(json.dumps(dict(status='metadata_valid',synthetic=checked['prepared']['authority']['synthetic'],
                                  scientific_execution=False,config_sha256=args.config_sha256)))
        elif args.command=='run':run(args.config,args.config_sha256)
        else:worker(args.config,args.config_sha256)
    except (ValueError,TimeoutError,OSError) as exc:
        print(f'refinement refused: {exc}',file=sys.stderr);return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
