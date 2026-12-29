"""Exercise the evidence CLI with independent code and paper repositories."""
import os
from pathlib import Path
import subprocess
import sys
import venv
from zipfile import ZipFile

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "tools/make_evidence_package.py"
SOURCE = Path("paper/ijcai2027/evidence")
OUT = Path("dist/evidence.zip")


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)


def commit(repo):
    git(repo, "add", "-f", ".")
    git(repo, "commit", "-qm", "fixture")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    code, paper = tmp_path / "code", tmp_path / "paper-repo"
    for root, identity in [(code, "Quartz"), (paper, "Topaz")]:
        root.mkdir()
        git(root, "init", "-q")
        git(root, "config", "user.name", identity + " Writer")
        git(root, "config", "user.email", identity + "@example.test")
        (root / "README.md").write_text("Outside the archive")
    source = paper / SOURCE
    source.mkdir(parents=True)
    (source / "inputs").mkdir()
    (source / "inputs/data.json").write_bytes(b'{"value": 42}\n')
    (source / "rows.csv").write_bytes(b"a,b\r\n1,2\r\n")
    (source / "README.md").write_text("Anonymous evidence\n")
    (code / "paper").symlink_to(paper / "paper", target_is_directory=True)
    commit(code)
    commit(paper)
    return code


def run(repo, *args, status=0, python=sys.executable):
    result = subprocess.run([python, SCRIPT, *args], cwd=repo,
                            text=True, capture_output=True)
    assert result.returncode == status, (result.stdout, result.stderr)
    return result.stdout + result.stderr


def test_exact_members_and_reproducible_bytes(repo):
    source = repo / SOURCE
    (source / "not-tracked.csv").write_text("secret@example.test")
    (source.parent / "draft.tex").write_text("draft")
    git(source.parent, "add", "draft.tex")
    assert "0 findings" in run(repo)
    first = (repo / OUT).read_bytes()
    with ZipFile(repo / OUT) as bundle:
        names = ["README.md", "inputs/data.json", "rows.csv"]
        assert bundle.namelist() == ["evidence/" + name for name in names]
        for name in names:
            assert bundle.read("evidence/" + name) == (source / name).read_bytes()
    os.utime(source / "rows.csv", (1, 1))
    run(repo)
    assert (repo / OUT).read_bytes() == first
    assert not (repo / OUT).with_name("manifest.txt").exists()


def test_dirty_index_worktree_and_deletion(repo):
    source = repo / SOURCE
    (source / "rows.csv").write_text("staged")
    git(source, "add", "rows.csv")
    (source / "rows.csv").write_text("working")
    (source / "README.md").write_text("edited")
    (source / "inputs/data.json").unlink()
    git(source, "add", "-u", "inputs")
    log = run(repo, status=1)
    assert all(name in log for name in ("rows.csv", "README.md", "inputs/data.json", "--allow-dirty"))
    assert not (repo / OUT).exists()
    run(repo, "--allow-dirty")
    with ZipFile(repo / OUT) as bundle:
        assert bundle.read("evidence/rows.csv") == b"working"
        assert bundle.read("evidence/README.md") == b"edited"
        assert "evidence/inputs/data.json" not in bundle.namelist()


def test_anonymity_in_paths_and_text_blocks_replacement(repo):
    source = repo / SOURCE
    run(repo)
    original = (repo / OUT).read_bytes()
    (source / "by_QUARTZ.csv").write_text("ok\n")
    (source / "中文.md").write_text("ok\n")
    samples = [
        ("from_topaz", "identity-term"), ("person@example.test", "email"),
        ("https://gitlab.com/group/project", "code-host"), ("/home/user/file", "absolute-path"),
        ("/custom/location/file", "absolute-path"), (r"C:\folder\file", "absolute-path"),
        (r"\\host\share\file", "server-path"), ("worker:/project/f", "server-path"),
        ("/mnt/share/file", "server-path"), ("outputs/ravd/run", "internal-path"),
        ("中文", "CJK"),
    ]
    (source / "README.md").write_text("\n".join(text for text, _ in samples))
    commit(source)
    log = run(repo, "--allow-dirty", status=1)
    assert "by_QUARTZ.csv:0:identity-term" in log
    assert "中文.md:0:CJK" in log
    for line, (_, category) in enumerate(samples, 1):
        assert f"evidence/README.md:{line}:{category}" in log
    assert (repo / OUT).read_bytes() == original


def test_refuse_tracked_symlink(repo):
    source = repo / SOURCE
    (source / "outside").symlink_to("../../README.md")
    commit(source)
    assert "regular file" in run(repo, status=1)
    assert not (repo / OUT).exists()


def test_verify_separate_copies_and_aggregate_failure(repo, monkeypatch):
    source = repo / SOURCE
    monkeypatch.setenv("PYTHONPATH", str(repo))
    monkeypatch.setenv("TMPDIR", str(repo))
    monkeypatch.setenv("PRIVATE_VAR", "secret")
    (repo / "external.py").write_text("raise AssertionError")
    env = repo.parent / "venv"
    venv.EnvBuilder(with_pip=False).create(env)
    python = env / "bin/python"
    site = next((env / "lib").glob("python*/site-packages"))
    (site / "editable.pth").write_text(str(repo) + "\n")
    (source / "README.md").write_text(
        "~~~sh\npython3 demo.py --all\npython3 demo.py --check\n"
        "python3 fail.py --check\npython3 demo.py --check\n~~~\n")
    (source / "demo.py").write_text(
        "import importlib.util, os, pathlib\n"
        "assert not {'PYTHONPATH', 'PRIVATE_VAR'} & os.environ.keys()\n"
        "assert importlib.util.find_spec('external') is None\n"
        "assert not any((p / '.git').exists() for p in pathlib.Path.cwd().parents)\n"
        "pathlib.Path('unique').touch(exist_ok=False)\n")
    (source / "fail.py").write_text("raise SystemExit(7)\n")
    commit(source)
    log = run(repo, "--verify", status=1, python=python)
    assert log.count("demo.py --check (exit 0,") == 1
    assert "demo.py --all (exit 0," in log
    assert "fail.py --check (exit 7," in log
    assert "1 of 3" in log
    assert not (source / "unique").exists()
    assert not (repo / OUT).exists()


def test_regeneration_requires_complete_byte_identical_tables(repo):
    source = repo / SOURCE
    (source / "tables").mkdir()
    (source / "tables/table.tex").write_bytes(b"data\n")
    (source / "README.md").write_text("~~~sh\npython3 generate_tables.py\n~~~\n")
    script = source / "generate_tables.py"
    script.write_text("from pathlib import Path\nPath('tables').mkdir()\n")
    commit(source)
    assert "Table mismatch" in run(repo, "--verify", status=1)
    script.write_text(script.read_text() + "Path('tables/table.tex').write_bytes(b'data')\n")
    assert "Table mismatch" in run(repo, "--verify", "--allow-dirty", status=1)
    script.write_text(script.read_text().replace("b'data'", "b'data\\n'"))
    assert "byte-identical" in run(repo, "--verify", "--allow-dirty")
    assert (source / "tables/table.tex").read_bytes() == b"data\n"
