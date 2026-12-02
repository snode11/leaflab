import hashlib
import json

REVISION = "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b"


def snapshot(root):
    path = root / REVISION
    path.mkdir()
    raw = json.dumps(dict(model_type="qwen3_vl", text_config=dict(hidden_size=4096,
                        num_hidden_layers=36))).encode()
    (path / "config.json").write_bytes(raw)
    receipt = path / ".cache/huggingface/download/config.json.metadata"
    receipt.parent.mkdir(parents=True)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    receipt.write_text(f"{REVISION}\n{blob}\n1700000000.0\n")
    return path
