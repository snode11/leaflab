"""Freeze additive development roles and reuse pinned predictions, without native work."""
import argparse
import hashlib
import json
from pathlib import Path
from .contracts import canonical,identity,require
from .roles import development_roles,historical_predictions,join_predictions
from leaflab.storage.files import read_bytes,safe_path


def unique(pairs):
    out={}
    for key,value in pairs:
        require(key not in out,'duplicate JSON key');out[key]=value
    return out


def pinned(record,root,*,lines=False,limit=16*2**20):
    identity(record['sha256'])
    path=Path(record['path']);path=path if path.is_absolute() else root/path
    raw=read_bytes(path.absolute(),limit,record['sha256'])
    return [json.loads(line,object_pairs_hook=unique) for line in raw.splitlines()] if lines else json.loads(raw,object_pairs_hook=unique)


def inventory(config,root):
    source=pinned(config['source'],root);comparison=pinned(config['comparison'],root)
    roles=development_roles(source,comparison,config.get('seed',17))
    predictions={}
    for name in ('compact','dino'):
        spec=config['predictions'][name]
        rows=pinned(spec['stream'],root,lines=True);receipt=pinned(spec['receipt'],root)
        normalized,pin=historical_predictions(rows,receipt,checkpoint_sha256=spec['checkpoint_sha256'],raw_sha256=spec['stream']['sha256'])
        predictions[name]=join_predictions(roles,normalized,pin,**pin)
    roles['input_provenance']=config
    return roles,predictions


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True);parser.add_argument('--sha256',required=True)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();root=safe_path(args.root.absolute());output=safe_path(args.output.absolute())
    config=json.loads(read_bytes(args.config.absolute(),2**20,args.sha256),object_pairs_hook=unique)
    roles,predictions=inventory(config,root)
    output.mkdir(parents=True,exist_ok=False)
    files={}
    for name,value in (('roles.json',roles),('predictions.json',predictions)):
        raw=(canonical(value)+'\n').encode()
        with (output/name).open('xb') as f:f.write(raw)
        require(read_bytes(output/name,len(raw))==raw,'inventory write readback failed')
        files[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    summary=dict(schema_version=1,kind='development',config_sha256=args.sha256,files=files,
        references=len(roles['references']),queries=len(roles['queries']),excluded=len(roles['excluded']),
        roles={role:sum(r['role']==role for r in roles['queries']) for role in ('fit','tune','calibration')},
        predictions={k:dict(available=len(v['available']),missing=len(v['missing_ids']),
            errors=sum(c['errors'] for c in v['support'])) for k,v in predictions.items()},
        native_work=False,test_status='not_admitted')
    with (output/'inventory.json').open('x') as f:f.write(canonical(summary)+'\n')
    print(json.dumps(summary))


if __name__=='__main__':main()
