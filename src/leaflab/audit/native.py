"""Offline audit adapters around retained runtimes; never download or train.

Import is model-free. Only ``run`` starts an explicitly requested, bounded Linux
worker. A runtime config is an integrity record, not provider/spending authority.
"""
import copy
import gc
import hashlib
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

from leaflab.storage.files import read_bytes,safe_path,regular
from . import protocol as p
from .workflow import collect,load_bundle,load_records,write

MODELS={'qwen':'Qwen/Qwen3-VL-4B-Instruct','gemma':'google/gemma-3-4b-it'}
IDS={'qwen_pretrained':'qwen','qwen_lora':'qwen','gemma4b':'gemma'}


def retained_inventory(snapshot,revision):
    """Use retained download receipts, not a new acquisition or model load.

    Large LFS hashes here are EXPECTED provenance pins. The remote worker reads
    every actual byte before native use; this function does not claim that check.
    """
    root=safe_path(Path(snapshot).absolute());files={}
    for path in sorted(root.iterdir()):
        if path.is_dir():continue
        stat=regular(path);name=path.name
        receipt=f'.cache/huggingface/download/{name}.metadata'
        raw=read_bytes(root/receipt,4096);lines=raw.decode().splitlines()
        p.require(len(lines)==3 and lines[0]==revision and math.isfinite(float(lines[2])),
                  'Retained receipt revision differs')
        etag=lines[1]
        if len(etag)==64:expected=p.sha(etag)
        else:
            content=read_bytes(path,64*2**20)
            blob=hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
            p.require(etag==blob,'Small asset differs from retained receipt')
            expected=hashlib.sha256(content).hexdigest()
        files[name]=dict(bytes=stat.st_size,sha256=expected)
        files[receipt]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    return files


def runtime_config(qwen,gemma,adapter):
    from experiments.leaf_reference.qwen_runtime import MODEL_REVISION
    from experiments.leaf_reference.matched_vlms import GEMMA_REVISION
    from leaflab.inspector.contracts import ADAPTER_SHA
    p.require(Path(qwen).name==MODEL_REVISION and Path(gemma).name==GEMMA_REVISION,'Retained snapshot directories required')
    read_bytes(safe_path(Path(adapter).absolute()),512*2**20,ADAPTER_SHA)
    entries=[]
    for family,snapshot,revision in [('qwen',qwen,MODEL_REVISION),('gemma',gemma,GEMMA_REVISION)]:
        files=retained_inventory(snapshot,revision)
        entry=dict(id='qwen_pretrained' if family=='qwen' else 'gemma4b',family=family,model_id=MODELS[family],
            snapshot=str(Path(snapshot).absolute()),files=files,assets_sha256=p.digest(files),adapter=None)
        entries.append(entry)
        if family=='qwen':entries.append(dict(copy.deepcopy(entry),id='qwen_lora',
            adapter=dict(path=str(Path(adapter).absolute()),sha256=ADAPTER_SHA)))
    return entries


def recipe(family):
    p.require(family in MODELS,'Unsupported retained model')
    return dict(connector='leaf_audit_native_v1',family=family,precision='bfloat16',
        device='cuda:0',attention='sdpa',max_new_tokens=32,do_sample=False,
        num_beams=1,use_cache=True,parser='audit_exact_v1',
        messages='first prompt line system; remaining prompt user with one image',
        preprocessing='RGB384-black-bicubic-letterbox-144tokens' if family=='qwen' else 'native-processor-no-pan-and-scan',
        context_limit=2048 if family=='qwen' else 4096)


def condition(entry):
    family=IDS.get(entry['id'])
    p.require(family==entry['family'] and family in MODELS,'Condition/family mismatch')
    p.require(entry['model_id']==MODELS[family],'Retained model identity differs')
    p.sha(entry['assets_sha256'])
    adapter=entry.get('adapter')
    p.require((adapter is not None)==(entry['id']=='qwen_lora'),'Adapter/condition mismatch')
    if adapter:
        from leaflab.inspector.contracts import ADAPTER_SHA
        p.require(adapter['sha256']==ADAPTER_SHA,'Use the retained selected Qwen4B adapter')
    return dict(id=entry['id'],title=entry['id'],model_id=MODELS[family],
        checkpoint_sha256=adapter['sha256'] if adapter else entry['assets_sha256'],
        recipe_sha256=p.digest(recipe(family)))


