"""Pure, label-blind selection from authenticated metadata, never pixels."""
import hashlib
from pathlib import PurePosixPath

from .image_audit_contract import canonical_bytes, require, sha, identifier

POLICY_ID = 'image-audit-panel-v1'
ROW_KEYS = {'item_id','original_sha256','group_id','source_image_id','source_record_ref',
            'original_relative_path','collection_id','split','eligibility'}


def relative_path(value):
    require(type(value) is str and bool(value) and '\\' not in value)
    path = PurePosixPath(value)
    require(not path.is_absolute() and '..' not in path.parts and str(path)==value
            and not any(ord(x)<32 or 127<=ord(x)<=159 or 0xD800<=ord(x)<=0xDFFF for x in value))
    return value


def _text(value):
    require(type(value) is str and 0<len(value)<=512 and not any(
        ord(x)<32 or 127<=ord(x)<=159 or 0xD800<=ord(x)<=0xDFFF for x in value))


def freeze_panel(*, membership, authority_records, exclusions, exposure_limits):
    require(type(membership) is list and bool(membership) and len(membership)<=580)
    require(type(authority_records) is list and bool(authority_records))
    authorities = {}
    for row in authority_records:
        require(type(row) is dict and set(row)=={'path','sha256','function','read_status'})
        relative_path(row['path']); sha(row['sha256']); _text(row['function'])
        require(row['read_status']=='authenticated' and row['path'] not in authorities)
        authorities[row['path']] = row
    source = [r for r in authority_records if r['function']=='source']
    mapping = [r for r in authority_records if r['function']=='membership']
    require(len(source)==len(mapping)==1)
    require(type(exposure_limits) is list and bool(exposure_limits))
    for limit in exposure_limits: _text(limit)
    item_ids, image_ids, groups = set(), set(), set()
    for row in membership:
        require(type(row) is dict and set(row)==ROW_KEYS)
        identifier(row['item_id']); sha(row['original_sha256'])
        for key in ('group_id','source_image_id','source_record_ref'): _text(row[key])
        relative_path(row['original_relative_path'])
        require(row['collection_id']=='source' and row['split']=='train' and row['eligibility']=='leaf')
        require(row['item_id'] not in item_ids and row['source_image_id'] not in image_ids)
        item_ids.add(row['item_id']); image_ids.add(row['source_image_id']); groups.add(row['group_id'])
    require(type(exclusions) is list)
    excluded = set()
    for row in exclusions:
        require(type(row) is dict and set(row)=={'group_id','reasons','evidence_refs'})
        _text(row['group_id'])
        require(row['group_id'] not in excluded and type(row['reasons']) is list and bool(row['reasons'])
                and type(row['evidence_refs']) is list and bool(row['evidence_refs']))
        for reason in row['reasons']: _text(reason)
        require(all(type(ref) is str and ref in authorities for ref in row['evidence_refs']))
        # Closed historical groups remain documentary exclusions, not invented members.
        require(row['group_id'] in groups or
                'historically_rejected_group_no_current_member' in row['reasons'])
        excluded.add(row['group_id'])
    representatives = {}
    for row in membership:
        group = row['group_id']
        if group in excluded: continue
        key = (row['original_sha256'], row['item_id'])
        if group not in representatives or key < representatives[group][0]:
            representatives[group] = (key, row)
    def order_digest(group):
        return hashlib.sha256(('image-audit-panel-v1\n'+group).encode('utf-8')).hexdigest()
    order = sorted(representatives, key=lambda g:(order_digest(g), g))
    require(len(order)>=6, 'invalid_request')
    cases = []
    for n, group in enumerate(order[:6], 1):
        row = representatives[group][1]
        case = {k:row[k] for k in ('item_id','group_id','original_sha256','source_image_id',
                                   'source_record_ref','original_relative_path')}
        cases.append(dict(case, case_id=f'a{n:02d}', representative_rule='lexicographic_sha_item_id',
                          order_digest=order_digest(group)))
    return dict(schema_version=1, policy_id=POLICY_ID,
        authority_records=sorted(authority_records, key=lambda r:r['path']),
        membership_binding=dict(source_path=source[0]['path'], source_sha256=source[0]['sha256'],
            membership_path=mapping[0]['path'], membership_sha256=mapping[0]['sha256'],
            source_count=len(membership), excluded_validation_count=138, excluded_comparison_count=940),
        exclusions=sorted(exclusions, key=lambda r:r['group_id']), exposure_limits=list(exposure_limits),
        selected_cases=cases)


def validate_panel(panel, *, membership):
    require(type(panel) is dict and all(k in panel for k in ('authority_records','exclusions','exposure_limits')))
    expected = freeze_panel(membership=membership, authority_records=panel['authority_records'],
                           exclusions=panel['exclusions'], exposure_limits=panel['exposure_limits'])
    require(canonical_bytes(panel)==canonical_bytes(expected))
    return expected
