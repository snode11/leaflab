"""One command: finite preparation, sequential teachers, training and result export.

No provider controls, implicit installation/download, retries or deployment.
Use only after the actual resource and complete local input set are authorized.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from .contracts import canonical,require,TEACHERS,validate_pack
from .inventory import unique,pinned
from .teacher_work import join
from leaflab.storage.files import read_bytes,safe_path


def run_process(command,log,seconds):
    require(seconds>0,'no stage budget remains')
    with log.open('xb') as stream:
        process=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            code=process.wait(timeout=seconds)
        except BaseException as exc:
            try:os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait()
            if isinstance(exc,subprocess.TimeoutExpired):raise TimeoutError('owned stage timed out and was reaped') from exc
            raise
    if code!=0:raise RuntimeError(f'stage exit {code}; actual details retained in {log.name}')


def check_teacher_completion(value,family,features_sha256,count):
    require(value['status']=='complete' and value['family']==family and value['features_sha256']==features_sha256
            and value['count']==count,'teacher completion binding differs')


def preflight(root,config,manifest_sha256):
    """Input readback and capacity first, no model load or acquisition."""
    import shutil
    import platform
    from .package import verify_directory
    from .native_teachers import check_preprocessing_dependencies
    require(platform.system()=='Linux','real workflow requires approved remote Linux host')
    preprocessing=check_preprocessing_dependencies(config['teachers'])
    checked=verify_directory(root,manifest_sha256)
    require(shutil.disk_usage(root).free>=10*2**30,'10 GiB free headroom required; never delete old work automatically')
    for field in ('image_root','reference_cache','encoder_admission'):
        path=safe_path(Path(config[field]));require(path.is_relative_to(root),'leaf input must be isolated under staged root')
    roles=pinned(config['roles'],root);require(roles['kind']=='development' and roles['test_status']=='not_admitted','development roles required')
    require(all(r['role'] in ('fit','tune','calibration') for r in roles['queries']),'no held tests in preparation')
    for teacher in config['teachers'].values():
        assets=pinned(teacher['assets'],root)
        for relative,pin in assets['files'].items():
            path=Path(relative);require(not path.is_absolute() and '..' not in path.parts,'unsafe teacher asset')
            from leaflab.storage.files import regular
            require(regular(safe_path(Path(assets['snapshot'])/path)).st_size==pin['size_bytes'],'existing teacher asset missing or wrong size')
    import torch
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(),'CUDA BF16 host required')
    require(torch.cuda.get_device_properties(0).total_memory>=70*2**30,'approved 80 GB class device required')
    from transformers import Qwen3VLForConditionalGeneration,Gemma4UnifiedForConditionalGeneration,AutoProcessor
    from mistral_inference.transformer import Transformer
    from mistral_common.tokens.tokenizers.mistral import MistralTokenizer
    return dict(inputs=checked,free_bytes=shutil.disk_usage(root).free,
        gpu=torch.cuda.get_device_name(0),torch=str(torch.__version__),preprocessing=preprocessing,
        teacher_assets='present; full hashes verified once on each model load')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('config','root','output'):parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--sha256',required=True);parser.add_argument('--max-seconds',type=int,required=True)
    parser.add_argument('--inventory-sha256',required=True)
    parser.add_argument('--target-format',choices=('strict-v1','bound-envelope-v2'),default='strict-v1',
        help='Explicit predeclared response-envelope policy; raw teacher streams always retain strict v1 verdicts.')
    args=parser.parse_args();require(1<=args.max_seconds<=43200,'finite run budget 1..43200 seconds required')
    root=safe_path(args.root.absolute());out=safe_path(args.output.absolute());config_path=safe_path(args.config.absolute())
    config=json.loads(read_bytes(config_path,2**20,args.sha256),object_pairs_hook=unique)
    require(set(config['teachers'])==set(TEACHERS),'three explicit teacher specifications required')
    # Launch this command from the intended code root. No shell expansion/plugins.
    require(Path.cwd().resolve()==root,'run from the staged project root')
    checked=preflight(root,config,args.inventory_sha256)
    out.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    def write(name,value):
        raw=(canonical(value)+'\n').encode()
        with (out/name).open('xb') as f:f.write(raw)
        return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    def remaining():return args.max_seconds-(time.monotonic()-start)
    def stage(name,command,maximum):
        seconds=min(maximum,int(remaining())-5);require(seconds>0,'no owned time remains')
        write(name+'-entered.json',dict(stage=name,elapsed_seconds=time.monotonic()-start,command=command))
        run_process([sys.executable,'-B','-m',*command],out/(name+'.log'),seconds)
    write('run.json',dict(status='started',config_sha256=args.sha256,max_seconds=args.max_seconds,
        target_format=args.target_format,
        stages=['features',*TEACHERS,'train','export'],preflight=checked,no_provider_stop=True,no_automatic_retry=True))
    try:
        stage('features',['leaflab.leaf_guidance.native_preparation','--config',str(config_path),'--sha256',args.sha256,
            '--root',str(root),'--output',str(out/'features'),'--max-seconds',str(min(3600,max(1,int(remaining())-10)))],3605)
        feature_completion=json.loads(read_bytes(out/'features/completion.json',2**20),object_pairs_hook=unique)
        info=feature_completion['features'];features=out/'features/features.json'
        pack=validate_pack(json.loads(read_bytes(features,256*2**20,info['sha256']),object_pairs_hook=unique))
        require(pack['kind']=='development' and all(r['role']!='test' for r in pack['rows']),
                'this workflow does not admit or open held tests')
        records={};fit_count=sum(r['role']=='fit' for r in pack['rows'])
        for family in TEACHERS:
            stage(family,['leaflab.leaf_guidance.teacher_cli','--config',str(config_path),'--config-sha256',args.sha256,
                '--features',str(features),'--features-sha256',info['sha256'],'--root',str(root),'--output',str(out/family),
                '--teacher',family,'--max-seconds',str(min(14400,max(1,int(remaining())-10)))],14405)
            completion=json.loads(read_bytes(out/family/'completion.json',2**20),object_pairs_hook=unique)
            check_teacher_completion(completion,family,info['sha256'],fit_count)
            raw=read_bytes(out/family/'targets.jsonl',64*2**20,completion['targets']['sha256'])
            records[family]=[json.loads(line,object_pairs_hook=unique) for line in raw.splitlines()]
        if args.target_format=='bound-envelope-v2':
            from .target_formats import reparse
            joined,audit=reparse(pack,records)
            write('target-format-audit.json',audit)
        else:joined=join(pack,records)
        joined_info=write('training-pack.json',joined)
        stage('train',['leaflab.leaf_guidance','train','--pack',str(out/'training-pack.json'),
            '--sha256',joined_info['sha256'],'--output',str(out/'training'),'--teacher','all',
            '--dimensions',str(config.get('dimensions',32)),'--epochs',str(config.get('epochs',60)),
            '--seed',str(config.get('seed',17))],1800)
        training=json.loads(read_bytes(out/'training/completion.json',2**20),object_pairs_hook=unique)
        require(training['status']=='complete' and training['kind']=='development','training completion differs')
        for name,pin in training['files'].items():
            require(Path(name).name==name,'invalid training artifact path')
            data=read_bytes(out/'training'/name,32*2**20,pin['sha256'])
            require(len(data)==pin['bytes'],'training artifact size differs')
        write('completion.json',dict(status='complete',kind='development',config_sha256=args.sha256,
            target_format=args.target_format,
            training_pack=joined_info,elapsed_seconds=time.monotonic()-start,
            report='training/report.html',demo='training/demo.json',test_evaluation='not_run',app_promotion=False,
            next_step='Verify/preserve outputs off-instance; explicitly admit development demo results; then authorized exact compute Stop.'))
        from .package import archive,file_pin
        import shutil
        require(remaining()>30,'insufficient time for result archive; preserve existing output directory')
        entries={}
        for path in sorted(out.rglob('*')):
            if path.is_file():entries[str(path.relative_to(out))]=dict(source=str(path),sha256=file_pin(path)['sha256'])
        require(shutil.disk_usage(out).free>2*1024**3,'result archive needs 2 GiB free space')
        custody=archive(entries,out.with_name(out.name+'-results.tar'),max_bytes=1024**3)
        custody['scope']='same-host archive only; off-instance destination readback still required'
        with out.with_name(out.name+'-results-readback.json').open('x') as f:f.write(canonical(custody)+'\n')
        print(json.dumps(dict(status='complete',scope='development',output=str(out))),flush=True)
    except BaseException as exc:
        write('failure.json',dict(status='failed',error_type=type(exc).__name__,message=str(exc)[:2000],
            elapsed_seconds=time.monotonic()-start,automatic_retry=False))
        raise


if __name__=='__main__':main()