def validate_config(entries,conditions):
    p.require(type(entries) is list and 1<=len(entries)<=3,'Need retained runtime entries')
    p.require(len({e['id'] for e in entries})==len(entries),'Duplicate runtime')
    expected=[condition(e) for e in entries]
    p.require(len(expected)==len(conditions),'Runtime population differs')
    for actual,want in zip(conditions,expected):
        p.require(all(actual[k]==v for k,v in want.items() if k!='title'),'Runtime condition binding differs')
    return entries


def verify_assets(entry):
    """Authenticate actual bytes of every shard, tokenizer and processor file."""
    from leaflab.leaf_guidance.native_teachers import check_file
    root=safe_path(Path(entry['snapshot']));p.require(root.is_dir(),'Missing retained snapshot')
    files=entry['files'];p.require(type(files) is dict and p.digest(files)==entry['assets_sha256'],'Asset inventory differs')
    required={'config.json','tokenizer.json','tokenizer_config.json','preprocessor_config.json'}
    p.require(required<=set(files),'Incomplete tokenizer/processor inventory')
    weights={name for name in files if name.endswith('.safetensors')}
    p.require(weights,'Missing pinned weights')
    for name,pin in files.items():
        p.relative(name);p.sha(pin['sha256'])
        p.require(type(pin['bytes']) is int and pin['bytes']>0,'Invalid asset size')
        check_file(root/name,pin['bytes'],pin['sha256'])
    payload={x.name for x in root.iterdir() if x.is_file() or x.is_symlink()}
    p.require(payload<=set(files),'Unpinned snapshot payload')
    if 'model.safetensors.index.json' in files:
        index=p.decode(read_bytes(root/'model.safetensors.index.json',4*2**20))
        p.require(set(index['weight_map'].values())==weights,'Shard index/weights differ')
    else:p.require(weights=={'model.safetensors'},'Sharded weights need their index')
    return root


def messages(prompt):
    p.require(type(prompt) is str and 0<len(prompt)<=8192 and '\n' in prompt,'Exact audit prompt required')
    system,user=prompt.split('\n',1)
    return [dict(role='system',content=system),dict(role='user',content=[
        dict(type='image'),dict(type='text',text=user)])]


def generate(runtime,image,prompt,family):
    """Actual supplied prompt, unchanged model-specific image/decoding boundary."""
    import torch
    from PIL import Image,ImageOps
    policy=recipe(family);image=ImageOps.exif_transpose(image).convert('RGB')
    kwargs=dict(return_tensors='pt',padding=False,truncation=False)
    if family=='qwen':
        image=ImageOps.pad(image,(384,384),method=Image.Resampling.BICUBIC,color=(0,0,0))
        kwargs['do_resize']=False
    else:kwargs['do_pan_and_scan']=False
    rendered=runtime.processor.apply_chat_template(messages(prompt),tokenize=False,add_generation_prompt=True)
    inputs=dict(runtime.processor(text=[rendered],images=[image],**kwargs))
    ids=inputs['input_ids'];count=ids.shape[1]
    p.require(ids.shape[0]==1 and count+32<=policy['context_limit'],'Context limit; no truncation')
    if family=='qwen':
        grid=inputs['image_grid_thw']
        p.require(grid.shape==(1,3) and grid[0].tolist()==[1,24,24],'Qwen image grid differs')
        p.require((ids==runtime.processor.image_token_id).sum().item()==144,'Qwen image tokens differ')
    inputs={k:v.to(device=runtime.device,dtype=torch.bfloat16 if family=='gemma' and v.is_floating_point() else v.dtype)
            for k,v in inputs.items()}
    runtime.model.eval()
    with torch.inference_mode():
        output=runtime.model.generate(**inputs,max_new_tokens=32,do_sample=False,num_beams=1,use_cache=True)
    raw=runtime.processor.batch_decode(output[:,count:],skip_special_tokens=True,clean_up_tokenization_spaces=False)[0]
    p.require(type(raw) is str and len(raw.encode())<=32768,'Invalid native answer')
    return raw


