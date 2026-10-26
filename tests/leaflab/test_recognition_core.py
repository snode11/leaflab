"""Generated images/tensors only; no real assets or model execution."""
import copy
import importlib.util
import pytest


def modules():
    assert importlib.util.find_spec('leaflab.recognition'), 'Automatic recognizer is missing'
    from leaflab.recognition import data, geometry, model
    return data, geometry, model


def documents():
    rows=[]; native=[]
    for i,label in enumerate(('early_blight','late_blight','leaf_mold')):
        for split in ('train','validation'):
            name=f'{split}-{i}'
            rows.append(dict(image_id=name,dataset_id='plantseg',split=split,label_id=label,
                group_id=name,eligibility='leaf',image_path=name+'.jpg',image_sha256=str(2*i+1+(split=='validation'))*64))
            native.append(dict(rows[-1],mask_path=name+'.png',mask_sha256='a'*64,
                source_revision='generated',release_license='generated'))
    return dict(synthetic=True,items=rows),dict(records=native)


def test_manifest_keeps_original_masks_train_only_and_audit_separate():
    d,_,_=modules();source,native=documents();m=d.build_manifest(source,native)
    assert m['kind']=='generated' and len(m['items'])==6
    assert len(d.fit_rows(m,masked=True))==3
    assert {r['role'] for r in m['items']}=={'fit','audit'}
    assert all(r['mask'] is None for r in m['items'] if r['role']=='audit')
    assert all(r['image']['root']=='native' for r in m['items'])
    assert all(r['role']=='fit' for r in d.fit_rows(m))


@pytest.mark.parametrize('bad',['split','label','duplicate','group','mask','traversal'])
def test_manifest_refuses_ambiguous_or_leaking_inputs(bad):
    d,_,_=modules();source,native=documents()
    if bad=='split':native['records'][0]['split']='test'
    if bad=='label':native['records'][0]['label_id']='leaf_mold'
    if bad=='duplicate':source['items'].append(copy.deepcopy(source['items'][0]))
    if bad=='group':source['items'][1]['group_id']=source['items'][0]['group_id']
    if bad=='mask':native['records'][0].pop('mask_path')
    if bad=='traversal':native['records'][0]['image_path']='../secret'
    with pytest.raises(ValueError):d.build_manifest(source,native)


def test_letterbox_and_grid_crops_preserve_geometry():
    _,g,_=modules();from PIL import Image
    im=Image.new('RGB',(120,60),'green');boxed,rect=g.letterbox(im,384)
    assert boxed.size==(384,384) and rect==(0,96,384,288)
    mask=Image.new('L',im.size,255)
    cells=g.mask_grid(mask,im.size)
    assert len(cells)==12 and sum(sum(r) for r in cells)==72
    scores=[[0.0]*12 for _ in range(12)]
    for y in range(3,7):
        for x in range(0,4):scores[y][x]=1
    boxes=g.select_regions(scores,im.size)
    assert len(boxes)==2 and boxes==g.select_regions(scores,im.size)
    for x0,y0,x1,y1 in boxes:assert 0<=x0<x1<=120 and 0<=y0<y1<=60
    assert g.iou(boxes[0],boxes[1])<=.25
    assert g.select_regions(scores,im.size,mode='random',seed=3)==g.select_regions(scores,im.size,mode='random',seed=3)


def test_bad_heatmap_and_mask_geometry_refused():
    _,g,_=modules();from PIL import Image
    with pytest.raises(ValueError):g.select_regions([[float('nan')]*12]*12,(20,20))
    with pytest.raises(ValueError):g.mask_grid(Image.new('L',(10,10)),(20,20))


def test_spatial_adapter_changes_only_selected_visual_tokens_and_base_is_frozen():
    _,_,m=modules();import torch
    base=torch.nn.Linear(4,3,bias=True);layer=m.GatedLoRA(base,rank=2,alpha=2)
    with torch.no_grad():layer.a.fill_(1);layer.b.fill_(1)
    x=torch.ones(1,4,4);gate=torch.tensor([[0.,.25,1.,0.]])
    layer.set_gate(gate);actual=layer(x);expected=base(x)
    assert torch.equal(actual[:,[0,3]],expected[:,[0,3]])
    assert torch.allclose(actual[:,2]-expected[:,2],4*(actual[:,1]-expected[:,1]))
    actual.sum().backward()
    assert base.weight.grad is None and layer.a.grad is not None and layer.b.grad is not None
    layer.set_gate(torch.zeros(1,1));assert torch.equal(layer(x[:,:1]),base(x[:,:1]))
    layer.clear_gate()
    with pytest.raises(ValueError):layer(x)


def test_gate_contract_rejects_wrong_length_and_nonfinite():
    _,_,m=modules();import torch
    layer=m.GatedLoRA(torch.nn.Linear(2,2),rank=1)
    with pytest.raises(ValueError):layer.set_gate(torch.tensor([[float('nan')]]))
    layer.set_gate(torch.ones(1,3))
    with pytest.raises(ValueError):layer(torch.ones(1,2,2))


def test_scorer_is_trainable_and_loss_decreases_on_generated_pixels():
    _,_,m=modules();import torch
    torch.manual_seed(3);torch.set_num_threads(1)
    net=m.RegionScorer();x=torch.rand(2,3,48,48);target=torch.zeros(2,12,12)
    target[:,3:9,3:9]=1
    opt=torch.optim.Adam(net.parameters(),lr=.01)
    first=m.scorer_loss(net(x),target).item()
    for _ in range(12):
        opt.zero_grad();loss=m.scorer_loss(net(x),target);loss.backward();opt.step()
    assert m.scorer_loss(net(x),target).item()<first
    assert net(x).shape==(2,12,12)


def test_token_weights_have_no_label_mask_or_text_dependency():
    _,_,m=modules();import torch
    ids=torch.tensor([[8,99,99,7,8]]);scores=torch.tensor([.2,.8])
    assert torch.equal(m.token_gate(ids,99,scores,'visual_lora'),torch.tensor([[0.,1.,1.,0.,0.]]))
    assert torch.allclose(m.token_gate(ids,99,scores,'region_lora'),torch.tensor([[0.,.4,.85,0.,0.]]))
    assert torch.equal(m.token_gate(ids,99,scores,'whole_lora'),torch.ones_like(ids,dtype=torch.float))
    with pytest.raises(ValueError):m.token_gate(ids,99,scores[:1],'region_lora')
