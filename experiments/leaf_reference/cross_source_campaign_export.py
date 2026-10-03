"""Selected-only campaign backup with checksum and required-member verification."""
import argparse
import json
from pathlib import Path
import shutil

from .cross_source_campaign_package import _read,_digest,_safe,publish_archive,verify_archive,source_closure

METHOD_ID='leaf_cross_source_campaign_v1'
ARMS=('frozen','finetune','supcon','cross_source')
SEEDS=(20260926,20260927,20260928)
HEADROOM=15*1024**3
MAX_RESULTS_BYTES=500*1024**2


def fit_layout():
    rows=[(arm,SEEDS[0],fold,f'{arm}/'+('final' if fold is None else f'fold-{fold}'))
          for arm in ARMS for fold in (0,1,2,None)]
    rows += [(arm,seed,None,f'repeats/seed-{seed}/{arm}/final') for seed in SEEDS[1:] for arm in ARMS]
    return rows


def required_prediction_files():
    return [f'predictions/{arm}.seed-{seed}.jsonl'+suffix
            for seed in SEEDS for arm in ARMS for suffix in ('','.receipt.json')]


def required_result_files():
    names={directory+'/'+name for _,_,_,directory in fit_layout()
           for name in ('selected.pt','receipt.json','history.json','held_predictions.jsonl')}
    names.update(required_prediction_files())
    names.update(('profile.json','queue.json','queue-state.json','cpu-benchmarks.json','evaluation/report.json'))
    return names


def _allowed(name):
    _safe(name)
    return (name in required_result_files() or
            (name.startswith('evaluation/') and name.endswith(('.json','.jsonl','.md'))) or
            (name.startswith('references/') and name.endswith(('.json','.jsonl','.md'))))


def export_campaign(campaign_dir,source_manifest,heldout_manifest,output_archive,*,code_root=None):
    root=Path(campaign_dir).absolute()
    if root.resolve()!=root or not root.is_dir(): raise ValueError('nonsymlink campaign directory required')
    source_raw=_read(source_manifest); target_raw=_read(heldout_manifest)
    ready_raw=_read(root/'ready-for-export.json'); ready=json.loads(ready_raw)
    if (ready.get('schema_version')!=1 or ready.get('method_id')!=METHOD_ID or ready.get('complete') is not True
            or type(ready.get('synthetic')) is not bool or ready.get('completed_fits')!=24
            or ready.get('prediction_streams')!=12 or ready.get('source_manifest_sha256')!=_digest(source_raw)
            or ready.get('heldout_manifest_sha256')!=_digest(target_raw)):
        raise ValueError('exact completed campaign and source/target authority required')
    outputs=ready.get('outputs')
    if type(outputs) is not dict or not required_result_files()<=set(outputs):
        raise ValueError('complete selected results required')
    files={}
    for name,digest in outputs.items():
        if not _allowed(name): raise ValueError('unexpected campaign export file')
        raw=_read(root/name)
        if _digest(raw)!=digest: raise ValueError('completed output checksum changed')
        files['results/'+name]=raw
    for arm,seed,fold,directory in fit_layout():
        receipt=json.loads(files['results/'+directory+'/receipt.json'])
        expected={name:_digest(files['results/'+directory+'/'+name])
                  for name in ('selected.pt','history.json','held_predictions.jsonl')}
        if (receipt.get('complete') is not True or receipt.get('method_id')!='leaf_cross_source_fit_v1'
                or receipt.get('synthetic') is not ready['synthetic'] or receipt.get('arm')!=arm
                or receipt.get('fold')!=fold or receipt.get('config',{}).get('seed')!=seed
                or receipt.get('source_manifest_sha256')!=_digest(source_raw) or receipt.get('outputs')!=expected
                or receipt.get('selected_checkpoint_sha256')!=expected['selected.pt']):
            raise ValueError('fit receipt/seed/checkpoint/source binding mismatch')
    code_root=Path(code_root) if code_root else Path(__file__).resolve().parents[2]
    codes=source_closure(code_root)
    if ready.get('code_sha256s')!={name:_digest(raw) for name,raw in codes.items()}:
        raise ValueError('producer code binding changed')
    files.update({'code/'+name:raw for name,raw in codes.items()})
    files.update({'inputs/source.json':source_raw,'inputs/heldout.json':target_raw,
                  'results/ready-for-export.json':ready_raw})
    if _read(root/'ready-for-export.json')!=ready_raw: raise ValueError('campaign publication changed')
    return publish_archive(output_archive,files,kind='cross-source-campaign-results',max_bytes=MAX_RESULTS_BYTES,
        details=dict(synthetic=ready['synthetic'],selected_checkpoints=24,prediction_streams=12,
                     source_manifest_sha256=_digest(source_raw),heldout_manifest_sha256=_digest(target_raw),
                     base_weights_included=False,images_included=False))


def verify_campaign_archive(archive,receipt=None):
    result=verify_archive(archive,kind='cross-source-campaign-results',max_bytes=MAX_RESULTS_BYTES,receipt=receipt)
    required={'results/'+name for name in required_result_files()}
    required.update(('inputs/source.json','inputs/heldout.json','results/ready-for-export.json',
                     'code/experiments/leaf_reference/cross_source_train.py',
                     'code/experiments/leaf_reference/cross_source_runtime.py'))
    if not required<=set(result['files']): raise ValueError('required deployment/metric/provenance files missing')
    if result['details'].get('selected_checkpoints')!=24 or result['details'].get('prediction_streams')!=12:
        raise ValueError('exact campaign artifact counts required')
    result.update(selected_checkpoints=24,prediction_streams=12)
    return result


def check_backup_space(destination,incoming_bytes):
    if type(incoming_bytes) is not int or incoming_bytes<0 or incoming_bytes>MAX_RESULTS_BYTES:
        raise ValueError('bounded incoming archive size required')
    path=Path(destination).absolute()
    if path.resolve()!=path: raise ValueError('nonsymlink destination required')
    while not path.exists(): path=path.parent
    free=shutil.disk_usage(path).free
    if free-incoming_bytes<HEADROOM:
        raise ValueError(f'insufficient space: need {incoming_bytes+HEADROOM} bytes with headroom, available {free}')
    return dict(incoming_bytes=incoming_bytes,free_bytes=free,required_headroom_bytes=HEADROOM)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('verify','space'))
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--destination',type=Path)
    parser.add_argument('--incoming-bytes',type=int)
    args=parser.parse_args(argv)
    if args.command=='verify':
        if not args.archive: parser.error('--archive required')
        result=verify_campaign_archive(args.archive)
    else:
        if args.destination is None or args.incoming_bytes is None: parser.error('--destination and --incoming-bytes required')
        result=check_backup_space(args.destination,args.incoming_bytes)
    print(json.dumps({k:v for k,v in result.items() if k!='files'},indent=2,sort_keys=True))


if __name__=='__main__': main()
