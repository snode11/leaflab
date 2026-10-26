"""Generated annotation lineage and human-review boundary checks."""
import copy
import hashlib
import importlib.util

from PIL import Image
import pytest
from leaflab.storage.errors import StorageError


def annotations():
    assert importlib.util.find_spec('leaflab.audit.annotations'), 'annotation connection missing'
    from leaflab.audit import annotations as a
    return a


def inputs(tmp_path):
    from test_evidence_audit import fixture
    m=fixture(tmp_path)
    source=dict(synthetic=True,items=[]);inventory=dict(records=[])
    for i,item in enumerate(m['items']):
        source['items'].append(dict(image_id=item['id'],dataset_id='plantseg',group_id=item['group_id'],
            split='validation',label_id=item['label'],image_path=item['image']['path'],image_sha256='f'*64))
        inventory['records'].append(dict(image_id=item['id'],dataset_id='plantseg',split='validation',
            label_id=item['label'],image_path=item['image']['path'],image_sha256=item['image']['sha256'],
            mask_path=item['disease_mask']['path'],mask_sha256=item['disease_mask']['sha256'],
            source_revision='generated',release_license='generated'))
    return m,source,inventory


def test_queue_uses_native_mask_geometry_not_prepared_jpeg(tmp_path):
    a=annotations();m,source,inventory=inputs(tmp_path)
    queue=a.review_queue(source,inventory)
    assert queue['status']=='awaiting_human_mask_review'
    assert len(queue['items'])==2 and queue['kind']=='generated'
    row=queue['items'][0]
    assert row['image']==m['items'][0]['image']
    assert row['prepared_image_sha256']=='f'*64
    assert row['group_id']=='group0' and row['original_split']=='validation'
    assert row['annotation']['reviewed'] is False and row['leaf_polygons']==[]
    assert row['disease_mask']['sha256']==m['items'][0]['disease_mask']['sha256']


@pytest.mark.parametrize('mutation',['test','label','duplicate'])
def test_conflicting_native_joins_are_rejected(tmp_path,mutation):
    a=annotations();m,source,inventory=inputs(tmp_path)
    if mutation=='test':inventory['records'][0]['split']='test'
    if mutation=='label':inventory['records'][0]['label_id']='leaf_mold'
    if mutation=='duplicate':inventory['records'].append(dict(inventory['records'][0]))
    with pytest.raises(ValueError):a.review_queue(source,inventory)


def decisions(queue):
    return dict(queue_sha256=__import__('leaflab.audit.protocol',fromlist=['digest']).digest(queue),
        reviewer='Actual generated fixture reviewer',reviewer_type='human',items=[dict(id=r['id'],
            decision='accept',leaf_polygons=[[[1,1],[4,1],[4,4],[1,4]]],
            disease_reviewed=True,uncertainty='Generated fixture only') for r in queue['items']])


def test_reviewed_polygon_inputs_feed_existing_audit_preparation(tmp_path):
    a=annotations();m,source,inventory=inputs(tmp_path/'inputs');q=a.review_queue(source,inventory)
    result=a.reviewed_inputs(q,decisions(q),tmp_path/'inputs',tmp_path/'reviewed',m['conditions'])
    from leaflab.audit.workflow import prepare
    b=prepare(result,tmp_path/'reviewed',tmp_path/'bundle')
    assert b['items'][0]['mask_pixels']==dict(leaf=16,disease=2,control=2)
    assert b['items'][0]['annotation']['reviewer']=='Actual generated fixture reviewer'
    assert (tmp_path/'reviewed/review.json').is_file()
    assert (tmp_path/'reviewed/manifest.json').is_file()


