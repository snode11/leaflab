"""Fixed-sequence likelihoods; native code is lazy and needs full asset pins.

No generation, shared KV cache, training, temperature or native launch command.
Injected generated runtimes are explicitly separate from authenticated files.
"""
from dataclasses import dataclass, replace
import hashlib
import math
from pathlib import Path
import numpy as np

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from .teacher_pixels import RGBView

MODEL_ID = 'Qwen/Qwen3-VL-4B-Instruct'
REVISION = 'ebb281ec70b05090aa6165b016eac8ec08e71b17'
PROMPT = 'Compared with the normal reference, does the query show a visible defect? Answer normal or anomalous.'
PROMPT_ID = n.canonical_digest(dict(messages=[{'role': 'user', 'content': [
    {'type': 'image'}, {'type': 'image'}, {'type': 'text', 'text': PROMPT}]}]))
SCORING_ID = n.canonical_digest(dict(candidates=['normal', 'anomalous'], termination='<|im_end|>',
                                    mean='body-plus-one-terminator', logits='j-1-f32', average='f64',
                                    image_order=['reference', 'query'], use_cache=False))


def messages(answer=None):
    result = [{'role': 'user', 'content': [{'type': 'image'}, {'type': 'image'},
                                          {'type': 'text', 'text': PROMPT}]}]
    if answer is not None:
        if type(answer) is not str or answer not in ('normal', 'anomalous'):
            raise ReliabilityError('fixed answer required')
        result.append({'role': 'assistant', 'content': answer})
    return result


def answer_positions(input_ids, offsets, *, expanded_prefix, answer, termination_id):
    if (type(input_ids) is not tuple or type(offsets) is not tuple or len(input_ids) != len(offsets)
            or not 0 < len(input_ids) <= 2048 or type(termination_id) is not int
            or termination_id < 0 or any(type(i) is not int or i < 0 for i in input_ids)
            or type(expanded_prefix) is not str or answer not in ('normal', 'anomalous')):
        raise ReliabilityError('invalid bounded joint tokens')
    start, end = len(expanded_prefix), len(expanded_prefix) + len(answer)
    positions = []
    for i, pair in enumerate(offsets):
        if type(pair) is not tuple or len(pair) != 2 or any(type(v) is not int or v < 0 for v in pair):
            raise ReliabilityError('invalid joint offsets')
        left, right = pair
        if right < left:
            raise ReliabilityError('invalid joint offset order')
        if right > start and left < end:
            if left < start or right > end or right == left:
                raise ReliabilityError('token crosses answer boundary')
            positions.append(i)
    if (not 1 <= len(positions) <= 32 or positions[0] < 1
            or positions != list(range(positions[0], positions[-1]+1))
            or offsets[positions[0]][0] != start or offsets[positions[-1]][1] != end):
        raise ReliabilityError('missing or malformed answer span')
    eos = positions[-1] + 1
    if eos >= len(input_ids) or input_ids[eos] != termination_id:
        raise ReliabilityError('one immediate verified terminator required')
    return tuple(positions) + (eos,)


@dataclass(frozen=True)
class EncodedCandidate:
    input_ids: tuple[int, ...]
    offsets: tuple[tuple[int, int], ...]
    expanded_prefix: str
    rendered_text: str
    prefix_ids: tuple[int, ...]
    termination_id: int
    image_grid: tuple[tuple[int, int, int], ...]
    image_tokens: int


@dataclass(frozen=True)
class SequenceScore:
    candidate: str
    token_ids: tuple[int, ...]
    scored_positions: tuple[int, ...]
    token_logprobs: tuple[float, ...]
    mean_logprob: float

    def __post_init__(self):
        if type(self.candidate) is not str or self.candidate not in ('normal', 'anomalous'):
            raise ReliabilityError('invalid candidate')
        if any(type(v) is not tuple for v in (self.token_ids, self.scored_positions, self.token_logprobs)):
            raise ReliabilityError('immutable sequence evidence required')
        if not 2 <= len(self.token_ids) <= 33 or len({len(v) for v in (
                self.token_ids, self.scored_positions, self.token_logprobs)}) != 1:
            raise ReliabilityError('invalid sequence evidence count')
        if any(type(i) is not int or i < 0 for i in self.token_ids) or any(
                type(i) is not int or i < 1 for i in self.scored_positions):
            raise ReliabilityError('invalid sequence token/position')
        if self.scored_positions != tuple(range(self.scored_positions[0], self.scored_positions[0]+len(self.token_ids))):
            raise ReliabilityError('noncontiguous score positions')
        for value in self.token_logprobs + (self.mean_logprob,):
            n._number(value)
            if value > 0:
                raise ReliabilityError('positive log probability')
        if float(np.mean(self.token_logprobs, dtype=np.float64)) != self.mean_logprob:
            raise ReliabilityError('sequence mean does not reconstruct')