def load_runtime(entry):
    """Retained native loaders; full assets checked before this function is called."""
    p.require(sys.platform=='linux','Native model loading is remote Linux only')
    snapshot=Path(entry['snapshot'])
    if entry['family']=='gemma':
        from experiments.leaf_reference.matched_vlms import Gemma,GEMMA_REVISION
        p.require(snapshot.name==GEMMA_REVISION,'Retained Gemma revision required')
        return Gemma(snapshot,'cuda:0')
    from experiments.leaf_reference.qwen_runtime import QwenRuntime
    selected=None
    if entry.get('adapter'):
        import io
        import torch
        from experiments.leaf_reference.qwen_train import recipe as training_recipe
        raw=read_bytes(safe_path(Path(entry['adapter']['path'])),512*2**20,entry['adapter']['sha256'])
        selected=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=True)
        binding=selected['binding'];r=binding['recipe']
        p.require(binding['model_id']==MODELS['qwen'] and binding['condition']=='qwen_lora'
                  and binding['synthetic'] is False and r==training_recipe(r['epochs'],r['seed']),
                  'Selected adapter provenance differs')
    runtime=QwenRuntime.from_local(snapshot,trainable=selected is not None,
        seed=selected['binding']['recipe']['seed'] if selected else 20260921)
    if selected:
        runtime.load_adapter_state(selected['weights'])
        runtime.model.requires_grad_(False)
        runtime.model.gradient_checkpointing_disable()
    return runtime


class Predictor:
    def __init__(self,entries,deadline_epoch,out):
        self.entries={e['id']:copy.deepcopy(e) for e in entries}
        self.deadline_epoch=deadline_epoch;self.out=out;self.runtime=None;self.current=None;self.finished=set()
        self.verified_assets=set()
        self.monotonic_end=time.monotonic()+max(0,deadline_epoch-time.time())

    def close(self):
        self.runtime=None;gc.collect()
        if 'torch' in sys.modules:sys.modules['torch'].cuda.empty_cache()

    def __call__(self,path,prompt,actual):
        try:
            p.require(time.time()<self.deadline_epoch and time.monotonic()<self.monotonic_end,'Audit deadline reached')
            entry=self.entries[actual['id']]
            validate_config([entry],[actual])
            if self.current!=entry['id']:
                p.require(entry['id'] not in self.finished,'No model reload or automatic retry')
                self.close();self.finished.add(entry['id']);self.current=entry['id']
                asset_key=(entry['snapshot'],entry['assets_sha256'])
                if asset_key not in self.verified_assets:
                    verify_assets(entry);self.verified_assets.add(asset_key)
                self.runtime=load_runtime(entry)
            from PIL import Image
            with Image.open(path) as image:return generate(self.runtime,image,prompt,entry['family'])
        except Exception as exc:
            # The collector also keeps its entered marker and failed row. Do not
            # discard the diagnostic as the historical preparation launcher did.
            write(self.out/'native-failure.json',dict(condition=actual['id'],
                error_type=type(exc).__name__,message=str(exc)[:4096],
                traceback=traceback.format_exc()[-16384:]))
            raise


def worker(root,out,entries,deadline_epoch):
    p.require(sys.platform=='linux','Real inference is remote-only')
    b=load_bundle(root);p.require(b['kind']=='development','Native worker requires real development inputs')
    validate_config(entries,b['conditions'])
    out=Path(out);predictor=Predictor(entries,deadline_epoch,out)
    try:
        result=collect(root,out,predictor)
        from .report import build_report
        write(out/'report.json',build_report(load_bundle(root),load_records(out/'records.jsonl')))
        return result
    finally:predictor.close()


