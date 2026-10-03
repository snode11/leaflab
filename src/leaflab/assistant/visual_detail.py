"""Isolated one-call candidate; never changes the app's default producer."""
import hashlib
from pathlib import Path
import time

from leaflab.storage.files import read_bytes
from . import understand

POLICY_ID = 'visual_detail_json_v1'
BASELINE_SHA256 = '5962075c0f277af4e44d7bcdb867b6a6733d42c7d62f5f54b54362250f5ace20'
SYSTEM = 'You describe images. Report only visible evidence and clearly distinguish uncertainty.'
PROMPT = ('Return exactly one JSON object with these four keys in this order: objects, appearance, '
          'layout, background. Every value must be a nonempty English string. In objects, describe '
          'the visible objects; qualify uncertain object identity briefly. In appearance, describe '
          'colour, shape, visible patterns and surface appearance. In layout, describe relative '
          'positions, overlap and framing within the visible image. In background, describe the '
          'visible background. Use exactly "Not stated." for a field you cannot describe; this '
          'does not mean that content is absent. Preserve useful visible detail rather than '
          'repeating the same statement across fields. Use at most 32 whitespace-separated words '
          'per value and at most 96 across all four values. Do not infer causes, health, disease, '
          'physical properties that cannot be seen, or treatment advice. Do not invent missing '
          'details or claim that unseen contents are absent. Return JSON only, with no Markdown, '
          'commentary, extra keys or headings.')


def verify_baseline():
    code = None
    try:
        read_bytes(Path(understand.__file__).absolute(), 1024**2, BASELINE_SHA256)
        digest = hashlib.sha256((understand.SYSTEM+'\n'+understand.PROMPT).encode()).hexdigest()
        if digest != 'b810e1d6220222820db0ccfece4711ade6d700361a5a51c227d57be0bee300d7':
            code = 'identity_changed'
    except Exception:
        code = 'identity_changed'
    if code:
        raise understand.DescriptionError(code) from None


def describe_visual_detail(data, *, legacy_root):
    """Cold offline generation; the parent owns the whole-attempt deadline."""
    started = time.monotonic()
    verify_baseline()
    code = None
    try:
        producer = hashlib.sha256(read_bytes(Path(__file__).absolute(), 1024**2)).hexdigest()
    except Exception:
        code = 'identity_changed'
    if code:
        raise understand.DescriptionError(code) from None
    image = understand._prepare(data)
    try:
        path = understand._verify_snapshot(legacy_root)
    except Exception:
        code = 'identity_changed'
    if code:
        raise understand.DescriptionError(code) from None
    torch = model = processor = inputs = output = new = messages = texts = None
    result = None
    control = None
    try:
        torch, transformers = understand._runtime_modules()
        # Only known-library metadata is converted, never external result fields.
        torch_version, transformers_version = str(torch.__version__), str(transformers.__version__)
        if torch_version != '2.11.0' or transformers_version != '4.57.6':
            raise understand.DescriptionError('identity_changed')
        if not torch.backends.mps.is_available():
            raise understand.DescriptionError('unavailable')
        processor = transformers.AutoProcessor.from_pretrained(str(path), local_files_only=True,
                                                               revision=understand.REVISION)
        model = transformers.Qwen3VLForConditionalGeneration.from_pretrained(
            str(path), local_files_only=True, revision=understand.REVISION,
            dtype=torch.float16, attn_implementation='eager')
        model = model.to('mps')
        model.eval()
        messages = [dict(role='system', content=[dict(type='text', text=SYSTEM)]),
                    dict(role='user', content=[dict(type='image', image=image),
                                              dict(type='text', text=PROMPT)])]
        inputs = processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors='pt', max_pixels=200704)
        count = inputs['input_ids'].shape[-1]
        if type(count) is not int or not 0 < count <= 1536:
            raise understand.DescriptionError('runtime_failure')
        inputs = {key: value.to('mps') for key, value in inputs.items()}
        with torch.inference_mode():
            output = model.generate(**inputs, do_sample=False, num_beams=1, max_new_tokens=384)
        new = output[:, count:]
        new_count = new.shape[-1]
        if type(new_count) is not int or not 0 < new_count <= 384:
            raise understand.DescriptionError('runtime_failure')
        texts = processor.batch_decode(new, skip_special_tokens=True, clean_up_tokenization_spaces=False)
        if type(texts) is not list or len(texts) != 1 or type(texts[0]) is not str or not texts[0].strip():
            raise understand.DescriptionError('runtime_failure')
        encoded = texts[0].encode('utf-8')
        if len(encoded) > 32768:
            raise understand.DescriptionError('raw_retention_failed')
        result = dict(schema_version=1, kind='describe', input_sha256=hashlib.sha256(data).hexdigest(),
            text=texts[0], identity=dict(model_id=understand.MODEL, model_revision=understand.REVISION,
                device='mps', precision='float16', attention='eager', torch_version=torch_version,
                transformers_version=transformers_version, input_tokens=count, output_tokens=new_count,
                max_pixels=200704, max_input_tokens=1536, max_new_tokens=384,
                prompt_sha256=hashlib.sha256((SYSTEM+'\n'+PROMPT).encode()).hexdigest(), do_sample=False,
                num_beams=1, weights_sha256={k: v[1] for k, v in understand.SHARDS.items()},
                description_policy_id=POLICY_ID, producer_sha256=producer,
                base_producer_sha256=BASELINE_SHA256),
            completion_reason='length' if new_count == 384 else 'eos',
            elapsed_seconds=time.monotonic()-started,
            limitations=['Generated descriptions are not verified against the image.'])
    except understand.DescriptionError as exc:
        code = exc.code
    except ImportError:
        code = 'unavailable'
    except Exception:
        code = 'runtime_failure'
    except (KeyboardInterrupt, SystemExit) as exc:
        control = type(exc)
    finally:
        model = processor = inputs = output = new = messages = texts = image = None
        if torch is not None:
            try:
                torch.mps.empty_cache()
            except Exception:
                pass
    if control:
        raise control() from None
    if code:
        raise understand.DescriptionError(code) from None
    return result