@pytest.mark.parametrize('mutation',['machine','unreviewed','outside','missing','changed','test'])
def test_review_cannot_be_faked_or_geometry_silently_changed(tmp_path,mutation):
    a=annotations();m,source,inventory=inputs(tmp_path/'inputs');q=a.review_queue(source,inventory);d=decisions(q)
    if mutation=='machine':d['reviewer_type']='automated'
    if mutation=='unreviewed':d['items'][0]['disease_reviewed']=False
    if mutation=='outside':d['items'][0]['leaf_polygons']=[[[0,0],[1,0],[1,1],[0,1]]]
    if mutation=='missing':d['items'].pop()
    if mutation=='changed':(tmp_path/'inputs/leaf0.png').write_bytes(b'changed')
    if mutation=='test':q['items'][0]['original_split']='test'
    with pytest.raises((ValueError,StorageError)):
        a.reviewed_inputs(q,d,tmp_path/'inputs',tmp_path/'reviewed',m['conditions'])


def test_review_packet_embeds_only_pinned_existing_bytes_without_decoding(tmp_path,monkeypatch):
    a=annotations();m,source,inventory=inputs(tmp_path/'inputs');q=a.review_queue(source,inventory)
    monkeypatch.setattr(Image,'open',lambda *args,**kwargs:pytest.fail('Packet must not decode real images'))
    html=a.review_packet(q,tmp_path/'inputs')
    assert 'data:image/png;base64,' in html
    assert 'No inference or GPU' in html
    assert 'reviewer_type' in html and 'human' in html
    assert 'leaf_polygons' in html and 'awaiting_human_mask_review' in html
    assert '<script src="http' not in html


def test_cli_exposes_annotation_and_native_commands(capsys):
    from experiments.leaf_evidence_audit.__main__ import main
    import sys
    old=sys.argv
    try:
        sys.argv=['audit','--help']
        with pytest.raises(SystemExit):main()
    finally:sys.argv=old
    help_text=capsys.readouterr().out
    assert 'review-queue' in help_text and 'reviewed-inputs' in help_text and 'run' in help_text


def test_demo_exposes_verified_review_download_not_fake_results(tmp_path):
    a=annotations();m,source,inventory=inputs(tmp_path/'inputs');q=a.review_queue(source,inventory)
    from leaflab.audit import saved
    folder=tmp_path/saved.BASE/'real_inputs_20261013';folder.mkdir(parents=True)
    assert saved.read_report(tmp_path)['status']=='not_run'
    raw=a.review_packet(q,tmp_path/'inputs').encode();(folder/'review.html').write_bytes(raw)
    from leaflab.audit.workflow import write
    write(folder/'review.html.receipt.json',dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        items=2,queue_sha256=__import__('leaflab.audit.protocol',fromlist=['digest']).digest(q)))
    write(folder/'queue.json',q)
    assert saved.read_report(tmp_path)['review']['items']==2
    assert saved.read_review(tmp_path)==raw
    (folder/'review.html').write_bytes(b'corrupt')
    with pytest.raises(StorageError):saved.read_review(tmp_path)


def test_review_download_is_authenticated_attachment_and_has_no_write_route(tmp_path,monkeypatch):
    from test_app_server import running,request,login
    from leaflab.audit import saved
    monkeypatch.setattr(saved,'read_review',lambda root:b'generated review document')
    with running(tmp_path) as (server,store):
        assert request(server,'/api/audit/review-page')[0]==401
        cookie=login(server)
        status,headers,raw=request(server,'/api/audit/review-page',cookie=cookie)
        assert status==200 and raw==b'generated review document'
        assert 'attachment' in headers['Content-Disposition']
        assert request(server,'/api/audit/review-page','POST',{},cookie=cookie)[0]==405
        assert request(server,'/api/audit/review-page?path=/private',cookie=cookie)[0]==400


def test_real_masks_are_not_decoded_on_mac(monkeypatch,tmp_path):
    a=annotations();m,source,inventory=inputs(tmp_path/'inputs');q=a.review_queue(source,inventory)
    q['kind']='development';d=decisions(q);monkeypatch.setattr(a.sys,'platform','darwin')
    with pytest.raises(ValueError,match='remote'):
        a.reviewed_inputs(q,d,tmp_path/'inputs',tmp_path/'reviewed',m['conditions'])
