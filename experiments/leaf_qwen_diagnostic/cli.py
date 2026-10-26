"""Generated schema fixtures and validation only; no native loader or asset paths."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from . import records as r
from .controls import schedule
from .store import Journal, validate_run


def fixture(root):
    """Write invented records, explicitly not observations of an actual runtime."""
    from experiments.leaf_reference.qwen_runtime import messages
    from .controls import effective_messages
    panel=[dict(image_id=f'generated-{i}',dataset_id=s,group_id=f'group-{i}',
                image_sha256=hashlib.sha256(f'NOT SOURCE PIXELS {i}'.encode()).hexdigest(),
                label_id=l,split='train')
           for i,(s,l) in enumerate((s,l) for s in r.SOURCES for l in r.LABELS)]
    m=dict(schema_version=1,synthetic=True,harness_version='qwen_observer_v1',serialization_version=1,
           runtime_sha256=r.RUNTIME_SHA,model_id=r.MODEL,model_revision=r.REVISION,
           profile=dict(device='cpu',precision='bfloat16',attention='fake',seed=20260921),
           panel=panel,schedule=list(schedule(panel)))
    journal=Journal.create(Path(root),m)
    for row in m['schedule']:
        index=row['ordinal']//4; shade=128 if row['trial']=='gray_canonical' else index+1
        supplied=bytes([shade])*(448*448*3)
        identity=dict(row,source_image_sha256=panel[index]['image_sha256'],
                      supplied_rgb_sha256=hashlib.sha256(supplied).hexdigest())
        a=journal.begin(f"fixture-{row['ordinal']}",identity)
        requested=messages(); effective=effective_messages(requested,row['trial'])
        rendered='GENERATED SCHEMA FIXTURE: '+json.dumps(effective,sort_keys=True)
        a.event('template',dict(requested=requested,effective=effective,
            kwargs=dict(tokenize=False,add_generation_prompt=True),rendered=rendered,
            prompt_sha256=hashlib.sha256(rendered.encode()).hexdigest()))
        a.event('processor_input',dict(rgb=a.blob(r.rgb_header(384,384),bytes([shade])*(384*384*3)),
            kwargs=dict(text=[rendered],return_tensors='pt',padding=False,truncation=False,
                        do_resize=False,return_offsets_mapping=False)))
        ids=[200]*144+[10]
        def tensor(dtype,shape,raw,strides):
            return dict(payload=a.blob(r.header('tensor',dtype,shape),raw),device='cpu',strides=strides)
        tensors=dict(input_ids=tensor('int64',[1,145],struct.pack('<145q',*ids),[145,1]),
            attention_mask=tensor('int64',[1,145],struct.pack('<145q',*([1]*145)),[145,1]),
            image_grid_thw=tensor('int64',[1,3],struct.pack('<3q',1,24,24),[3,1]),
            pixel_values=tensor('bfloat16',[1,2],struct.pack('<2H',0x3f80,0x4000),[2,1]))
        a.event('processor_output',dict(tensors=tensors))
        a.event('generation_input',dict(tensors=tensors,kwargs=dict(r.GENERATION),eos_ids=[900],pad_id=0,image_token_id=200,
            config_source=dict(eos='model.generation_config',pad='model.generation_config')))
        a.event('generation_entered',{}); a.event('generation_returned',{})
        a.event('output_captured',dict(sequence=a.blob(r.header('tensor','int64',[1,147]),
                                                     struct.pack('<147q',*(ids+[12,900])))))
        a.event('decode_input',dict(continuation=a.blob(r.header('tensor','int64',[1,2]),struct.pack('<2q',12,900)),
            kwargs=dict(skip_special_tokens=True,clean_up_tokenization_spaces=False),eos_positions=[1],cap_reached=False))
        a.event('decode_output',dict(raw_text=' early_blight\n',parsed_label=None))
        a.finish('complete',{})
    return validate_run(Path(root))


def main(argv=None):
    parser=argparse.ArgumentParser(description='Synthetic fixture/record validation only. No native execution.')
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('fixture',help='invented schema records, no model calls').add_argument('--out',required=True,type=Path)
    sub.add_parser('validate',help='read-only bounded validation').add_argument('--root',required=True,type=Path)
    args=parser.parse_args(argv)
    try:
        result=fixture(args.out) if args.command=='fixture' else validate_run(args.root)
    except (OSError,ValueError,TypeError,KeyError):
        result=dict(status='invalid',error_category='refused')
    # Do not print retained prompts/raw data or filesystem paths.
    public={key:value for key,value in result.items() if key!='rows'}
    print(json.dumps(public,sort_keys=True,allow_nan=False))
    return {'complete':0,'incomplete':2,'invalid':3}[result['status']]
