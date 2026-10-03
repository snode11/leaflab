"""Authenticate received follow-up bytes without extraction or model loading."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

from experiments.leaf_refinement.assets import local_path,read_bytes,valid_sha,json_bytes,write_new
from experiments.leaf_adaptation_rental.backup import _stream_archive,check_incoming_space
from .campaign import selected_names,code_names,decode,validate_completed


def verify_backup(archive,receipt,completion,*,expected_sha256):
    try:
        archive,receipt,completion=map(local_path,(archive,receipt,completion))
        if not valid_sha(expected_sha256):raise ValueError('separately trusted archive SHA required')
        receipt_raw=read_bytes(receipt,maximum=2**20);completion_raw=read_bytes(completion,maximum=2**20)
        exported=decode(receipt_raw);complete=decode(completion_raw)
        names=selected_names(code_names())|{'complete.json'}
        if (type(exported) is not dict or set(exported)!={'path','sha256','members'} or type(exported['path']) is not str
                or exported['sha256']!=expected_sha256 or exported['members']!=sorted(names)):
            raise ValueError('export receipt identity conflict')
        data,hashes,sizes,count=_stream_archive(archive,expected_sha256,names)
        if data['complete.json']!=completion_raw:raise ValueError('completion sidecar differs from archive')
        validate_completed(data,hashes,sizes,complete)
        return dict(schema_version=1,verified=True,archive_sha256=expected_sha256,archive_bytes=count,
            receipt_sha256=hashlib.sha256(receipt_raw).hexdigest(),completion_sha256=hashlib.sha256(completion_raw).hexdigest(),
            checkpoints=18,held_streams=12,comparison_streams=6,engineering=complete['engineering'],
            automatic_promotion=False,full_extraction=False,models_loaded=False,member_sha256=hashes,member_bytes=sizes,
            verification_scope='Outer SHA; exact streamed members; original inputs/producers; 18 fit receipts; six-final seal; six comparison streams; CPU equations and recomputed source/comparison evaluation. No tensor deserialization or replay.')
    except (OSError,RuntimeError,tarfile.TarError,EOFError,KeyError,TypeError,AttributeError,UnicodeError,json.JSONDecodeError) as exc:
        raise ValueError('backup unavailable or inconsistent') from exc


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    space=sub.add_parser('space');space.add_argument('--destination',type=Path,required=True);space.add_argument('--incoming-bytes',type=int,required=True)
    verify=sub.add_parser('verify')
    for name in ('archive','receipt','completion','output'):verify.add_argument('--'+name,type=Path,required=True)
    verify.add_argument('--expected-sha256',required=True);args=parser.parse_args(argv)
    try:
        if args.command=='space':result=check_incoming_space(args.destination,args.incoming_bytes)
        else:
            output=local_path(args.output)
            if output.exists():raise ValueError('fresh verification output required')
            space_result=check_incoming_space(output.parent,0)
            result=verify_backup(args.archive,args.receipt,args.completion,expected_sha256=args.expected_sha256)
            result['space_at_verification']=space_result;raw=json_bytes(result)+b'\n'
            check_incoming_space(output.parent,len(raw));write_new(output,raw)
        print(json.dumps(result,sort_keys=True,allow_nan=False));return 0
    except (ValueError,OSError) as exc:print('Backup verification refused: '+str(exc));return 2


if __name__=='__main__':raise SystemExit(main())
