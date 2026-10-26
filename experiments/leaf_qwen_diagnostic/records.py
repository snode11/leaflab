"""Closed, bounded records and bit-preserving observation payloads."""
import hashlib
import json
import math
import re
import struct
import sys

RUNTIME_SHA = '27db229dcbd5b7e4426575e9a2e93d4839c50938d6a7def8538dd11d1cee06f9'
MODEL = 'Qwen/Qwen3-VL-4B-Instruct'
REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'
LABELS = ('early_blight', 'late_blight', 'leaf_mold')
SOURCES = ('plantvillage', 'plantseg')
TRIALS = ('original_canonical', 'gray_canonical', 'original_cycle1', 'original_cycle2')
JSON_CAP, PROMPT_CAP, RAW_CAP = 256*1024, 64*1024, 32*1024
TENSOR_CAP, TOTAL_CAP, FREE_RESERVE = 8*1024**2, 96*1024**2, 15*1024**3
STAGES = ('reserved', 'template', 'processor_input', 'processor_output',
          'generation_input', 'generation_entered', 'generation_returned',
          'output_captured', 'decode_input', 'decode_output')
TENSORS = ('input_ids', 'attention_mask', 'image_grid_thw', 'pixel_values')
GENERATION = dict(max_new_tokens=32, do_sample=False, num_beams=1, use_cache=True)
STAGE_FIELDS = dict(reserved=(), template=('requested','effective','kwargs','rendered','prompt_sha256'),
    processor_input=('rgb','kwargs'), processor_output=('tensors',),
    generation_input=('tensors','kwargs','eos_ids','pad_id','config_source','image_token_id'),
    generation_entered=(), generation_returned=(), output_captured=('sequence',),
    decode_input=('continuation','kwargs','eos_positions','cap_reached'),
    decode_output=('raw_text','parsed_label'))


def require(ok, message='invalid diagnostic record'):
    if not ok:
        raise ValueError(message)


def closed(value, keys):
    require(type(value) is dict and set(value) == set(keys), 'closed record required')


def integer(value, low=0, high=2**63-1):
    require(type(value) is int and low <= value <= high, 'integer bound')


def text(value, cap=256):
    require(type(value) is str and 0 < len(value.encode('utf-8')) <= cap, 'text bound')


def digest_text(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None, 'digest required')


def canonical(value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False)+'\n').encode('utf-8')
    require(len(raw) <= JSON_CAP, 'JSON cap')
    return raw


def parse_json(raw):
    require(type(raw) is bytes and len(raw) <= JSON_CAP, 'JSON cap')
    def pairs(items):
        out = {}
        for k,v in items:
            require(k not in out, 'duplicate JSON key')
            out[k] = v
        return out
    def bad(_):
        raise ValueError('nonfinite JSON')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def header(kind, dtype, shape):
    return dict(schema_version=1, kind=kind, dtype=dtype, shape=list(shape), byte_order='little', layout='C')


def rgb_header(width, height):
    integer(width,1,448); integer(height,1,448)
    return header('rgb','uint8',[height,width,3])


def validate_payload(h, raw):
    closed(h, ('schema_version','kind','dtype','shape','byte_order','layout'))
    integer(h['schema_version'],1,1)
    require(h['byte_order']=='little' and h['layout']=='C')
    sizes={'int64':8,'bool':1,'float32':4,'bfloat16':2,'uint8':1}
    require(h['kind'] in ('tensor','rgb') and h['dtype'] in sizes)
    require(type(h['shape']) is list and 1 <= len(h['shape']) <= 4)
    for n in h['shape']: integer(n,1,TENSOR_CAP)
    require(type(raw) is bytes and len(raw) == math.prod(h['shape'])*sizes[h['dtype']] <= TENSOR_CAP)
    if h['kind']=='rgb':
        require(h['dtype']=='uint8' and h['shape'] in ([384,384,3],[448,448,3]))
    else:
        require(h['dtype']!='uint8')
    if h['dtype']=='bool': require(all(b in (0,1) for b in raw))
    if h['dtype']=='float32': require(all(math.isfinite(v[0]) for v in struct.iter_unpack('<f',raw)))
    if h['dtype']=='bfloat16': require(all((v[0]&0x7f80)!=0x7f80 for v in struct.iter_unpack('<H',raw)))


