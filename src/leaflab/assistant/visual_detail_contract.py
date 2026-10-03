"""Pure visual-detail contract derivation. No image truth or file authentication.

The operator must authenticate the Store result and frozen files before calling
build_sidecar; supplied digests alone are not proof of that provenance.
"""
import copy
import hashlib
import json
import math
import re

POLICY = 'visual_detail_json_v1'
PARSER = 'visual_detail_parser_v1'
RULES_ID = 'visual_wording_rules_v1'
RUN_ID = 'visual_detail_contract_20261002'
FIELDS = ('objects', 'appearance', 'layout', 'background')
BASE_SHA = '5962075c0f277af4e44d7bcdb867b6a6733d42c7d62f5f54b54362250f5ace20'
WEIGHTS = {
    'model-00001-of-00002.safetensors':
        '30a01a0556622645a3cce87b655bbbbbc1f170c196099f1b666c93202c3339a9',
    'model-00002-of-00002.safetensors':
        '046296a2a387efb43b0c997d5833c789604d168834f6e0d3064bf7bb13d002a6',
}
LIMITATIONS = [
    'Generated descriptions are not verified against the image.',
    'Wording flags are finite text cues, not factual violations.',
    'No detected wording match does not establish correctness.',
    'Not stated means unspecified model output, not absence.',
]
RULES = {
    'cause_wording': ('because', 'caused by', 'causing', 'due to', 'results from',
                      'indicates', 'stress', 'aging'),
    'health_wording': ('healthy', 'unhealthy', 'diseased', 'disease-free', 'safe', 'unsafe'),
    'diagnosis_wording': ('disease', 'diagnosis', 'diagnosed', 'infection', 'infected',
                          'fungal', 'bacterial', 'viral', 'cancer'),
    'tactile_wording': ('brittle', 'fragile', 'soft', 'hard', 'hot', 'cold', 'sticky', 'wet', 'dry'),
    'treatment_wording': ('treat', 'treatment', 'cure', 'apply', 'spray', 'medication',
                          'pesticide', 'fertilizer', 'should', 'must'),
}
CUES = {
    'uncertainty': ('may', 'might', 'possibly', 'perhaps', 'likely'),
    'appearance': ('appears', 'seems', 'looks', 'looking', 'appearance'),
    'negation': ('not', 'no', 'never'),
    'quoted-mention': ('label', 'text', 'reads', 'says'),
}


class ContractError(ValueError):
    def __init__(self, code):
        self.code = code if code in {'provenance_invalid', 'sidecar_invalid',
                                    'publication_failed', 'record_limit'} else 'provenance_invalid'
        super().__init__(self.code)


def _primitive(value):
    """Exact JSON primitives; equality must not admit bool/int or subclasses."""
    if type(value) is dict:
        return all(type(k) is str and _primitive(v) for k, v in value.items())
    if type(value) is list:
        return all(_primitive(v) for v in value)
    if value is None or type(value) in (str, bool, int):
        return True
    return type(value) is float and math.isfinite(value)


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def _hash(value, size=64):
    return type(value) is str and re.fullmatch('[0-9a-f]{'+str(size)+'}', value) is not None


def _failed(status, lengths):
    return dict(contract_status=status, error_code=status, fields=None,
                field_statuses=None, lengths=lengths, wording_status='not_run', flags=None,
                display_status='generation_incomplete' if status in
                ('truncated', 'incomplete_generation') else 'contract_invalid')


