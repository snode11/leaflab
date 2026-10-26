"""Fixed layer2+3 PatchCore arithmetic; genuine Torch functions, lazy imports.

Algorithm attribution: accepted plan's pinned amazon-science PatchCore source.
"""
from dataclasses import replace
import importlib
from leaflab.reliability.contracts import ReliabilityError
from .native_assets import external,LoadedBackbone,PreparedRGB,observed_version


def _runtime():
    return external('native embedding unavailable',lambda:(importlib.import_module('torch'),
                    importlib.import_module('torch.nn.functional')))


def _check_maps(low,high,torch):
    valid=external('native embedding unavailable',lambda:
        torch.is_tensor(low) and torch.is_tensor(high)
        and len(low.shape)==4 and low.shape[0]>0
        and tuple(low.shape)==(low.shape[0],512,28,28) and tuple(high.shape)==(low.shape[0],1024,14,14)
        and low.dtype==torch.float32 and high.dtype==torch.float32
        and low.device.type=='cpu' and high.device.type=='cpu'
        and bool(torch.isfinite(low).all().item()) and bool(torch.isfinite(high).all().item()))
    if not valid:raise ReliabilityError('fixed finite CPU layer maps required')


def aggregate_maps(layer2,layer3):
    torch,F=_runtime();_check_maps(layer2,layer3,torch)
    def calculate():
        batch=layer2.shape[0]
        def patches(feature):
            b,c,h,w=feature.shape
            return F.unfold(feature,3,padding=1,stride=1).transpose(1,2).reshape(b,h,w,c,3,3)
        low=patches(layer2)
        high=patches(layer3).permute(0,3,4,5,1,2)
        aligned=F.interpolate(high.reshape(-1,1,14,14),size=(28,28),mode='bilinear',align_corners=False)
        high=aligned.reshape(batch,1024,3,3,28,28).permute(0,4,5,1,2,3)
        mapped=[F.adaptive_avg_pool1d(v.reshape(batch*784,1,v.shape[3]*9),1024).squeeze(1)
                for v in (low,high)]
        return F.adaptive_avg_pool1d(torch.stack(mapped,1).reshape(batch*784,1,2048),1024).squeeze(1)
    result=external('native embedding unavailable',calculate)
    valid=external('native embedding unavailable',lambda:
        tuple(result.shape)==(layer2.shape[0]*784,1024) and result.dtype==torch.float32
        and bool(torch.isfinite(result).all().item()))
    if not valid:raise ReliabilityError('invalid aggregated descriptors')
    return result


def embed_rgb(backbone,pixels):
    if type(backbone) is not LoadedBackbone or type(pixels) is not PreparedRGB:
        raise ReliabilityError('loaded backbone and admitted RGB required')
    replace(backbone);pixels=replace(pixels)
    if pixels.authority_record_id!=backbone.authority_record_id:
        raise ReliabilityError('RGB/backbone authority mismatch')
    torch,_=_runtime()
    backbone.runtime_binding.require(torch_version=observed_version(torch))
    def execute():
        model=backbone.model
        model.eval()
        with torch.no_grad():
            x=torch.from_numpy(pixels.rgb.copy()).permute(2,0,1).unsqueeze(0).float()/255
            x=(x-x.new_tensor([.485,.456,.406]).view(1,3,1,1))/x.new_tensor([.229,.224,.225]).view(1,3,1,1)
            x=model.maxpool(model.relu(model.bn1(model.conv1(x))))
            x=model.layer1(x)
            low=model.layer2(x)
            high=model.layer3(low)
            return aggregate_maps(low,high).detach().cpu().numpy()
    result=external('native embedding unavailable',execute)
    import numpy as np
    if type(result) is not np.ndarray or result.shape!=(784,1024) or result.dtype!=np.float32 or not np.isfinite(result).all():
        raise ReliabilityError('invalid actual embedding output')
    return np.ascontiguousarray(result).copy()
