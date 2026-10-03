"""Separate local classifier profile; never a caption/historical-result substitute."""
import hashlib
import json
import re
from pathlib import Path

from leaflab.inference.contracts import LABELS

MODEL_ID = 'Qwen/Qwen3-VL-4B-Instruct'
MODEL_REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'
PROFILE_ID = 'qwen_leaf_mps_fp16_eager_v1'
PARSER_VERSION = 'qwen_leaf_exact_v1'
SYSTEM = 'Classify the tomato leaf disease. Return exactly one listed label and no explanation.'
USER = 'Choose exactly one label for this leaf image:\n' + '\n'.join(LABELS)
PROMPT_SHA256 = hashlib.sha256(json.dumps([SYSTEM, USER], separators=(',', ':')).encode()).hexdigest()
RECEIPT = 'outputs/testbench/acceptance_20261003/classifier_acceptance.json'


class ClassifierError(ValueError):
    def __init__(self,code):
        self.code=code
        super().__init__('Local classifier unavailable: '+code+'.')


def parse_label(text):
    return text if type(text) is str and text in LABELS else None


def classify_output(text, *, original_sha256, prepared_sha256, input_tokens, output_tokens, runtime=None):
    if (type(text) is not str or len(text.encode('utf-8')) > 32768
            or any(type(v) is not str or re.fullmatch('[0-9a-f]{64}', v) is None
                   for v in (original_sha256, prepared_sha256))
            or type(input_tokens) is not int or not 1 <= input_tokens <= 2016
            or type(output_tokens) is not int or not 0 <= output_tokens <= 32):
        raise ValueError('Invalid bounded classifier output.')
    if runtime is not None:
        fixed=dict(device='mps',precision='float16',attention='eager',prepared_width=384,
                   prepared_height=384,image_tokens=144,max_context=2048,max_new_tokens=32,
                   do_sample=False,num_beams=1)
        if (type(runtime) is not dict or set(runtime)!=set(fixed)|{'torch_version','transformers_version'}
                or any(type(runtime[k]) is not type(v) or runtime[k]!=v for k,v in fixed.items())
                or any(type(runtime[k]) is not str or not 0<len(runtime[k])<=128
                       for k in ('torch_version','transformers_version'))):
            raise ValueError('Classifier runtime identity differs.')
        runtime=dict(runtime)
    label = parse_label(text) if output_tokens < 32 else None
    return dict(raw_text=text, label=label, parse_status='valid' if label else 'invalid',
                error=None if label else 'invalid_output', model_id=MODEL_ID,
                revision=MODEL_REVISION, profile_id=PROFILE_ID, parser_version=PARSER_VERSION,
                prompt_sha256=PROMPT_SHA256, original_sha256=original_sha256,
                prepared_sha256=prepared_sha256, input_tokens=input_tokens, output_tokens=output_tokens,
                runtime=runtime)


def _verify_snapshot(root):
    # Reuse asset authentication only, never the description prompt or receipt.
    from leaflab.assistant.understand import _verify_snapshot as verify
    return verify(root)


def _runtime_modules():
    import torch
    import transformers
    return torch, transformers


def classifier_readiness(legacy_root):
    """Receipt/presence inspection only. Never imports or loads native runtime."""
    from leaflab.assistant.understand import _snapshot, SMALL, SHARDS
    from leaflab.storage.files import read_bytes
    root = Path(legacy_root)
    path = _snapshot(root)
    present = path.is_dir() and not path.is_symlink() and all(
        (path/name).is_file() and not (path/name).is_symlink() for name in (*SMALL, *SHARDS))
    accepted = False
    try:
        receipt = json.loads(read_bytes(root/RECEIPT, 64*1024))
        if (set(receipt) != {'schema_version', 'profile_id', 'producer_sha256', 'cases'}
                or type(receipt['schema_version']) is not int or receipt['schema_version'] != 1
                or receipt['profile_id'] != PROFILE_ID
                or receipt['producer_sha256'] != hashlib.sha256(read_bytes(Path(__file__).absolute(), 2**20)).hexdigest()
                or type(receipt['cases']) is not list or len(receipt['cases']) != 2):
            raise ValueError('Classifier acceptance required.')
        originals = set()
        for case in receipt['cases']:
            if set(case) != {'result', 'reaped', 'elapsed_seconds'} or case['reaped'] is not True:
                raise ValueError('Reaped acceptance case required.')
            result = case['result']
            checked = classify_output(result['raw_text'], original_sha256=result['original_sha256'],
                prepared_sha256=result['prepared_sha256'], input_tokens=result['input_tokens'],
                output_tokens=result['output_tokens'],runtime=result['runtime'])
            if checked != result or result['runtime'] is None or result['parse_status'] != 'valid' or not (
                    type(case['elapsed_seconds']) in (int,float) and 0 < case['elapsed_seconds'] <= 300):
                raise ValueError('Complete bounded classification required.')
            originals.add(result['original_sha256'])
        accepted = len(originals) == 2
    except Exception:
        pass
    return dict(available=present and accepted, runtime_verified=present and accepted,
                status='accepted' if present and accepted else 'available_unverified' if present else 'unavailable',
                profile_id=PROFILE_ID, model_id=MODEL_ID, revision=MODEL_REVISION)


