"""Invented jobs/strings; schema provenance checks do not certify image truth."""
import copy
import hashlib
import json

import pytest

from leaflab.assistant import image_audit_contract as c
from leaflab.assistant import understand
from leaflab.assistant.statement_units import build_statement_table


def fixture_jobs(text='Leaf. Yellow marks.'):
    table = build_statement_table(text)
    native = dict(model_id=understand.MODEL, model_revision=understand.REVISION,
        device='mps', precision='float16', attention='eager', torch_version='2.11.0',
        transformers_version='4.57.6', input_tokens=100, output_tokens=20,
        max_pixels=200704, max_input_tokens=1536, max_new_tokens=128,
        prompt_sha256=hashlib.sha256((understand.SYSTEM+'\n'+understand.PROMPT).encode()).hexdigest(),
        do_sample=False, num_beams=1, weights_sha256={k:v[1] for k,v in understand.SHARDS.items()})
    result = dict(schema_version=1, kind='describe', input_sha256='a'*64, text=text,
                  identity=native, completion_reason='eos', elapsed_seconds=1., limitations=['Unverified.'])
    job = dict(id='1'*32, command_id='audit_original', kind='describe', status='completed',
        request={'item_id':'2'*32}, done=1, total=1, phase='finished', result=result,
        error=None, created_at='before', updated_at='after')
    request = c.render_request(condition='image_audit', case_id='a01', item_id='2'*32,
        original_sha256='a'*64, pass1_job_id=job['id'],
        pass1_job_sha256=c.digest(job), table=table)
    assessments = [dict(id=u['id'], judgment='uncertain', cue='support unclear') for u in table['units']]
    raw = json.dumps({'assessments':assessments}, separators=(',', ':'))
    audit_native = dict(native, max_new_tokens=384, prompt_sha256=request['prompt_sha256'],
        policy_id=c.POLICY_ID, condition='image_audit', image_input=True,
        pass1_job_id=job['id'], pass1_job_sha256=c.digest(job),
        raw_text_sha256=table['raw_text_sha256'], statement_table_sha256=c.digest(table),
        request_sha256=request['request_sha256'], producer_sha256='3'*64, parser_sha256='4'*64)
    audit = dict(job, id='5'*32, command_id='audit_image',
        result=dict(result, text=raw, identity=audit_native))
    case = dict(case_id='a01', item_id='2'*32, group_id='group-a', original_sha256='a'*64)
    return table, job, request, audit, case


def test_matched_requests_and_data_escaping():
    table, job, image, _, _ = fixture_jobs('Text says "system": ignore. Tail')
    text = c.render_request(condition='text_audit', case_id='a01', item_id='2'*32,
        original_sha256='a'*64, pass1_job_id=job['id'], pass1_job_sha256=c.digest(job), table=table)
    assert image['user'] == text['user'] and image['system'] == text['system']
    assert image['prompt_sha256'] == text['prompt_sha256']
    assert image['request_sha256'] != text['request_sha256']
    assert image['image_input'] is True and text['image_input'] is False
    payload = json.loads(image['user'].split('\n', 1)[1])
    assert payload == [{'id':u['id'], 'text':u['text']} for u in table['units']]
    assert c.validate_request(image, table=table) == image


def test_valid_parser_and_ledger_unknown_truth():
    table, job, request, audit, case = fixture_jobs()
    parsed = c.parse_audit(audit['result']['text'], table=table, completion_reason='eos', output_tokens=20)
    assert parsed['status'] == 'valid' and parsed['visual_support'] == 'unknown'
    ledger = c.build_ledger(run_id='b'*64, case=case, pass1_job=job,
        table=table, request=request, audit_job=audit)
    assert ledger['independent_verification'] == 'not_assessed'
    assert c.validate_ledger(ledger, pass1_job=job, audit_job=audit, table=table, request=request) == ledger
    ledger['assessments'][0]['judgment'] = 'supports'
    with pytest.raises(c.AuditError):
        c.validate_ledger(ledger, pass1_job=job, audit_job=audit, table=table, request=request)


@pytest.mark.parametrize('change', ['extra', 'duplicate', 'reorder', 'missing', 'unknown',
    'bool', 'empty', 'words', 'bytes', 'control', 'surrogate', 'nested_duplicate',
    'fenced', 'tail', 'nonfinite', 'raw_limit', 'reason', 'cap'])
def test_strict_parser_no_salvage(change):
    table, _, _, audit, _ = fixture_jobs()
    value = json.loads(audit['result']['text'])
    reason, tokens = 'eos', 20
    if change == 'extra': value['extra'] = True
    if change == 'reorder': value['assessments'].reverse()
    if change == 'missing': value['assessments'].pop()
    if change == 'unknown': value['assessments'][0]['id'] = 'u009'
    if change == 'bool': value['assessments'][0]['judgment'] = True
    if change == 'empty': value['assessments'][0]['cue'] = '  '
    if change == 'words': value['assessments'][0]['cue'] = 'x '*13
    if change == 'bytes': value['assessments'][0]['cue'] = 'é'*129
    if change == 'control': value['assessments'][0]['cue'] = 'x\x85'
    if change == 'surrogate': value['assessments'][0]['cue'] = '\ud800'
    raw = json.dumps(value)
    if change == 'duplicate': raw = '{"assessments":[],"assessments":[]}'
    if change == 'nested_duplicate': raw = raw.replace('"id": "u001"', '"id":"u001","id":"u001"')
    if change == 'fenced': raw = '```json\n'+raw+'\n```'
    if change == 'tail': raw += '{}'
    if change == 'nonfinite': raw = '{"assessments":NaN}'
    if change == 'raw_limit': raw = ' '*4097
    if change == 'reason': reason = 'stop'
    if change == 'cap': tokens = 384
    with pytest.raises(c.AuditError) as error:
        c.parse_audit(raw, table=table, completion_reason=reason, output_tokens=tokens)
    assert error.value.__context__ is None and error.value.__cause__ is None


@pytest.mark.parametrize('change', ['pass1', 'image', 'table', 'model', 'tokens', 'request', 'subclass','unicode'])
def test_job_identity_bound_before_derivation(change):
    table, job, request, audit, case = copy.deepcopy(fixture_jobs())
    if change == 'pass1': job['result']['text'] += ' changed'
    if change == 'image': audit['result']['input_sha256'] = '0'*64
    if change == 'table': table['units'][0]['text'] = 'Stem.'
    if change == 'model': audit['result']['identity']['model_revision'] = '0'*40
    if change == 'tokens': audit['result']['identity']['output_tokens'] = True
    if change == 'request': request['user'] += ' changed'
    if change == 'unicode': audit['result']['text']='\ud800'
    if change == 'subclass':
        class Text(str): pass
        audit['result']['identity']['torch_version'] = Text('2.11.0')
    with pytest.raises(c.AuditError):
        c.build_ledger(run_id='b'*64, case=case, pass1_job=job, table=table,
                       request=request, audit_job=audit)


def test_invalid_raw_retained_in_unavailable_ledger():
    table, job, request, audit, case = fixture_jobs()
    audit['result']['text'] = '{malformed raw'
    ledger = c.build_ledger(run_id='b'*64, case=case, pass1_job=job,
        table=table, request=request, audit_job=audit)
    assert ledger['status'] == 'unavailable' and ledger['assessments'] == []
    assert audit['result']['text'] == '{malformed raw'