def sequence_score(candidate, token_ids, positions, selected_logits):
    if (type(selected_logits) is not np.ndarray or selected_logits.ndim != 2
            or selected_logits.shape[0] != len(token_ids) or selected_logits.shape[1] < 1
            or selected_logits.dtype.kind != 'f' or not np.isfinite(selected_logits).all()
            or any(type(i) is not int or not 0 <= i < selected_logits.shape[1] for i in token_ids)):
        raise ReliabilityError('invalid selected logits')
    logits = selected_logits.astype(np.float32)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        try:
            shifted = logits - logits.max(axis=1, keepdims=True)
            logp = shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))
            values = tuple(float(v) for v in logp[np.arange(len(token_ids)), list(token_ids)])
        except FloatingPointError:
            raise ReliabilityError('nonfinite likelihood') from None
    return SequenceScore(candidate, token_ids, positions, values, float(np.mean(values, dtype=np.float64)))


def normalize_scores(normal, anomalous):
    if type(normal) is not SequenceScore or type(anomalous) is not SequenceScore:
        raise ReliabilityError('typed fixed sequence scores required')
    replace(normal)
    replace(anomalous)
    if (normal.candidate, anomalous.candidate) != ('normal', 'anomalous'):
        raise ReliabilityError('candidate order mismatch')
    return float(np.exp(anomalous.mean_logprob - np.logaddexp(normal.mean_logprob, anomalous.mean_logprob)))


@dataclass(frozen=True)
class ViewScore:
    normal: SequenceScore
    anomalous: SequenceScore
    q: float
    prompt_id: str
    model_id: str
    revision: str
    reference_sha256: str
    query_sha256: str
    context_tokens: tuple[int, int]
    image_grid: tuple[tuple[int, int, int], ...]
    image_tokens: int
    forward_attempts: int
    forward_completions: int

    def __post_init__(self):
        for value in (self.prompt_id, self.reference_sha256, self.query_sha256):
            n._hex(value)
        if (self.prompt_id != PROMPT_ID or self.model_id != MODEL_ID or self.revision != REVISION
                or self.q != normalize_scores(self.normal, self.anomalous)
                or type(self.q) is not float or not 0 <= self.q <= 1
                or self.image_grid != ((1,14,14),(1,14,14)) or type(self.image_grid) is not tuple
                or type(self.image_tokens) is not int or self.image_tokens != 98
                or type(self.context_tokens) is not tuple or len(self.context_tokens) != 2
                or any(type(i) is not int or not 1 <= i <= 2048 for i in self.context_tokens)
                or type(self.forward_attempts) is not int or type(self.forward_completions) is not int
                or self.forward_attempts != 2 or self.forward_completions != 2):
            raise ReliabilityError('invalid completed two-candidate score')


class ScoringFailure(ReliabilityError):
    def __init__(self, code, attempts=0, completions=0):
        if code not in ('tokens', 'nonfinite', 'oom', 'runtime', 'identity', 'deadline'):
            raise ReliabilityError('unknown scoring failure')
        self.code, self.attempts, self.completions = code, attempts, completions
        super().__init__(code)


def validate_recipe(recipe):
    fixed = dict(device='cuda:0', precision='bfloat16', attention='sdpa', seed=17, max_context=2048)
    if type(recipe) is not dict or type(recipe.get('generated')) is not bool:
        raise ReliabilityError('explicit teacher evidence phase required')
    pins = {'environment_record_id', 'torch_version', 'transformers_version', 'numpy_version'}
    fields = set(fixed) | {'generated', 'model_receipt_digest'} | (set() if recipe['generated'] else pins)
    if (set(recipe) != fields
            or type(recipe['generated']) is not bool or any(
                type(recipe[k]) is not type(v) or recipe[k] != v for k,v in fixed.items())):
        raise ReliabilityError('fixed teacher runtime recipe required')
    n._hex(recipe['model_receipt_digest'])
    if not recipe['generated']:
        from .native_assets import version_string
        from leaflab.reliability.contracts import identifier
        identifier(recipe['environment_record_id'])
        for name in ('torch_version', 'transformers_version', 'numpy_version'):
            if type(recipe[name]) is not str: raise ReliabilityError('exact native runtime pins required')
            version_string(recipe[name])
        if recipe['transformers_version'] != '4.57.6' or recipe['numpy_version'] != np.__version__:
            raise ReliabilityError('native teacher runtime pin mismatch')
    return dict(recipe)