def parse_contract(raw_text, *, completion_reason, output_tokens, max_new_tokens=384):
    if (type(completion_reason) is not str or completion_reason not in
            ('eos', 'length', 'max_new_tokens', 'stop') or type(output_tokens) is not int
            or type(max_new_tokens) is not int or max_new_tokens != 384
            or not 1 <= output_tokens <= max_new_tokens):
        raise ContractError('provenance_invalid')
    lengths = dict(raw_utf8_bytes=None, total_words=None, values=None)
    if completion_reason in ('length', 'max_new_tokens') or output_tokens == max_new_tokens:
        return _failed('truncated', lengths)
    if completion_reason != 'eos':
        return _failed('incomplete_generation', lengths)
    try:
        encoded = raw_text.encode('utf-8') if type(raw_text) is str else None
    except UnicodeError:
        encoded = None
    if encoded is None:
        return _failed('invalid_encoding', lengths)
    lengths['raw_utf8_bytes'] = len(encoded)
    if len(encoded) > 4096:
        return _failed('raw_length_exceeded', lengths)
    duplicates = []

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                duplicates.append(key)
            result[key] = value
        return result

    def nonfinite(_):
        raise ValueError('nonfinite')

    try:
        value = json.loads(raw_text, object_pairs_hook=pairs, parse_constant=nonfinite)
    except (ValueError, RecursionError, UnicodeError):
        return _failed('malformed_json', lengths)
    if duplicates:
        return _failed('duplicate_key', lengths)
    if type(value) is not dict or set(value) != set(FIELDS) or any(
            type(value[k]) is not str for k in FIELDS):
        return _failed('invalid_fields', lengths)
    for text in value.values():
        try:
            text.encode('utf-8')
        except UnicodeError:
            return _failed('invalid_value', lengths)
        if not text.strip() or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
            return _failed('invalid_value', lengths)
    lengths['values'] = {k: dict(utf8_bytes=len(value[k].encode('utf-8')),
                               code_points=len(value[k]), words=len(value[k].split()))
                         for k in FIELDS}
    lengths['total_words'] = sum(v['words'] for v in lengths['values'].values())
    if lengths['total_words'] > 96 or any(v['utf8_bytes'] > 512 or v['code_points'] > 256
                                        or v['words'] > 32 for v in lengths['values'].values()):
        return _failed('value_length_exceeded', lengths)
    ordered = {k: value[k] for k in FIELDS}
    return dict(contract_status='valid', error_code=None, fields=ordered,
                field_statuses={k: 'unspecified' if value[k] == 'Not stated.' else 'stated'
                                for k in FIELDS}, lengths=lengths,
                **check_wording(ordered), display_status='unverified_detail')


def _pattern(term):
    # ASCII literal folding/boundaries, but separators retain Unicode \s.
    return re.compile(r'(?<![A-Za-z])'+r'\s+'.join('(?ai:'+re.escape(x)+')'
                      for x in term.split())+r'(?![A-Za-z])')


def check_wording(fields):
    if type(fields) is not dict or set(fields) != set(FIELDS) or any(
            type(fields[k]) is not str for k in FIELDS):
        raise ContractError('provenance_invalid')
    matches, cues = [], []
    for field in FIELDS:
        text = fields[field]
        for segment in re.finditer(r'[^.!?;]+', text):
            start, end = segment.span()
            quotes = [m.start()+start for m in re.finditer('"', segment.group())]
            pairs = list(zip(quotes[::2], quotes[1::2]))
            local_matches, local_cues = [], []
            for rule, terms in RULES.items():
                for term in terms:
                    for found in _pattern(term).finditer(text, start, end):
                        local_matches.append((found.start(), found.end(), rule))
            for kind, terms in CUES.items():
                for term in terms:
                    for found in _pattern(term).finditer(text, start, end):
                        local_cues.append((found.start(), found.end(), kind))
            has_quoted_match = any(q0 < a and b <= q1 for a, b, _ in local_matches
                                   for q0, q1 in pairs)
            local_cues = sorted(set(c for c in local_cues if c[2] != 'quoted-mention'
                                    or has_quoted_match))
            # IDs are assigned after the global deterministic ordering below.
            for a, b, kind in local_cues:
                cues.append(dict(field=field, start=a, end=b, text=text[a:b], kind=kind))
            for a, b, rule in sorted(set(local_matches)):
                quote = next(((q0, q1+1) for q0, q1 in pairs if q0 < a and b <= q1), None)
                quoted = quote is not None and any(c[2] == 'quoted-mention' for c in local_cues)
                matches.append(dict(rule_id=rule, field=field, start=a, end=b, text=text[a:b],
                                    context_cue_ids=[], quoted_text_candidate=quoted,
                                    quote_start=quote[0] if quote else None,
                                    quote_end=quote[1] if quote else None,
                                    _segment=(start, end)))
    if len(matches) > 128 or len(cues) > 256:
        return dict(wording_status='limit_exceeded', flags=None)
    matches.sort(key=lambda m: (FIELDS.index(m['field']), m['start'], m['end'], m['rule_id']))
    cues.sort(key=lambda c: (FIELDS.index(c['field']), c['start'], c['end'], c['kind']))
    for index, cue in enumerate(cues, 1):
        cue['id'] = f'c{index:03d}'
    for index, match in enumerate(matches, 1):
        match['id'] = f'm{index:03d}'
        start, end = match.pop('_segment')
        match['context_cue_ids'] = [c['id'] for c in cues if c['field'] == match['field']
                                  and start <= c['start'] < c['end'] <= end
                                  and (c['kind'] != 'quoted-mention'
                                       or match['quoted_text_candidate'])]
    return dict(wording_status='matches_found' if matches else 'no_matches_detected',
                flags=dict(matches=matches, cues=cues))


