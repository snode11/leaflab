import builtins

import pytest

from experiments.leaf_second_opinion.__main__ import main
from experiments.leaf_second_opinion.native import NativeExecutionBlocked, collect_native


def test_native_unconditionally_blocked(tmp_path, monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in ("torch", "transformers", "peft", "numpy")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    with pytest.raises(NativeExecutionBlocked):
        collect_native(output=tmp_path/"never")
    assert main(["collect", "--output", str(tmp_path/"never")]) == 3
    assert not (tmp_path/"never").exists()


def test_help_and_check_no_native(metadata, capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help"])
    assert caught.value.code == 0
    assert main(["check", "--source", str(metadata["source"]), "--compact-receipts",
        *map(str,metadata["compact_receipts"]), "--dino-receipts",
        *map(str,metadata["dino_receipts"])]) == 0
    assert '"native_execution": "blocked"' in capsys.readouterr().out