def run(root,out,entries,*,deadline_epoch):
    """Supervise one finite child session, TERM/KILL and reap on the deadline.

    This does not Start/Stop a provider or authorize cost. The operator must have
    fresh resource authority and reserve separate time for verified preservation.
    """
    p.require(sys.platform=='linux','Real inference is remote-only')
    remaining=deadline_epoch-time.time()
    p.require(math.isfinite(remaining) and 0<remaining<=8*3600,'Invalid/expired audit deadline')
    root=safe_path(Path(root).absolute());out=safe_path(Path(out).absolute())
    bundle=load_bundle(root);p.require(bundle['kind']=='development','Native run requires real development inputs')
    validate_config(entries,bundle['conditions'])
    p.require(not out.exists(),'Never overwrite or resume an audit attempt')
    # Bulk file hashing stays inside the bounded child. Each condition's full
    # assets and each supplied image are authenticated before their native use.
    p.require(time.time()<deadline_epoch,'Audit deadline reached during preflight')
    out.mkdir(parents=True,exist_ok=False);write(out/'runtime.json',entries)
    write(out/'launch.json',dict(deadline_epoch=deadline_epoch,bundle_sha256=p.digest(bundle),
        recipes={e['id']:recipe(e['family']) for e in entries},runtime_sha256=p.digest(entries)))
    argv=[sys.executable,'-B','-m','experiments.leaf_evidence_audit','_native-worker',
          '--bundle',str(root),'--out',str(out/'attempt'),'--runtime',str(out/'runtime.json'),
          '--deadline-epoch',str(deadline_epoch)]
    return _supervise(argv,out,deadline_epoch)


def automatic_worker(queue,base,out,entries,deadline_epoch):
    """Preparation and all native work share the parent's original deadline."""
    p.require(sys.platform=='linux','Real inference is remote-only')
    p.require(time.time()<deadline_epoch,'Audit deadline reached before preparation')
    from .annotations import automatic_manifest
    from .workflow import prepare
    out=Path(out)
    manifest=automatic_manifest(queue,[condition(e) for e in entries])
    validate_config(entries,manifest['conditions'])
    p.require(manifest['kind']=='development','Native worker requires real development inputs')
    try:
        prepare(manifest,base,out/'bundle')
        p.require(time.time()<deadline_epoch,'Audit deadline reached during preparation')
        return worker(out/'bundle',out/'attempt',entries,deadline_epoch)
    except Exception as exc:
        # Never remove partially prepared files or native-entry evidence.
        if not (out/'pipeline-failure.json').exists():
            write(out/'pipeline-failure.json',dict(error_type=type(exc).__name__,message=str(exc)[:4096],
                traceback=traceback.format_exc()[-16384:]))
        raise


def run_automatic(queue,base,out,entries,*,deadline_epoch):
    p.require(sys.platform=='linux','Real inference is remote-only')
    remaining=deadline_epoch-time.time()
    p.require(math.isfinite(remaining) and 0<remaining<=8*3600,'Invalid/expired audit deadline')
    from .annotations import automatic_manifest
    manifest=automatic_manifest(queue,[condition(e) for e in entries])
    validate_config(entries,manifest['conditions'])
    p.require(manifest['kind']=='development','Native run requires real development inputs')
    base=safe_path(Path(base).absolute());out=safe_path(Path(out).absolute())
    p.require(not out.exists(),'Never overwrite or resume an audit attempt')
    out.mkdir(parents=True,exist_ok=False)
    write(out/'queue.json',queue);write(out/'runtime.json',entries)
    write(out/'launch.json',dict(deadline_epoch=deadline_epoch,protocol=p.AUTO_PROTOCOL,
        manifest_sha256=p.digest(manifest),runtime_sha256=p.digest(entries),
        expected=len(manifest['items'])*len(entries)*12))
    argv=[sys.executable,'-B','-m','experiments.leaf_evidence_audit','_automatic-worker',
        '--queue',str(out/'queue.json'),'--base',str(base),'--out',str(out),
        '--runtime',str(out/'runtime.json'),'--deadline-epoch',str(deadline_epoch)]
    return _supervise(argv,out,deadline_epoch)


def _supervise(argv,out,deadline_epoch):
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    with (out/'worker.log').open('xb') as log:
        process=subprocess.Popen(argv,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,env=env)
        write(out/'process.json',dict(pid=process.pid,pgid=process.pid,started_epoch=time.time(),argv=argv))
        timed_out=False
        try:
            process.wait(timeout=max(0,deadline_epoch-time.time()))
        except subprocess.TimeoutExpired:
            timed_out=True
        finally:
            # Reap this owned session on failure/timeout/interruption; never an
            # unrelated process. The PID remains reserved until wait() completes.
            if process.poll() is None:
                try:os.killpg(process.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    process.wait()
    result=dict(status='deadline' if timed_out else 'complete' if process.returncode==0 else 'failed',
                exit_code=process.returncode,reaped=True)
    write(out/'supervisor.json',result);return result