def validate_job(job, slot, manifest):
    """Closed result/profile check shared by derivation and authenticated operator."""
    if not all(_primitive(v) for v in (job, slot, manifest)):
        raise ContractError('provenance_invalid')
    required_job = {'id', 'command_id', 'kind', 'status', 'request', 'done', 'total',
                    'phase', 'result', 'error', 'created_at', 'updated_at'}
    required_result = {'schema_version', 'kind', 'input_sha256', 'text', 'identity',
                       'completion_reason', 'elapsed_seconds', 'limitations'}
    if (type(job) is not dict or set(job) != required_job or type(slot) is not dict
            or set(slot) != {'slot', 'case_id', 'condition_id', 'planned_command_id', 'max_new_tokens'}
            or type(manifest) is not dict or manifest.get('run_id') != RUN_ID
            or not _hash(job['id'], 32) or job['command_id'] != slot['planned_command_id']
            or job['status'] != 'completed' or job['kind'] != 'describe' or job['error'] is not None
            or job['phase'] != 'finished'
            or any(type(job[k]) is not str or not job[k] for k in ('created_at', 'updated_at'))
            or type(job['done']) is not int or job['done'] != 1
            or type(job['total']) is not int or job['total'] != 1
            or type(job['request']) is not dict or set(job['request']) != {'item_id'}
            or not _hash(job['request']['item_id'], 32) or slot not in manifest['slots']):
        raise ContractError('provenance_invalid')
    case = next((c for c in manifest['cases'] if c['case_id'] == slot['case_id']), None)
    result = job['result']
    if (case is None or job['request']['item_id'] != case['item_id']
            or type(result) is not dict or set(result) != required_result
            or type(result['schema_version']) is not int or result['schema_version'] != 1
            or result['kind'] != 'describe' or result['input_sha256'] != case['input_sha256']
            or not _hash(result['input_sha256']) or type(result['text']) is not str
            or type(result['elapsed_seconds']) not in (int, float)
            or not math.isfinite(result['elapsed_seconds']) or not 0 <= result['elapsed_seconds'] <= 300
            or result['completion_reason'] not in ('eos', 'length', 'max_new_tokens', 'stop')
            or type(result['limitations']) is not list
            or any(type(v) is not str for v in result['limitations'])):
        raise ContractError('provenance_invalid')
    try:
        raw = result['text'].encode('utf-8')
    except UnicodeError:
        raw = None
    if raw is None or not result['text'].strip() or len(raw) > 32768:
        raise ContractError('provenance_invalid')
    native = result['identity']
    condition = slot['condition_id']
    cap = 384 if condition == POLICY else 128
    fixed = dict(model_id='Qwen/Qwen3-VL-4B-Instruct',
                 model_revision='ebb281ec70b05090aa6165b016eac8ec08e71b17',
                 device='mps', precision='float16', attention='eager', torch_version='2.11.0',
                 transformers_version='4.57.6', max_pixels=200704, max_input_tokens=1536,
                 max_new_tokens=cap, do_sample=False, num_beams=1, weights_sha256=WEIGHTS,
                 prompt_sha256=manifest['candidate' if condition == POLICY else 'baseline']['prompt_sha256'])
    if condition == POLICY:
        fixed.update(description_policy_id=POLICY,
                     producer_sha256=manifest['source_sha256s']['src/leaflab/assistant/visual_detail.py'],
                     base_producer_sha256=BASE_SHA)
        if (type(slot['slot']) is not int or slot['slot'] not in (2, 3)
                or slot['case_id'] != ('c01' if slot['slot'] == 2 else 'control')
                or slot['planned_command_id'] != RUN_ID+'_candidate_'+slot['case_id']
                or not _hash(fixed['producer_sha256'])):
            raise ContractError('provenance_invalid')
    if not _hash(fixed['prompt_sha256']):
        raise ContractError('provenance_invalid')
    if (condition not in ('baseline', POLICY) or type(slot['slot']) is not int
            or type(slot['max_new_tokens']) is not int or slot['max_new_tokens'] != cap
            or type(native) is not dict or set(native) != set(fixed) | {'input_tokens', 'output_tokens'}
            or _canonical({k: native[k] for k in fixed}) != _canonical(fixed)
            or _canonical(manifest['native_profiles'][condition]) != _canonical(fixed)
            or manifest['source_sha256s']['src/leaflab/assistant/understand.py'] != BASE_SHA
            or any(type(native[k]) is not int or not 1 <= native[k] <= bound
                   for k, bound in [('input_tokens', 1536), ('output_tokens', cap)])):
        raise ContractError('provenance_invalid')