class LocalQwenTeacher:
    def __init__(self, *, runtime_factory=None):
        self._factory = runtime_factory
        self._runtime = None
        self._load_attempted = False
        self._closed = False

    def load(self, *, admitted_snapshot, runtime_recipe):
        recipe = validate_recipe(runtime_recipe)
        if self._load_attempted or self._closed:
            raise ReliabilityError('one model load attempt; no reload')
        if type(admitted_snapshot) is not dict or admitted_snapshot.get('receipt_digest') != recipe['model_receipt_digest']:
            raise ReliabilityError('snapshot/runtime receipt mismatch')
        if recipe['generated']:
            if admitted_snapshot != {'generated': True, 'receipt_digest': recipe['model_receipt_digest']} or self._factory is None:
                raise ReliabilityError('generated runtime needs explicit injected boundary; not native authority')
        else:
            _verify_snapshot(admitted_snapshot)
        self._load_attempted = True
        failed = False
        try:
            self._runtime = (self._factory or _NativeRuntime)(snapshot=admitted_snapshot, recipe=recipe)
        except Exception:
            failed = True
        if failed:
            raise ScoringFailure('runtime') from None

    def score(self, reference, query, *, on_forward):
        if self._runtime is None or self._closed or type(reference) is not RGBView or type(query) is not RGBView:
            raise ReliabilityError('loaded teacher and bound RGB views required')
        replace(reference)
        replace(query)
        if reference.view != 'reference' or query.view == 'reference':
            raise ReliabilityError('reference first and query second required')
        scores, counts, attempts, completions, failure = [], [], 0, 0, None
        for candidate in ('normal', 'anomalous'):
            try:
                encoded = self._runtime.encode(reference, query, candidate)
                if type(encoded) is not EncodedCandidate or (encoded.image_grid, encoded.image_tokens) != (
                        ((1,14,14),(1,14,14)),98):
                    raise ScoringFailure('tokens')
                if encoded.rendered_text != encoded.expanded_prefix + candidate + '<|im_end|>\n':
                    raise ScoringFailure('tokens')
                positions = answer_positions(encoded.input_ids, encoded.offsets,
                    expanded_prefix=encoded.expanded_prefix, answer=candidate, termination_id=encoded.termination_id)
                if encoded.input_ids[:positions[0]] != encoded.prefix_ids:
                    raise ScoringFailure('tokens')
                on_forward('attempt', candidate)
                attempts += 1
                logits = self._runtime.forward(encoded, logits_positions=tuple(i-1 for i in positions), use_cache=False)
                completions += 1
                on_forward('complete', candidate)
                scores.append(sequence_score(candidate, tuple(encoded.input_ids[i] for i in positions), positions, logits))
                counts.append(len(encoded.input_ids))
            except ScoringFailure as error:
                failure = error.code
            except ReliabilityError:
                failure = 'tokens'
            except Exception:
                failure = 'runtime'
            if failure is not None:
                break
        # Raise after leaving exception handlers so no external context is retained.
        if failure is not None:
            raise ScoringFailure(failure, attempts, completions) from None
        return ViewScore(scores[0], scores[1], normalize_scores(*scores), PROMPT_ID, MODEL_ID, REVISION,
                         reference.rgb_bytes_sha256, query.rgb_bytes_sha256, tuple(counts),
                         ((1,14,14),(1,14,14)),98,attempts,completions)

    def close(self):
        runtime, self._runtime = self._runtime, None
        self._closed = True
        failed = False
        try:
            if runtime is not None:
                runtime.close()
        except Exception:
            failed = True
        if failed:
            raise ScoringFailure('runtime') from None


def _verify_snapshot(snapshot):
    """Verify declared full inventory, not admission from dirname or config alone.

    Expected receipt digest is independently supplied by Main's run specification;
    neither this check nor a caller's generated=False grants a scientific run.
    """
    keys = {'generated','receipt_digest','path','model_id','revision','files'}
    if type(snapshot) is not dict or set(snapshot) != keys or snapshot['generated'] is not False:
        raise ReliabilityError('full pinned local model inventory required')
    path = snapshot['path']
    if (type(path) is not type(Path()) or not path.is_absolute() or path.resolve() != path or not path.is_dir()
            or path.name != REVISION or snapshot['model_id'] != MODEL_ID or snapshot['revision'] != REVISION):
        raise ReliabilityError('local model path/revision mismatch')
    required = {'config.json','tokenizer.json','tokenizer_config.json','chat_template.json',
                'preprocessor_config.json','model.safetensors.index.json',
                'model-00001-of-00002.safetensors','model-00002-of-00002.safetensors',
                'generation_config.json','vocab.json','merges.txt','video_preprocessor_config.json'}
    inventory = snapshot['files']
    if type(inventory) is not dict or set(inventory) != required:
        raise ReliabilityError('exact model inventory required')
    entries = {entry.name for entry in path.iterdir()}
    if entries-required-{'.cache'}:
        raise ReliabilityError('unbound snapshot runtime entry refused')
    cache = path/'.cache'
    if cache.is_symlink() or (cache.exists() and not cache.is_dir()):
        raise ReliabilityError('unsafe local download metadata directory')
    wire = {k:v for k,v in snapshot.items() if k not in ('path','receipt_digest')}
    if n.canonical_digest(wire) != snapshot['receipt_digest']:
        raise ReliabilityError('model inventory receipt mismatch')
    for name, expected in inventory.items():
        n._hex(expected)
        file = path/name
        if not file.is_file() or file.is_symlink():
            raise ReliabilityError('missing or linked model inventory file')
        digest = hashlib.sha256()
        with file.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024*1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ReliabilityError('model asset digest mismatch')


