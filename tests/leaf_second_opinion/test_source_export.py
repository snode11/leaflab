import io
from pathlib import Path
import pytest
from test_source_campaign import authority_files


def test_completed_export_has_read_only_independent_transfer_context(tmp_path):
    from experiments.leaf_second_opinion import source_export as module
    from experiments.leaf_second_opinion.contracts import canonical_bytes,sha
    receipt,_=export_fixture(tmp_path)
    before={p.relative_to(tmp_path):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    now=[20000.0]  # Beyond the original study interval; transfer is not computation.
    context=module.open_read_only_export_context(tmp_path,sha(canonical_bytes(receipt)),
                                                transfer_seconds=60,clock=lambda:now[0])
    assert not any(hasattr(context,n) for n in ('reserve_fit','write_publication','rpc','validate_collection'))
    export=module.build_selected_export(tmp_path,receipt,context=context)
    sink=io.BytesIO(); result=module.write_export_stream(export,sink,context=context)
    assert module.verify_export_stream(io.BytesIO(sink.getvalue()),result['export_sha256'])['computation_status']=='partial'
    assert before=={p.relative_to(tmp_path):p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    now[0]=20061.0
    with pytest.raises(ValueError,match='deadline'):
        module.write_export_stream(export,io.BytesIO(),context=context)


@pytest.mark.parametrize('seconds',[0,-1,float('inf'),float('nan'),True,14401])
def test_read_only_export_rejects_invalid_transfer_bound(tmp_path,seconds):
    from experiments.leaf_second_opinion import source_export as module
    receipt,_=export_fixture(tmp_path)
    with pytest.raises(ValueError):
        module.open_read_only_export_context(tmp_path,'a'*64,transfer_seconds=seconds)


def test_read_only_export_anchor_and_candidate_changes_refuse(tmp_path):
    from experiments.leaf_second_opinion import source_export as module
    from experiments.leaf_second_opinion.contracts import canonical_bytes,sha
    receipt,_=export_fixture(tmp_path)
    with pytest.raises(ValueError,match='anchor'):
        module.open_read_only_export_context(tmp_path,'a'*64,transfer_seconds=60)
    context=module.open_read_only_export_context(tmp_path,sha(canonical_bytes(receipt)),transfer_seconds=60)
    changed=dict(receipt,computation_status='complete')
    (tmp_path/'campaign.json').write_bytes(canonical_bytes(changed))
    with pytest.raises(ValueError,match='anchor'):
        module.build_selected_export(tmp_path,changed,context=context)


def export_fixture(root,*,complete=False):
    from experiments.leaf_second_opinion.contracts import canonical_bytes,sha
    manifest={'run_id':'12345678-1234-4234-8234-123456789abc'}
    manifest_raw=canonical_bytes(manifest)
    approval={'manifest_sha256':sha(manifest_raw)}
    identity=dict(run_id=sha(manifest_raw),run_uuid=manifest['run_id'],admission_sha256='b'*64,
                  manifest_sha256=sha(manifest_raw),approval_sha256=sha(canonical_bytes(approval)),package_sha256='e'*64)
    analysis=dict(identity=identity,phase='analysis_complete',writer_confirmed=False,synthetic=False,
                  outputs={},collection_sha256='f'*64)
    collection=dict(admission_sha256='b'*64,event_count=0,event_tail=None,output_sha256s={})
    files={'run-manifest.json':manifest_raw,'approval.json':canonical_bytes(approval),
           'authority.json':canonical_bytes({'identity':identity}),
           'analysis/manifest.json':canonical_bytes(analysis),'collection/collection.json':canonical_bytes(collection)}
    inventory=b''.join(canonical_bytes(dict(path=p,size=len(raw),sha256=sha(raw))) for p,raw in sorted(files.items()))
    candidate=dict(schema_version=1,run_id=identity['run_id'],identity=identity,computation_status='complete' if complete else 'partial',
        writer_completion_confirmed=False,collection_sha256='f'*64,
        analysis_manifest_sha256=sha(files['analysis/manifest.json']),members_sha256=sha(inventory),member_count=len(files))
    files['campaign-members.jsonl']=inventory; files['campaign.json']=canonical_bytes(candidate)
    for name,raw in files.items():
        path=root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(raw)
    class Context:
        output_root=root
        def check_budget(self,incoming_bytes=0): pass
    context=Context(); context.identity=identity
    return candidate,context


def test_empty_complete_claim_is_not_semantic_verification(tmp_path):
    from experiments.leaf_second_opinion.source_export import build_selected_export,write_export_stream,verify_export_stream
    candidate,context=export_fixture(tmp_path,complete=True)
    export=build_selected_export(tmp_path,candidate,context=context)
    stream=io.BytesIO(); result=write_export_stream(export,stream,context=context)
    with pytest.raises(ValueError,match='complete'):
        verify_export_stream(io.BytesIO(stream.getvalue()),result['export_sha256'])


def test_actual_spawned_campaign_export_semantics(authority_files,monkeypatch):
    from test_source_campaign import test_generated_full_campaign_real_supervisor_writer_and_analysis as run_generated
    from experiments.leaf_second_opinion.source_export import (open_read_only_export_context,
        build_selected_export,write_export_stream,verify_export_stream)
    from experiments.leaf_second_opinion.contracts import canonical_bytes,decode_json,sha
    run_generated(authority_files,monkeypatch)
    root=Path(authority_files[4]['output_root'])
    def transfer():
        context=open_read_only_export_context(root,sha((root/'campaign.json').read_bytes()),transfer_seconds=600)
        selected=build_selected_export(root,context.receipt,context=context)
        sink=io.BytesIO(); result=write_export_stream(selected,sink,context=context)
        return sink.getvalue(),result['export_sha256']
    raw,pin=transfer()
    import builtins
    original_import=builtins.__import__
    def no_optional(name,*args,**kwargs):
        assert name.split('.')[0] not in ('sklearn','torch','transformers','numpy','scipy')
        return original_import(name,*args,**kwargs)
    with monkeypatch.context() as guard:
        guard.setattr(builtins,'__import__',no_optional)
        result=verify_export_stream(io.BytesIO(raw),pin)
    assert result['computation_status']=='complete' and result['writer_confirmed'] is False
    # Re-anchor the envelope after a control forgery: semantics must still refuse.
    controls=sorted((root/'control').glob('*.json'))
    path=next(p for p in controls if decode_json(p.read_bytes())['kind']=='finish_fit')
    original_control=path.read_bytes()
    value=decode_json(original_control); value['value']['record_digest']='0'*64
    path.write_bytes(canonical_bytes(value))
    inventory=[decode_json(line) for line in (root/'campaign-members.jsonl').read_bytes().splitlines()]
    for member in inventory:
        if member['path']==path.relative_to(root).as_posix():
            member.update(size=path.stat().st_size,sha256=sha(path.read_bytes()))
    inventory_raw=b''.join(canonical_bytes(row) for row in inventory)
    (root/'campaign-members.jsonl').write_bytes(inventory_raw)
    candidate=decode_json((root/'campaign.json').read_bytes()); candidate['members_sha256']=sha(inventory_raw)
    (root/'campaign.json').write_bytes(canonical_bytes(candidate))
    raw,pin=transfer()
    with pytest.raises(ValueError,match='fit'):
        verify_export_stream(io.BytesIO(raw),pin)
    # A changed projection with a freshly coherent outer inventory still differs
    # from the exact journal result. This must not be treated as completeness.
    path.write_bytes(original_control)
    projection=root/'collection/attempts.jsonl'
    lines=projection.read_bytes().splitlines(keepends=True)
    row=decode_json(lines[0]); row['predicted_label']='forged'; lines[0]=canonical_bytes(row)
    projection.write_bytes(b''.join(lines))
    collection_path=root/'collection/collection.json'
    collection=decode_json(collection_path.read_bytes())
    collection['output_sha256s']['attempts.jsonl']=sha(projection.read_bytes())
    collection_path.write_bytes(canonical_bytes(collection))
    for member in inventory:
        if member['path'] in (path.relative_to(root).as_posix(),'collection/attempts.jsonl','collection/collection.json'):
            payload=(root/member['path']).read_bytes()
            member.update(size=len(payload),sha256=sha(payload))
    inventory_raw=b''.join(canonical_bytes(row) for row in inventory)
    (root/'campaign-members.jsonl').write_bytes(inventory_raw)
    candidate['members_sha256']=sha(inventory_raw)
    (root/'campaign.json').write_bytes(canonical_bytes(candidate))
    raw,pin=transfer()
    with pytest.raises(ValueError,match='projection'):
        verify_export_stream(io.BytesIO(raw),pin)


def test_export_stream_bounded_roundtrip_and_tamper(tmp_path):
    from experiments.leaf_second_opinion.source_export import build_selected_export,write_export_stream,verify_export_stream
    from experiments.leaf_second_opinion.contracts import canonical_bytes,sha
    receipt,context=export_fixture(tmp_path)
    export=build_selected_export(tmp_path,receipt,context=context)
    sink=io.BytesIO(); result=write_export_stream(export,sink,context=context)
    class Bounded(io.BytesIO):
        def read(self,n=-1):
            assert 0<=n<=65536
            return super().read(n)
    verified=verify_export_stream(Bounded(sink.getvalue()),result['export_sha256'])
    assert verified['verified'] and not verified['writer_confirmed']
    assert verified['member_count']==7
    with pytest.raises(ValueError): verify_export_stream(Bounded(sink.getvalue()),'0'*64)
    with pytest.raises(ValueError): verify_export_stream(Bounded(sink.getvalue()[:-1]),result['export_sha256'])
    changed=bytearray(sink.getvalue()); pos=changed.index(b'analysis_complete'); changed[pos]=ord('X')
    with pytest.raises(ValueError): verify_export_stream(Bounded(changed),result['export_sha256'])


@pytest.mark.parametrize('name',['../x','/x','models/model.bin','analysis/../x','analysis/x\n.json'])
def test_closed_names(name):
    from experiments.leaf_second_opinion.source_export import ExportMember
    with pytest.raises(ValueError): ExportMember(name,1,'a'*64)


def test_reader_counts_tar_headers_padding_and_tail(tmp_path,monkeypatch):
    from experiments.leaf_second_opinion import source_export as module
    receipt,context=export_fixture(tmp_path)
    selected=module.build_selected_export(tmp_path,receipt,context=context)
    sink=io.BytesIO(); result=module.write_export_stream(selected,sink,context=context)
    monkeypatch.setattr(module,'CAP',len(sink.getvalue())-1)
    with pytest.raises(ValueError,match='stream cap'):
        module.verify_export_stream(io.BytesIO(sink.getvalue()),result['export_sha256'])


def test_export_rejects_symlink_before_read(tmp_path):
    from experiments.leaf_second_opinion.source_export import SelectedExport,ExportMember,write_export_stream
    (tmp_path/'analysis').mkdir(); (tmp_path/'analysis/manifest.json').symlink_to(tmp_path/'secret')
    (tmp_path/'secret').write_text('do not read')
    export=SelectedExport(tmp_path,(ExportMember('analysis/manifest.json',11,'a'*64),),{},'a'*64)
    class Context:
        def check_budget(self,incoming_bytes=0): pass
    with pytest.raises(ValueError): write_export_stream(export,io.BytesIO(),context=Context())


def test_closed_inventory_refuses_candidate_conflict_and_extra_stream(tmp_path):
    from experiments.leaf_second_opinion.source_export import build_selected_export,write_export_stream,verify_export_stream
    receipt,context=export_fixture(tmp_path)
    with pytest.raises(ValueError): build_selected_export(tmp_path,dict(receipt,member_count=99),context=context)
    export=build_selected_export(tmp_path,receipt,context=context)
    stream=io.BytesIO(); result=write_export_stream(export,stream,context=context)
    with pytest.raises(ValueError): verify_export_stream(io.BytesIO(stream.getvalue()+b'extra'),result['export_sha256'])