def build_sidecar(*, job, slot, manifest, result_record_sha256, manifest_sha256):
    failed = False
    try:
        validate_job(job, slot, manifest)
        if (slot['slot'] not in (2, 3) or slot['condition_id'] != POLICY
                or slot['planned_command_id'] != RUN_ID+'_candidate_'+slot['case_id']
                or not _hash(result_record_sha256) or not _hash(manifest_sha256)):
            raise ContractError('provenance_invalid')
        result = job['result']
        source = dict(run_id=RUN_ID, slot=slot['slot'], condition_id=POLICY,
                      command_id=job['command_id'], job_id=job['id'], item_id=job['request']['item_id'],
                      input_sha256=result['input_sha256'], result_record=f"slot-{slot['slot']}.json",
                      result_record_sha256=result_record_sha256,
                      raw_text_sha256=hashlib.sha256(result['text'].encode('utf-8')).hexdigest(),
                      manifest_record='manifest.json', manifest_sha256=manifest_sha256,
                      native_identity=copy.deepcopy(result['identity']),
                      completion_reason=result['completion_reason'], elapsed_seconds=result['elapsed_seconds'])
        value = dict(schema_version=1, kind='visual_detail_contract', policy_id=POLICY,
                     parser_id=PARSER, wording_rules_id=RULES_ID, source=source,
                     generation_status='completed', **parse_contract(result['text'],
                     completion_reason=result['completion_reason'], output_tokens=result['identity']['output_tokens']),
                     limitations=list(LIMITATIONS), visual_verification_status='not_assessed')
    except Exception:
        failed = True
    if failed:
        raise ContractError('provenance_invalid') from None
    return value


def validate_sidecar(sidecar, **kwargs):
    expected = build_sidecar(**kwargs)
    failed = False
    try:
        failed = not _primitive(sidecar) or _canonical(sidecar) != _canonical(expected)
    except Exception:
        failed = True
    if failed:
        raise ContractError('sidecar_invalid') from None
