"""Invented text only: parser behavior, never pixel truth or model outputs."""
import copy
import hashlib
import json

import pytest

from leaflab.assistant import visual_detail_contract as contract


FIELDS = dict(objects='A red cup.', appearance='A glossy surface.',
              layout='Left of the frame.', background='Not stated.')
RAW = json.dumps(FIELDS, ensure_ascii=False)


def parse(raw=RAW, **kwargs):
    return contract.parse_contract(raw, completion_reason=kwargs.get('reason', 'eos'),
                                   output_tokens=kwargs.get('tokens', 70))


def test_fields_order_sentinel_and_lengths():
    value = parse()
    assert value['contract_status'] == 'valid' and value['fields'] == FIELDS
    assert value['field_statuses']['background'] == 'unspecified'
    assert value['lengths']['raw_utf8_bytes'] == len(RAW.encode())
    assert parse(json.dumps(dict(reversed(list(FIELDS.items())))))['fields'] == FIELDS
    assert value['display_status'] == 'unverified_detail'


@pytest.mark.parametrize('reason,tokens,status', [
    ('eos',384,'truncated'), ('length',20,'truncated'),
    ('max_new_tokens',20,'truncated'), ('stop',20,'incomplete_generation')])
def test_termination_before_parsing(reason,tokens,status):
    value = parse('not JSON', reason=reason, tokens=tokens)
    assert value['contract_status'] == status
    assert value['fields'] is None and value['flags'] is None
    assert value['wording_status'] == 'not_run'


@pytest.mark.parametrize('raw,status', [
    ('```json\n'+RAW+'\n```','malformed_json'), (RAW+' {}','malformed_json'),
    ('\ufeff'+RAW,'malformed_json'), ('{','malformed_json'),
    ('{"x":NaN}','malformed_json'),
    ('{"objects":"A.","objects":"B.","appearance":"C.","layout":"D.","background":"E."}','duplicate_key'),
    ('{"objects":"A.","objects":"B."} tail','malformed_json'),
    ('[]','invalid_fields'), ('{}','invalid_fields'),
    (json.dumps(dict(FIELDS,extra='x')),'invalid_fields'),
    (json.dumps(dict(FIELDS,objects=[])),'invalid_fields'),
    (json.dumps(dict(FIELDS,objects=True)),'invalid_fields'),
    (json.dumps(dict(FIELDS,objects=None)),'invalid_fields'),
    (json.dumps(dict(FIELDS,objects='')),'invalid_value'),
    (json.dumps(dict(FIELDS,objects='  ')),'invalid_value'),
    (json.dumps(dict(FIELDS,objects='x\n')),'invalid_value'),
    (json.dumps(dict(FIELDS,objects='x\x7f')),'invalid_value'),
    (json.dumps(dict(FIELDS,objects='x\x85')),'invalid_value'),
    (json.dumps(dict(FIELDS,objects='\ud800')),'invalid_value'),
    (json.dumps(dict(FIELDS,objects='a'*257)),'value_length_exceeded'),
    (json.dumps(dict(FIELDS,objects='x '*33)),'value_length_exceeded'),
    (' '*4097,'raw_length_exceeded'), ('\ud800','invalid_encoding')])
def test_hard_failures_preserve_no_salvaged_fields(raw,status):
    value = parse(raw)
    assert value['contract_status'] == status
    assert value['fields'] is None and value['field_statuses'] is None
    assert value['flags'] is None and value['error_code'] == status


def test_bounds_total_unicode_and_exact_sentinel():
    fields = dict.fromkeys(FIELDS, 'x '*24)
    assert parse(json.dumps(fields))['contract_status'] == 'valid'
    fields['objects'] += 'x '
    assert parse(json.dumps(fields))['contract_status'] == 'value_length_exceeded'
    fields = dict(FIELDS, objects='é'*256)
    assert parse(json.dumps(fields,ensure_ascii=False))['contract_status'] == 'valid'
    fields['objects'] = '€'*171
    assert parse(json.dumps(fields,ensure_ascii=False))['contract_status'] == 'value_length_exceeded'
    fields = dict(FIELDS, background='not stated.')
    assert parse(json.dumps(fields))['field_statuses']['background'] == 'stated'
    padded = RAW + ' '*(4096-len(RAW.encode()))
    assert parse(padded)['contract_status'] == 'valid'


