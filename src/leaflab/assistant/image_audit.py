"""One cold local audit. The parent owns deadline and genuine job publication."""
import hashlib
from pathlib import Path
import time

from leaflab.storage.files import read_bytes
from . import understand, image_audit_contract as contract


def _terminal_eos(model, processor, new):
    """Count alone is not EOS evidence; use the declared generation/tokenizer IDs."""
    ids = getattr(getattr(model, 'generation_config', None), 'eos_token_id', None)
    if ids is None:
        ids = getattr(getattr(processor, 'tokenizer', None), 'eos_token_id', None)
    if type(ids) is int:
        ids = [ids]
    if type(ids) is not list or not ids or not all(type(x) is int and x>=0 for x in ids):
        return False
    value = new[0, -1].item()
    return type(value) is int and value in ids


def audit_description(data, *, legacy_root, request, table, producer_sha256, parser_sha256):
    """Text controls receive None, never a blank image or prepared image substitute."""
    started = time.monotonic()
    contract.validate_request(request, table=table)
    contract.sha(producer_sha256); contract.sha(parser_sha256)
    if request['image_input']:
        contract.require(type(data) is bytes and 0<len(data)<=8*1024**2, 'invalid_request')
        contract.require(hashlib.sha256(data).hexdigest()==request['original_sha256'])
    else:
        contract.require(data is None, 'invalid_request')
    code = control = result = None
    torch = transformers = model = processor = inputs = output = new = messages = texts = image = None
    try:
        read_bytes(Path(__file__).absolute(), 1024**2, producer_sha256)
        read_bytes(Path(contract.__file__).absolute(), 1024**2, parser_sha256)
        path = understand._verify_snapshot(legacy_root)
        if request['image_input']:
            image = understand._prepare(data)
        torch, transformers = understand._runtime_modules()
        # Coercion only for known-library version objects (e.g. torch.TorchVersion).
        torch_version, transformers_version = str(torch.__version__), str(transformers.__version__)
        contract.require(torch_version=='2.11.0' and transformers_version=='4.57.6')
        contract.require(torch.backends.mps.is_available(), 'unavailable')
        processor = transformers.AutoProcessor.from_pretrained(str(path), local_files_only=True,
                                                               revision=understand.REVISION)
        model = transformers.Qwen3VLForConditionalGeneration.from_pretrained(
            str(path), local_files_only=True, revision=understand.REVISION,
            dtype=torch.float16, attn_implementation='eager')
        model = model.to('mps')
        model.eval()
        content = [dict(type='image', image=image)] if request['image_input'] else []
        content.append(dict(type='text', text=request['user']))
        messages = [dict(role='system', content=[dict(type='text', text=request['system'])]),
                    dict(role='user', content=content)]
        inputs = processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors='pt', max_pixels=200704)
        count = inputs['input_ids'].shape[-1]
        contract.require(type(count) is int and 0<count<=1536, 'input_limit')
        inputs = {key:value.to('mps') for key,value in inputs.items()}
        with torch.inference_mode():
            output = model.generate(**inputs, do_sample=False, num_beams=1, max_new_tokens=384)
        new = output[:,count:]
        tokens = new.shape[-1]
        contract.require(type(tokens) is int and 0<tokens<=384, 'runtime_failure')
        reason = 'length' if tokens==384 else 'eos' if _terminal_eos(model, processor, new) else 'stop'
        texts = processor.batch_decode(new, skip_special_tokens=True, clean_up_tokenization_spaces=False)
        contract.require(type(texts) is list and len(texts)==1 and type(texts[0]) is str
                         and bool(texts[0]), 'runtime_failure')
        raw = None
        try:
            raw = texts[0].encode('utf-8')
        except UnicodeError:
            pass
        contract.require(raw is not None, 'invalid_encoding')
        contract.require(len(raw)<=32768, 'raw_limit')
        native = {k:v for k,v in contract.PROFILE.items() if k!='deadline_seconds'}
        native.update(input_tokens=count, output_tokens=tokens, prompt_sha256=request['prompt_sha256'],
            weights_sha256={k:v[1] for k,v in understand.SHARDS.items()}, policy_id=contract.POLICY_ID,
            **{k:request[k] for k in ('condition','image_input','pass1_job_id','pass1_job_sha256',
                                     'raw_text_sha256','statement_table_sha256','request_sha256')},
            producer_sha256=producer_sha256, parser_sha256=parser_sha256)
        result = dict(schema_version=1, kind='describe', input_sha256=request['original_sha256'],
            text=texts[0], identity=native, completion_reason=reason,
            elapsed_seconds=time.monotonic()-started,
            limitations=['Model assessment only—not independently verified.',
                         'Consumed-pixel parity is not instrumented.'])
    except contract.AuditError as exc:
        code = exc.code
    except understand.DescriptionError as exc:
        code = 'invalid_request' if exc.code=='invalid_image' else 'runtime_failure'
    except (KeyboardInterrupt, SystemExit) as exc:
        control = type(exc)
    except ImportError:
        code = 'unavailable'
    except Exception:
        code = 'runtime_failure'
    finally:
        data = raw = image = model = processor = inputs = output = new = messages = texts = content = None
        if torch is not None:
            try:
                torch.mps.empty_cache()
            except Exception:
                pass
        torch = transformers = None
    if control is not None:
        raise control() from None
    if code is not None:
        raise contract.AuditError(code) from None
    return result
