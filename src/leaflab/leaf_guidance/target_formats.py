"""Explicit v2 envelope adaptation of retained targets; never calls a model.

V1 verdicts/raw bytes remain historical evidence. Only two closed JSON layouts,
optionally inside a whole JSON/plain Markdown fence, are admitted. Numerical
validation and exact request binding are delegated to the unchanged v1 parser.
"""
import hashlib
import json
import re
from .contracts import canonical,require,validate_pack
from .inventory import unique
from .preparation import parse_teacher
from .teacher_work import join

POLICY='leaf-bound-target-envelope-v2'


def parse_v2(raw_text,task):
    target,old=parse_teacher(raw_text,task)
    receipt=dict(old,parser=POLICY,strict_v1_status=old['status'],format='strict_json',
                 normalized_text_sha256=None)
    if old['status']!='invalid':return target,receipt
    try:
        text=raw_text.strip();fenced=False
        match=re.fullmatch(r'```(?:json)?\r?\n(.*)\r?\n```',text,re.DOTALL)
        if match:text=match.group(1);fenced=True
        obj=json.loads(text,object_pairs_hook=unique)
        require(type(obj) is dict,'object required')
        if set(obj)=={task['request_sha256']}:
            obj=dict(request_sha256=task['request_sha256'],values=obj[task['request_sha256']])
            layout='hash_key'
        else:
            require(set(obj)=={'request_sha256','values'},'closed target fields required')
            layout='strict_json'
        normalized=canonical(obj)
        candidate,checked=parse_teacher(normalized,task)
        # Never partially retain a malformed score matrix.
        if checked['status']!='invalid':
            target=candidate
            receipt.update(status=checked['status'],format=('fenced_' if fenced else '')+layout,
                normalized_text_sha256=hashlib.sha256(normalized.encode()).hexdigest())
    except (ValueError,TypeError,KeyError):
        pass
    return target,receipt


def reparse(pack,records):
    """Verify every original request/target/receipt, then change guidance only."""
    result=join(pack,records)
    fit={row['sample_id']:row for row in result['rows'] if row['role']=='fit'}
    audit=dict(parser=POLICY,scope='format-only; no score repair or new inference',families={})
    for family,items in records.items():
        receipts=[]
        for item in items:
            target,receipt=parse_v2(item['receipt']['raw_text'],item['request'])
            fit[item['sample_id']]['guidance'][family]=target
            receipts.append(dict(sample_id=item['sample_id'],**{k:v for k,v in receipt.items() if k!='raw_text'}))
        audit['families'][family]=dict(count=len(receipts),
            strict_v1_valid=sum(r['strict_v1_status']=='valid' for r in receipts),
            v2_valid=sum(r['status']=='valid' for r in receipts),receipts=receipts)
    return validate_pack(result),audit


def prepare_run(run,output,*,features_sha256,config_sha256,teacher_attempts=None):
    """Join complete pinned native streams into a new, exclusive v2 cache."""
    from pathlib import Path
    from leaflab.storage.files import read_bytes,safe_path
    from .contracts import TEACHERS,identity
    from .workflow import check_teacher_completion
    identity(features_sha256);identity(config_sha256)
    run=safe_path(Path(run).absolute());output=safe_path(Path(output).absolute())
    require(not output.exists(),'v2 output exists')
    teacher_attempts={} if teacher_attempts is None else teacher_attempts
    require(type(teacher_attempts) is dict and set(teacher_attempts)<=set(TEACHERS),'unknown teacher attempt')
    attempts={family:safe_path(Path(teacher_attempts.get(family,run/family)).absolute()) for family in TEACHERS}
    def read(path,maximum,pin=None):
        return json.loads(read_bytes(path,maximum,pin),object_pairs_hook=unique)
    completion=read(run/'features/completion.json',2**20)
    require(completion['status']=='complete' and completion['features']['sha256']==features_sha256,
            'feature completion differs')
    raw=read_bytes(run/'features/features.json',256*2**20,features_sha256)
    require(len(raw)==completion['features']['bytes'],'feature size differs')
    pack=validate_pack(json.loads(raw,object_pairs_hook=unique))
    require(pack['kind'] in ('generated','development') and all(r['role']!='test' for r in pack['rows']),
            'no held tests in format adaptation')
    count=sum(r['role']=='fit' for r in pack['rows']);records={};pins={}
    for family in TEACHERS:
        attempt=attempts[family]
        info=read(attempt/'completion.json',2**20)
        check_teacher_completion(info,family,features_sha256,count)
        require(info['config_sha256']==config_sha256,'teacher config differs')
        raw=read_bytes(attempt/'targets.jsonl',64*2**20,info['targets']['sha256'])
        require(len(raw)==info['targets']['bytes'],'teacher stream size differs')
        records[family]=[json.loads(line,object_pairs_hook=unique) for line in raw.splitlines()]
        require(len(records[family])==count,'teacher stream count differs')
        require(sum(i['receipt']['status']=='valid' for i in records[family])==info['valid'],
                'strict teacher valid count differs')
        pins[family]=info['targets']
    joined,audit=reparse(pack,records)
    audit.update(features_sha256=features_sha256,config_sha256=config_sha256,original_targets=pins,
        teacher_attempts={family:str(path) for family,path in attempts.items()},
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    output.mkdir(parents=True,exist_ok=False)
    def write(name,value):
        data=(canonical(value)+'\n').encode()
        with (output/name).open('xb') as stream:stream.write(data)
        return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
    joined_pin=write('training-pack.json',joined);audit_pin=write('target-format-audit.json',audit)
    result=dict(status='complete',kind=pack['kind'],parser=POLICY,new_inference=False,
        training_pack=joined_pin,audit=audit_pin,original_run=str(run),test_evaluation='not_run')
    write('completion.json',result)
    return result


def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--features-sha256',required=True)
    parser.add_argument('--config-sha256',required=True)
    parser.add_argument('--teacher-attempt',action='append',default=[],metavar='FAMILY=ABSOLUTE_PATH',
        help='Explicit completed corrective attempt; original failed outputs are not overwritten.')
    args=parser.parse_args()
    attempts={}
    for value in args.teacher_attempt:
        family,separator,path=value.partition('=')
        require(separator and family not in attempts and Path(path).is_absolute(),'unique explicit absolute attempt required')
        attempts[family]=Path(path)
    print(json.dumps(prepare_run(args.run,args.output,features_sha256=args.features_sha256,
        config_sha256=args.config_sha256,teacher_attempts=attempts)),flush=True)


if __name__=='__main__':main()