def test_wording_context_is_not_truth():
    fields = dict(objects='A label reads "healthy".', appearance='It looks brittle.',
                  layout='It may be caused by pressure; not disease.', background='Not stated.')
    value = contract.check_wording(fields)
    assert value['wording_status'] == 'matches_found'
    matches=value['flags']['matches'];cues=value['flags']['cues']
    assert {m['rule_id'] for m in matches} >= {'health_wording','tactile_wording','cause_wording','diagnosis_wording'}
    assert matches[0]['quoted_text_candidate'] is True
    assert matches[0]['quote_start'] == fields['objects'].index('"')
    for m in matches:
        assert fields[m['field']][m['start']:m['end']] == m['text']
        assert m['id'].startswith('m')
        assert all(any(c['id']==cid and c['field']==m['field'] for c in cues) for cid in m['context_cue_ids'])
    assert contract.check_wording(fields) == value


def test_no_substring_scope_upgrade_and_decoded_offsets():
    fields = dict(FIELDS, appearance='Appearance: glossy.', objects='é label reads "disease-free".')
    value=contract.check_wording(fields)
    assert len(value['flags']['matches']) == 2
    assert all(m['field']=='objects' for m in value['flags']['matches'])
    fields['objects']='Looks brittle. It may be a cup.'
    value=contract.check_wording(fields)
    match=value['flags']['matches'][0]
    assert all(c['text'].lower()!='may' for c in value['flags']['cues'] if c['id'] in match['context_cue_ids'])
    assert contract.check_wording(dict.fromkeys(FIELDS,'A purple object.'))['wording_status']=='no_matches_detected'


@pytest.mark.parametrize('text',['dry '*129,'may '*257+'brittle'])
def test_wording_overflow_is_not_clear(text):
    value=contract.check_wording(dict(FIELDS,appearance=text))
    assert value == dict(wording_status='limit_exceeded',flags=None)


@pytest.fixture
def authority():
    native=dict(model_id='Qwen/Qwen3-VL-4B-Instruct',
        model_revision='ebb281ec70b05090aa6165b016eac8ec08e71b17',device='mps',
        precision='float16',attention='eager',torch_version='2.11.0',transformers_version='4.57.6',
        input_tokens=300,output_tokens=70,max_pixels=200704,max_input_tokens=1536,
        max_new_tokens=384,prompt_sha256='4'*64,do_sample=False,num_beams=1,
        weights_sha256={'model-00001-of-00002.safetensors':'30a01a0556622645a3cce87b655bbbbbc1f170c196099f1b666c93202c3339a9',
                        'model-00002-of-00002.safetensors':'046296a2a387efb43b0c997d5833c789604d168834f6e0d3064bf7bb13d002a6'},
        description_policy_id='visual_detail_json_v1',producer_sha256='3'*64,
        base_producer_sha256='5962075c0f277af4e44d7bcdb867b6a6733d42c7d62f5f54b54362250f5ace20')
    command='visual_detail_contract_20261002_candidate_c01'
    slot=dict(slot=2,case_id='c01',condition_id='visual_detail_json_v1',planned_command_id=command,max_new_tokens=384)
    item='3d107e7f636bcad6d06ea4e21b2d5957';image='19b4612394db43d9a0862de724f99cabeda49743688447a75ad1ad870f90425b'
    result=dict(schema_version=1,kind='describe',input_sha256=image,text=RAW,identity=native,
                completion_reason='eos',elapsed_seconds=3.0,limitations=['Unverified.'])
    job=dict(id='a'*32,command_id=command,kind='describe',status='completed',request={'item_id':item},
             done=1,total=1,phase='finished',result=result,error=None,created_at='x',updated_at='x')
    manifest=dict(run_id='visual_detail_contract_20261002',policy_id='visual_detail_json_v1',
        source_sha256s={'src/leaflab/assistant/visual_detail.py':'3'*64,
                       'src/leaflab/assistant/understand.py':native['base_producer_sha256']},
        native_profiles={'visual_detail_json_v1':{k:v for k,v in native.items() if k not in ('input_tokens','output_tokens')}},
        candidate={'prompt_sha256':'4'*64},slots=[slot],
        cases=[dict(case_id='c01',item_id=item,input_sha256=image)])
    return job,slot,manifest