def payload_digest(h, raw):
    validate_payload(h, raw)
    encoded=json.dumps(h,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hashlib.sha256(len(encoded).to_bytes(8,'big')+encoded+raw).hexdigest()


def tensor_payload(tensor):
    import torch
    require(type(tensor) is torch.Tensor, 'exact tensor required')
    require(tensor.layout is torch.strided and not tensor.is_quantized and
            not tensor.is_conj() and not tensor.is_neg(), 'unsupported representation')
    names={torch.int64:'int64',torch.bool:'bool',torch.float32:'float32',torch.bfloat16:'bfloat16'}
    require(tensor.dtype in names and tensor.device.type != 'meta', 'unsupported dtype/device')
    require(0 < tensor.numel()*tensor.element_size() <= TENSOR_CAP, 'tensor cap')
    snapshot=tensor.detach().to(device='cpu').contiguous().clone()
    # uint8 view preserves BF16 bits without a numpy/float conversion.
    raw=bytes(snapshot.reshape(-1).view(torch.uint8).tolist())
    size=snapshot.element_size()
    if sys.byteorder=='big' and size>1:
        raw=b''.join(raw[i:i+size][::-1] for i in range(0,len(raw),size))
    h=header('tensor',names[snapshot.dtype],snapshot.shape)
    validate_payload(h,raw)
    return h,raw


def validate_panel(panel):
    require(type(panel) is list and len(panel)==6)
    ids,groups,hashes=set(),set(),set()
    for i,row in enumerate(panel):
        closed(row,('image_id','dataset_id','group_id','image_sha256','label_id','split'))
        text(row['image_id']); text(row['group_id']); digest_text(row['image_sha256'])
        require(row['dataset_id']==SOURCES[i//3] and row['label_id']==LABELS[i%3] and row['split']=='train')
        require(row['image_id'] not in ids and row['group_id'] not in groups and row['image_sha256'] not in hashes)
        ids.add(row['image_id']); groups.add(row['group_id']); hashes.add(row['image_sha256'])


def expected_schedule(panel):
    return [dict(ordinal=i*4+k,case_id=row['image_id'],trial=trial)
            for i,row in enumerate(panel) for k,trial in enumerate(TRIALS if i%2==0 else TRIALS[::-1])]


def validate_manifest(m):
    closed(m,('schema_version','synthetic','harness_version','serialization_version',
              'runtime_sha256','model_id','model_revision','profile','panel','schedule'))
    integer(m['schema_version'],1,1); integer(m['serialization_version'],1,1)
    require(type(m['synthetic']) is bool and m['harness_version']=='qwen_observer_v1')
    require(m['runtime_sha256']==RUNTIME_SHA and m['model_id']==MODEL and m['model_revision']==REVISION)
    closed(m['profile'],('device','precision','attention','seed'))
    integer(m['profile']['seed'],20260921,20260921)
    expected=('cpu','fake') if m['synthetic'] else ('cuda:0','sdpa')
    require((m['profile']['device'],m['profile']['attention'])==expected and m['profile']['precision']=='bfloat16')
    validate_panel(m['panel'])
    require(type(m['schedule']) is list and m['schedule']==expected_schedule(m['panel']))
    for row in m['schedule']:
        closed(row,('ordinal','case_id','trial')); integer(row['ordinal'],0,23)
    canonical(m)


def validate_identity(identity, manifest, ordinal):
    closed(identity,('ordinal','case_id','trial','source_image_sha256','supplied_rgb_sha256'))
    integer(identity['ordinal'],0,23)
    require(identity['ordinal']==ordinal)
    scheduled=manifest['schedule'][ordinal]
    require(all(identity[k]==v for k,v in scheduled.items()))
    source=next(row for row in manifest['panel'] if row['image_id']==identity['case_id'])
    require(identity['source_image_sha256']==source['image_sha256'])
    digest_text(identity['supplied_rgb_sha256'])


def stage_fields(stage, fields):
    require(stage in STAGE_FIELDS)
    closed(fields,STAGE_FIELDS[stage]); canonical(fields)
    if stage=='template':
        text(fields['rendered'],PROMPT_CAP); digest_text(fields['prompt_sha256'])
    if stage=='decode_output':
        require(type(fields['raw_text']) is str and len(fields['raw_text'].encode())<=RAW_CAP)
        parsed=fields['raw_text'] if fields['raw_text'] in LABELS else None
        require(fields['parsed_label']==parsed)
