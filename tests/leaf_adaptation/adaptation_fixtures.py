"""Tiny generated network with author DINO parameter naming, not pretrained data."""
import hashlib
import json
import torch
from torch import nn


class Scale(nn.Module):
    def __init__(self, d):
        super().__init__(); self.gamma = nn.Parameter(torch.ones(d))


class Block(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.norm1 = nn.LayerNorm(d, eps=1e-6)
        self.attn = nn.Module(); self.attn.qkv = nn.Linear(d, 3*d); self.attn.proj = nn.Linear(d,d)
        self.ls1 = Scale(d); self.norm2 = nn.LayerNorm(d, eps=1e-6)
        self.mlp = nn.Module(); self.mlp.fc1 = nn.Linear(d,4*d); self.mlp.fc2 = nn.Linear(4*d,d)
        self.ls2 = Scale(d)

    def forward(self, x):
        q = self.attn.qkv(self.norm1(x)).reshape(len(x),3,-1).mean(1)
        x = x + self.attn.proj(q)*self.ls1.gamma
        return x + self.mlp.fc2(torch.nn.functional.gelu(self.mlp.fc1(self.norm2(x))))*self.ls2.gamma


class TinyEncoder(nn.Module):
    def __init__(self):
        super().__init__(); d=4
        self.embed_dim=d; self.n_blocks=12; self.num_register_tokens=0; self.chunked_blocks=False
        self.patch_embed=nn.Module(); self.patch_embed.proj=nn.Conv2d(3,d,14,14)
        self.cls_token=nn.Parameter(torch.zeros(1,1,d))
        self.pos_embed=nn.Parameter(torch.zeros(1,1370,d))
        self.mask_token=nn.Parameter(torch.zeros(1,d))
        self.blocks=nn.ModuleList([Block(d) for _ in range(12)])
        self.norm=nn.LayerNorm(d,eps=1e-6)

    def forward_features(self, image):
        x=self.patch_embed.proj(image).mean((2,3))
        for b in self.blocks: x=b(x)
        x=self.norm(x).repeat(1,96)
        return dict(x_norm_clstoken=x,x_norm_patchtokens=x[:,None].expand(-1,400,-1))


def encoder():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(912); return TinyEncoder().float()


def generated_authority(tmp_path):
    from PIL import Image
    records=[]; images=tmp_path/'images'; images.mkdir()
    for fold in range(3):
        for source in ('plantvillage','plantseg'):
            for label in ('early_blight','late_blight','leaf_mold'):
                uid=f'{source}-{label}-{fold}'
                p=images/(uid+'.png')
                # Distinct byte identities across every declared group/fold.
                Image.new('RGB',(16+len(records),18),(10+len(records)*7,40,120)).save(p)
                records.append(dict(image_id=uid,dataset_id=source,label_id=label,group_id=uid,
                    image_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),image_path=p.name,
                    eligibility='leaf',split='train',fold=fold))
    assignments={r['image_id']:r['fold'] for r in records}
    canonical=lambda x: hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    authority=dict(schema_version=1,synthetic=True,labels=['early_blight','late_blight','leaf_mold'],
        records=records,source_manifest_sha256='a'*64,fold_map_sha256=canonical(assignments))
    admission=tmp_path/'admission.json'; admission.write_text('{"synthetic_fixture":true}')
    return authority,admission,images