def sidecar(authority):
    job,slot,manifest=authority
    return contract.build_sidecar(job=job,slot=slot,manifest=manifest,
                                 result_record_sha256='5'*64,manifest_sha256='6'*64)


def test_closed_sidecar_and_deterministic_validation(authority):
    value=sidecar(authority)
    assert len(value)==17 and len(value['source'])==15
    assert len(value['source']['native_identity'])==19
    assert value['visual_verification_status']=='not_assessed'
    assert value['source']['raw_text_sha256']==hashlib.sha256(RAW.encode()).hexdigest()
    job,slot,manifest=authority
    contract.validate_sidecar(value,job=job,slot=slot,manifest=manifest,
                              result_record_sha256='5'*64,manifest_sha256='6'*64)
    value['fields']['objects']='Different.'
    with pytest.raises(contract.ContractError):
        contract.validate_sidecar(value,job=job,slot=slot,manifest=manifest,
                                  result_record_sha256='5'*64,manifest_sha256='6'*64)


@pytest.mark.parametrize('field,value',[('output_tokens',True),('max_new_tokens',128),
    ('torch_version','wrong'),('model_revision','0'*40),('producer_sha256','0'*64),
    ('weights_sha256',{}),('extra','x')])
def test_native_mismatch_refuses_before_derivation(authority,field,value):
    job,slot,manifest=copy.deepcopy(authority)
    job['result']['identity'][field]=value
    with pytest.raises(contract.ContractError) as error:sidecar((job,slot,manifest))
    assert error.value.__cause__ is None


def test_external_subclass_no_coercion(authority):
    class Text(str):pass
    job,slot,manifest=copy.deepcopy(authority)
    job['result']['identity']['torch_version']=Text('2.11.0')
    with pytest.raises(contract.ContractError):sidecar((job,slot,manifest))


@pytest.mark.parametrize('space',['\u00a0','\u2003','\u202f'])
def test_unicode_phrase_whitespace_and_ascii_literal_boundaries(space):
    value=contract.check_wording(dict(FIELDS,objects='caused'+space+'by pressure.'))
    assert [m['text'] for m in value['flags']['matches']]==['caused'+space+'by']


@pytest.mark.parametrize('change',['phase','created','updated','slot_case','producer','prompt','blank'])
def test_closed_completed_source_primitives(authority,change):
    job,slot,manifest=copy.deepcopy(authority)
    if change=='phase':job['phase']='describing'
    if change=='created':job['created_at']=''
    if change=='updated':job['updated_at']=''
    if change=='slot_case':slot['slot']=3;manifest['slots']=[slot]
    if change in ('producer','prompt'):
        field='producer_sha256' if change=='producer' else 'prompt_sha256'
        job['result']['identity'][field]='junk'
        manifest['native_profiles']['visual_detail_json_v1'][field]='junk'
        if change=='producer':manifest['source_sha256s']['src/leaflab/assistant/visual_detail.py']='junk'
        else:manifest['candidate']['prompt_sha256']='junk'
    if change=='blank':job['result']['text']=' '
    with pytest.raises(contract.ContractError):sidecar((job,slot,manifest))


@pytest.mark.parametrize('reason,tokens',[('other',1),('eos',True),('eos',0),('eos',385)])
def test_invalid_termination_authority(reason,tokens):
    with pytest.raises(contract.ContractError):parse(reason=reason,tokens=tokens)


@pytest.mark.parametrize('rule,terms',list(contract.RULES.items()))
def test_all_frozen_triggers(rule,terms):
    for term in terms:
        value=contract.check_wording(dict(FIELDS,objects=term))
        assert any(m['rule_id']==rule and m['text']==term for m in value['flags']['matches'])
