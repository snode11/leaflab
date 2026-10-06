"""Closed, model-free uploaded-description identities and result contracts."""
import hashlib
import json
import math
import re
from pathlib import Path

from leaflab.storage.errors import require
from leaflab.storage.files import read_bytes
from leaflab.storage.store import identifier, text

PROFILE_ID = 'qwen3_vl_4b_visible_description_mps_fp16_v1'
PRODUCERS = ('assistant/understand.py', 'descriptions/contracts.py', 'descriptions/runtime.py')
ERRORS = ('invalid_image', 'identity_changed', 'unavailable', 'runtime_failure',
          'worker_failure', 'timeout', 'cancelled', 'process_interrupted')
TERMINAL = ('completed', 'failed', 'cancelled', 'interrupted')
RESERVATION = 1024**2


def canonical(value, maximum=65536):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    require(len(raw.encode('utf-8')) <= maximum, 'Description record exceeds limit.', 'integrity')
    return raw


def parse(raw):
    require(type(raw) is str, 'Invalid description record.', 'integrity')
    value = json.loads(raw)
    require(canonical(value) == raw, 'Noncanonical description record.', 'integrity')
    return value


def digest(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}', value),
            'Invalid description digest.', 'integrity')
    return value


def command(value):
    require(type(value) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}', value),
            'Invalid command identity.')
    return value


def _base_profile():
    # This module is stdlib-only; importing it never loads the model.
    from leaflab.assistant import understand as producer
    return dict(profile_id=PROFILE_ID, model_id=producer.MODEL, model_revision=producer.REVISION,
                device='mps', precision='float16', attention='eager',
                max_pixels=producer.MAX_PIXELS, max_input_tokens=producer.MAX_INPUT,
                max_new_tokens=producer.MAX_OUTPUT, do_sample=False, num_beams=1,
                deadline_seconds=300,
                prompt_sha256=hashlib.sha256((producer.SYSTEM+'\n'+producer.PROMPT).encode()).hexdigest(),
                weights_sha256={key: value[1] for key, value in producer.SHARDS.items()})


def current_profile():
    root = Path(__file__).absolute().parent.parent
    return dict(_base_profile(), producer_sha256s={
        name: hashlib.sha256(read_bytes(root/name, 1024**2)).hexdigest() for name in PRODUCERS})


def validate_profile(value):
    expected = _base_profile()
    require(type(value) is dict and set(value) == set(expected) | {'producer_sha256s'},
            'Invalid description profile.', 'integrity')
    for key, item in expected.items():
        require(type(value[key]) is type(item) and value[key] == item,
                'Description profile differs.', 'integrity')
    producers = value['producer_sha256s']
    require(type(producers) is dict and set(producers) == set(PRODUCERS),
            'Invalid description producer map.', 'integrity')
    for sha in producers.values(): digest(sha)
    return value


def validate_image(value):
    require(type(value) is dict and set(value) == {
        'image_id','origin','input_sha256','media_type','width','height','preview_sha256'},
        'Invalid description image.', 'integrity')
    identifier(value['image_id']); digest(value['input_sha256']); digest(value['preview_sha256'])
    require(value['origin'] == 'user_upload' and value['media_type'] in
            ('image/jpeg','image/png','image/webp') and all(
                type(value[k]) is int and value[k] > 0 for k in ('width','height'))
            and value['width']*value['height'] <= 20_000_000,
            'Invalid description image fields.', 'integrity')
    return value


def validate_result(result, *, image, profile):
    validate_image(image); validate_profile(profile)
    require(type(result) is dict and set(result) == {
        'schema_version','kind','input_sha256','text','identity',
        'completion_reason','elapsed_seconds','limitations'},
        'Invalid description result.', 'integrity')
    require(type(result['schema_version']) is int and result['schema_version'] == 1
            and result['kind'] == 'describe' and result['input_sha256'] == image['input_sha256'],
            'Description input identity differs.', 'integrity')
    text(result['text'], 32768, False)
    keys = ('model_id','model_revision','device','precision','attention','max_pixels',
            'max_input_tokens','max_new_tokens','do_sample','num_beams','prompt_sha256','weights_sha256')
    observed = result['identity']
    require(type(observed) is dict and set(observed) ==
            set(keys) | {'torch_version','transformers_version','input_tokens','output_tokens'},
            'Invalid description runtime identity.', 'integrity')
    for key in keys:
        require(type(observed[key]) is type(profile[key]) and observed[key] == profile[key],
                'Description runtime profile differs.', 'integrity')
    for key in ('torch_version','transformers_version'): text(observed[key], 128, False)
    for key, maximum in (('input_tokens',1536), ('output_tokens',128)):
        require(type(observed[key]) is int and 1 <= observed[key] <= maximum,
                'Invalid description token count.', 'integrity')
    elapsed = result['elapsed_seconds']
    require(type(elapsed) in (int,float) and math.isfinite(elapsed) and 0 <= elapsed <= 300,
            'Invalid description duration.', 'integrity')
    require(result['completion_reason'] == ('length' if observed['output_tokens'] == 128 else 'eos'),
            'Invalid description completion.', 'integrity')
    require(type(result['limitations']) is list and 1 <= len(result['limitations']) <= 8,
            'Invalid description limitations.', 'integrity')
    for item in result['limitations']: text(item, 1024, False)
    canonical(result)
    return result