class _NativeRuntime:
    """Dormant two-image native implementation; never entered by generated QA."""
    def __init__(self, *, snapshot, recipe):
        import torch
        import transformers
        if (transformers.__version__ != recipe['transformers_version']
                or str(torch.__version__) != recipe['torch_version'] or np.__version__ != recipe['numpy_version']
                or not torch.cuda.is_available()
                or not torch.cuda.is_bf16_supported()):
            raise ReliabilityError('pinned CUDA/BF16/Transformers runtime unavailable')
        self.torch = torch
        self.processor = transformers.AutoProcessor.from_pretrained(str(snapshot['path']), local_files_only=True, use_fast=True)
        if not self.processor.tokenizer.is_fast:
            raise ReliabilityError('fast joint tokenizer required')
        torch.manual_seed(17)
        self.model = transformers.Qwen3VLForConditionalGeneration.from_pretrained(str(snapshot['path']),
            local_files_only=True, dtype=torch.bfloat16, device_map={'':'cuda:0'}, attn_implementation='sdpa')
        if getattr(self.model.config, '_commit_hash', None) not in (None, REVISION):
            raise ReliabilityError('loaded revision mismatch')
        self.model.eval()
        for parameter in self.model.parameters():
            parameter.requires_grad_(False)
        self._inputs = None

    def encode(self, reference, query, candidate):
        from PIL import Image
        images = [Image.frombytes('RGB',(224,224), v.rgb_bytes) for v in (reference,query)]
        try:
            prefix = self.processor.apply_chat_template(messages(), tokenize=False, add_generation_prompt=True)
            full = self.processor.apply_chat_template(messages(candidate), tokenize=False, add_generation_prompt=False)
            inputs = self.processor(text=[full], images=images, return_tensors='pt', padding=False,
                                     truncation=False, do_resize=False, return_offsets_mapping=True)
        finally:
            for image in images:
                image.close()
        grid = tuple(tuple(row) for row in inputs['image_grid_thw'].tolist())
        marker = self.processor.image_token
        if prefix.count(marker) != 2 or grid != ((1,14,14),(1,14,14)):
            raise ReliabilityError('two fixed image grids required')
        expanded = prefix.replace(marker, '<|teacher_marker|>'*49)
        expanded = expanded.replace('<|teacher_marker|>',marker)
        ids = tuple(inputs['input_ids'][0].tolist())
        termination = self.processor.tokenizer.convert_tokens_to_ids('<|im_end|>')
        if self.processor.tokenizer.encode('<|im_end|>', add_special_tokens=False) != [termination]:
            raise ReliabilityError('one end-of-assistant token required')
        encoded = EncodedCandidate(ids, tuple(tuple(row) for row in inputs.pop('offset_mapping')[0].tolist()),
                                    expanded, full.replace(marker,marker*49),
                                    tuple(self.processor.tokenizer.encode(expanded, add_special_tokens=False)),
                                    termination, grid, sum(i == self.processor.image_token_id for i in ids))
        self._to_device(inputs)
        return encoded

    def _to_device(self, inputs):
        self._inputs = None
        oom = False
        try:
            self._inputs = {k:v.to('cuda:0') for k,v in inputs.items()}
        except self.torch.OutOfMemoryError:
            oom = True
        if oom:
            raise ScoringFailure('oom') from None

    def forward(self, encoded, *, logits_positions, use_cache):
        if use_cache or self._inputs is None:
            raise ReliabilityError('uncached encoded candidate required')
        inputs, self._inputs = self._inputs, None
        oom = False
        try:
            with self.torch.inference_mode():
                output = self.model(**inputs, use_cache=False,
                    logits_to_keep=self.torch.tensor(logits_positions,device='cuda:0'))
                result = output.logits[0].float().cpu().numpy()
        except self.torch.OutOfMemoryError:
            oom = True
        if oom:
            raise ScoringFailure('oom') from None
        return result

    def close(self):
        self._inputs = self.model = self.processor = None
        self.torch.cuda.synchronize()
        self.torch.cuda.empty_cache()
