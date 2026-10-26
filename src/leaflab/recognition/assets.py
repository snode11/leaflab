"""Plain offline snapshot loader with retained byte pins, not fabricated cache receipts."""
import hashlib
from pathlib import Path

from experiments.leaf_reference.qwen_runtime import MODEL_REVISION,QwenRuntime

# Retained immutable Qwen revision files, shared with the admitted model routes.
PINS = {
    ".gitattributes": {
        "bytes": 1519,
        "sha256": "11ad7efa24975ee4b0c3c3a38ed18737f0658a5f75a0a96787b576a78a023361"
    },
    "README.md": {
        "bytes": 7133,
        "sha256": "a884e5e78f7d6f7bfe237f909dbc41a126542e259dc79d8ab33cc8980580ff79"
    },
    "chat_template.json": {
        "bytes": 5502,
        "sha256": "6f8a6a55027e3da5160105556cda5dd69f6423f1c32645f6730d32de7773d0c4"
    },
    "config.json": {
        "bytes": 1505,
        "sha256": "edac7703329133edfc53e46ac0081835144c99d7eebf28b71c732694d435224d"
    },
    "generation_config.json": {
        "bytes": 269,
        "sha256": "8469742d1fce0de951c8909b26a2c0c0d8490837ce476efb114da9e0cefc4d44"
    },
    "merges.txt": {
        "bytes": 1671839,
        "sha256": "599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3"
    },
    "model-00001-of-00002.safetensors": {
        "bytes": 4967229296,
        "sha256": "30a01a0556622645a3cce87b655bbbbbc1f170c196099f1b666c93202c3339a9"
    },
    "model-00002-of-00002.safetensors": {
        "bytes": 3908490048,
        "sha256": "046296a2a387efb43b0c997d5833c789604d168834f6e0d3064bf7bb13d002a6"
    },
    "model.safetensors.index.json": {
        "bytes": 64742,
        "sha256": "58a7841d7bff2548dd91577d216274a83cf1b500bc6a534b809d6c1b1707cf2b"
    },
    "preprocessor_config.json": {
        "bytes": 390,
        "sha256": "27225450ac9c6529872ee1924fcb0962ff5634834f817040f444118116f4e516"
    },
    "tokenizer.json": {
        "bytes": 7032403,
        "sha256": "a5d85b6dcc535e6b93115a9ef287e6132fdbf30270da6218194ba742261173c7"
    },
    "tokenizer_config.json": {
        "bytes": 10868,
        "sha256": "c2da771801886ad9ae98181793ffd3dfb7f1af30f6f7c6a4e15d7dbba52e2399"
    },
    "video_preprocessor_config.json": {
        "bytes": 385,
        "sha256": "7768af27c1fafa9cc9011c1dc20067e03f8915e03b63504550e11d5066986d13"
    },
    "vocab.json": {
        "bytes": 2776833,
        "sha256": "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"
    }
}


def verify_files(snapshot,pins):
    root=Path(snapshot)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir():
        raise ValueError('real absolute snapshot directory required')
    for name,pin in pins.items():
        p=Path(name);path=root/p
        if p.is_absolute() or '..' in p.parts or path.resolve()!=path or not path.is_file() or path.stat().st_size!=pin['bytes']:
            raise ValueError('snapshot file identity differs: '+name)
        hasher=hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda:stream.read(4*1024**2),b''):hasher.update(block)
        if hasher.hexdigest()!=pin['sha256']:
            raise ValueError('snapshot file checksum differs: '+name)


def optimize_patch_layout(model):
    """Avoid the cuDNN BF16 Conv3d slow path without changing the convolution.

    This follows NVIDIA Isaac-GR00T's Qwen3-VL channels_last_3d workaround;
    weights, dtype, parameter identities and model mathematics stay unchanged.
    """
    import torch
    try:
        projection = model.model.visual.patch_embed.proj
    except AttributeError as exc:
        raise ValueError('Qwen vision patch Conv3d required') from exc
    if not isinstance(projection, torch.nn.Conv3d):
        raise ValueError('Qwen vision patch Conv3d required')
    model._leaflab_patch_layout = 'channels_last_3d'
    if getattr(projection, '_leaflab_channels_last', False):
        return
    projection.to(memory_format=torch.channels_last_3d)

    def contiguous_input(module, args):
        return (args[0].contiguous(memory_format=torch.channels_last_3d), *args[1:])

    projection.register_forward_pre_hook(contiguous_input)
    projection._leaflab_channels_last = True


def optimize_patch_projection(model):
    """Compute each disjoint patch as the equivalent frozen matrix projection.

    cuDNN's contiguous BF16 Conv3d is pathologically slow on the admitted A100
    runtime. FP32 accumulation avoids the extra BF16 bias-rounding of the
    channels-last workaround. Input/weights/output retain their original dtype;
    parameters and checkpoint keys are unchanged. Kernel results are not claimed
    bit-identical; actual numerical comparisons are retained with the run.
    """
    import torch
    try:
        projection=model.model.visual.patch_embed.proj
    except AttributeError as exc:
        raise ValueError('Qwen vision patch Conv3d required') from exc
    if (not isinstance(projection,torch.nn.Conv3d) or projection.groups!=1
            or projection.kernel_size!=projection.stride or any(projection.padding)
            or projection.dilation!=(1,1,1) or any(p.requires_grad for p in projection.parameters())):
        raise ValueError('frozen disjoint patch projection required')
    if getattr(projection,'_leaflab_channels_last',False):
        raise ValueError('do not combine competing patch workarounds')
    if getattr(projection,'_leaflab_matrix_patch',False):return
    def forward(x):
        if x.ndim!=5 or tuple(x.shape[1:])!=tuple(projection.weight.shape[1:]):
            raise ValueError('one nonoverlapping patch per input row required')
        if x.is_cuda and torch.backends.cuda.matmul.allow_tf32:
            raise ValueError('full FP32 patch accumulation required; TF32 is not admitted')
        dtype=torch.float32 if x.dtype in (torch.bfloat16,torch.float16) else x.dtype
        bias=projection.bias.to(dtype) if projection.bias is not None else None
        result=torch.nn.functional.linear(x.flatten(1).to(dtype),projection.weight.flatten(1).to(dtype),bias)
        return result.to(x.dtype).reshape(x.shape[0],projection.out_channels,1,1,1)
    projection.forward=forward
    projection._leaflab_matrix_patch=True
    model._leaflab_patch_layout='linear_fp32_accumulation'


def load_runtime(snapshot):
    snapshot=Path(snapshot)
    if snapshot.name!=MODEL_REVISION:raise ValueError('pinned Qwen revision required')
    verify_files(snapshot,PINS)
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('CUDA BF16 required; no fallback')
    from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
    processor=AutoProcessor.from_pretrained(str(snapshot),local_files_only=True,use_fast=True)
    if not processor.tokenizer.is_fast:raise ValueError('fast tokenizer required')
    torch.manual_seed(20260921)
    model=Qwen3VLForConditionalGeneration.from_pretrained(str(snapshot),local_files_only=True,
        dtype=torch.bfloat16,attn_implementation='sdpa').to('cuda:0')
    resolved=getattr(model.config,'_commit_hash',None)
    if resolved is not None and resolved!=MODEL_REVISION:raise ValueError('loaded revision differs')
    model.requires_grad_(False);model.eval()
    optimize_patch_projection(model)
    return QwenRuntime(model,processor,device='cuda:0')