def classify_image(data, *, legacy_root):
    """One bounded original classification. Admission is owned by the controller.

    Main may call this native boundary for the two explicitly authorized acceptance
    cases before enabling the HTTP capability. No HTTP flag bypasses that gate.
    """
    from PIL import Image, ImageOps
    from leaflab.evidence.robustness import _decode_preview
    try: source = _decode_preview(data)
    except Exception: raise ClassifierError('invalid_image') from None
    image = ImageOps.pad(source, (384,384), method=Image.Resampling.BICUBIC, color=(0,0,0))
    image = Image.frombytes('RGB', image.size, image.tobytes())
    try: path = _verify_snapshot(legacy_root)
    except Exception: raise ClassifierError('identity_changed') from None
    if PROMPT_SHA256 != 'c2f47bd3fb18ea05c9212f291d836064bee769c170a3307f4a3723d73bc1bc4d':
        raise ClassifierError('identity_changed')
    error = None
    result = None
    torch = None
    model = processor = inputs = output = new = None
    try:
        torch, transformers = _runtime_modules()
        if not torch.backends.mps.is_available():
            raise ClassifierError('model_unavailable')
        processor = transformers.AutoProcessor.from_pretrained(str(path), revision=MODEL_REVISION,
                                                                local_files_only=True, use_fast=True)
        model = transformers.Qwen3VLForConditionalGeneration.from_pretrained(str(path),
            revision=MODEL_REVISION, local_files_only=True, dtype=torch.float16, attn_implementation='eager')
        if getattr(model.config, '_commit_hash', None) not in (None, MODEL_REVISION):
            raise ClassifierError('identity_changed')
        model = model.to('mps')
        model.eval()
        messages = [dict(role='system', content=SYSTEM), dict(role='user', content=[
            {'type': 'image'}, {'type': 'text', 'text': USER}])]
        text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = processor(text=[text], images=[image], return_tensors='pt', padding=False,
                           truncation=False, do_resize=False)
        ids = inputs['input_ids']
        count = ids.shape[-1]
        token = processor.tokenizer.convert_tokens_to_ids('<|image_pad|>')
        if (ids.shape[0] != 1 or not 0 < count <= 2016
                or inputs['image_grid_thw'].tolist() != [[1,24,24]]
                or ids.tolist()[0].count(token) != 144):
            raise ValueError('Classifier token/preparation bounds changed.')
        inputs = {key: value.to('mps') for key, value in inputs.items()}
        with torch.inference_mode():
            output = model.generate(**inputs, do_sample=False, num_beams=1, max_new_tokens=32)
        new = output[:, count:]
        texts = processor.batch_decode(new, skip_special_tokens=True, clean_up_tokenization_spaces=False)
        if len(texts) != 1:
            raise ValueError('One output required.')
        result = classify_output(texts[0], original_sha256=hashlib.sha256(data).hexdigest(),
            prepared_sha256=hashlib.sha256(image.tobytes()).hexdigest(),
            input_tokens=count, output_tokens=new.shape[-1],runtime=dict(
                torch_version=str(torch.__version__),transformers_version=str(transformers.__version__),
                device='mps',precision='float16',attention='eager',prepared_width=384,prepared_height=384,
                image_tokens=144,max_context=2048,max_new_tokens=32,do_sample=False,num_beams=1))
    except ClassifierError as exc:
        error=exc.code
    except ImportError:
        error='model_unavailable'
    except Exception:
        error='prediction_failed'
    finally:
        model = processor = inputs = output = new = None
        if torch is not None:
            try: torch.mps.empty_cache()
            except Exception: pass
    if error is not None:
        raise ClassifierError(error) from None
    return result
