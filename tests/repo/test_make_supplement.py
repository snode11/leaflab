"""Exercise the public CLI against a disposable Git repository and invented identities."""
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "tools/make_supplement.py"


def write(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())
    return path


def git(repo, *args, data=None):
    return subprocess.run(["git", "-C", repo, *args], input=data, capture_output=True, check=True)


def track(repo, name, data):
    path = write(repo, name, data)
    git(repo, "add", "-f", "--", name)
    return path


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.delenv("PAPER_CHECK_TERMS_FILE", raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Quartz Writer")
    git(root, "config", "user.email", "quartz@example.test")
    git(root, "remote", "add", "origin", "https://github.com/iris-lab/iris-code.git")
    return root


def run(repo, *args, status=0):
    result = subprocess.run([sys.executable, SCRIPT, *args], cwd=repo,
                            text=True, capture_output=True)
    assert result.returncode == status, (result.stdout, result.stderr)
    return result.stdout + result.stderr


def test_tracked_selection_exclusions_and_generated_readme(repo):
    keep = {
        "experiments/ravd/data/loader.py": "# loader\r\n",
        "analysis/model.py": "# model\n",
        "tests/ravd/test_unit.py": "", "tests/analysis/test_unit.py": "",
        "pyproject.toml": "[project]\n", "requirements-dev.txt": "pytest\n",
        "extra/notes.txt": "notes\n",
    }
    for name, data in keep.items():
        track(repo, name, data)
    drop = [
        "experiments/ravd/data/raw.txt", "analysis/datasets/part.tsv", "analysis/cache.npz",
        "experiments/ravd/checkpoints/stamp", "tests/ravd/__pycache__/code.py",
        "analysis/.gitattributes", "analysis/.github/config.yml", "extra/weights.ckpt",
        "paper/note.py", "docs/note.py", "outputs/runs/note.py", "analysis/outputs/file.txt",
        "experiment/other.py", "analysis2/file.py", "tests/other.py",
        "README.md", "extra/lfs",
    ]
    for name in drop:
        track(repo, name, "version https://git-lfs.github.com/spec/v1\n" if name == "extra/lfs"
              else "quartz@example.test")
    track(repo, "extra/blob", b"\x00" + b"x" * 1_100_000)
    write(repo, "analysis/unstaged.py", "# local")
    external = write(repo.parent, "external/secret.txt", "private")
    (repo / "analysis/link.txt").symlink_to(external)
    git(repo, "add", "-f", "analysis/link.txt")
    path = track(repo, "analysis/swapped/secret.txt", "once tracked")
    path.unlink()
    path.parent.rmdir()
    path.parent.symlink_to(external.parent, target_is_directory=True)
    run(repo, "--include", "extra/", "--include", "outputs", "--include", "docs",
        "--include", "paper", "--include", "README.md")
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert archive.namelist() == sorted([*keep, "manifest.txt", "README.md"])
        for name, data in keep.items():
            assert archive.read(name) == data.encode()
        readme = archive.read("README.md").decode()
        assert "pip install" in readme and "pytest tests/ravd tests/analysis -q" in readme
        assert all(word not in readme.lower() for word in ("quartz", "iris-lab", "iris-code"))
        expected = "".join(f"{n}\t{len(archive.read(n))}\n" for n in archive.namelist() if n != "manifest.txt")
        assert archive.read("manifest.txt") == (repo / "dist/manifest.txt").read_bytes() == expected.encode()


def test_findings_and_redaction_scan_both_paths_and_content(repo, monkeypatch):
    terms = write(repo.parent, "private.txt", "alice-lab\n/home/zz/qq\n")
    monkeypatch.setenv("PAPER_CHECK_TERMS_FILE", str(terms))
    source = track(repo, "analysis/ALICE-LAB/sub_iris-code.txt",
                   "qUaRtZ   WRITER and alice-lab, alice-lab\r\n"
                   "https://github.com/iris-lab/iris-code and quartz@example.test\n"
                   "/home/zz/qq/code /Users/local-account/work extra-token\n")
    initial = source.read_bytes()
    flags = ("--term", "EXTRA-TOKEN")
    log = run(repo, *flags, status=1)
    label = "analysis/anon/sub_anon.txt"
    assert log.count(f"{label}:0:identity-term") == 2
    assert log.count(f"{label}:1:identity-term") == 4  # author, mailbox login, repeated word
    assert f"{label}:2:github" in log and f"{label}:2:email" in log
    assert log.count(f"{label}:3:absolute-path") == 2
    assert not (repo / "dist").exists()
    redacted = run(repo, "--redact", *flags)
    assert f"{label}:2:github" in redacted and "Final anonymity scan: 0" in redacted
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert label in archive.namelist()
        assert archive.read(label).count(b"\r\n") == 1
        all_text = "\n".join(archive.namelist() + [archive.read(n).decode() for n in archive.namelist()])
    for leak in ("alice-lab", "quartz", "iris-code", "iris-lab", "example.test", "github.com",
                 "/home/", "/users/", "extra-token"):
        assert leak not in all_text.lower() and leak not in log.lower() and leak not in redacted.lower()
    assert source.read_bytes() == initial


def test_filename_only_and_overlapping_path_components(repo):
    track(repo, "analysis/github.com/team-name/sub/file.txt", "safe")
    result = run(repo, status=1)
    assert ":0:github" in result and "team-name" not in result
    run(repo, "--redact")
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert all("github.com" not in name and "team-name" not in name for name in archive.namelist())


def test_byte_reproducibility(repo):
    path = track(repo, "analysis/example.py", "# quartz\n")
    run(repo, "--redact", "--out", "dist/one.zip")
    os.utime(path, (1_700_000_000, 1_700_000_000))
    path.chmod(0o755)
    run(repo, "--redact", "--out", "dist/two.zip")
    assert (repo / "dist/one.zip").read_bytes() == (repo / "dist/two.zip").read_bytes()
    with ZipFile(repo / "dist/one.zip") as archive:
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())


def test_head_uses_committed_names_and_blobs_and_history_terms(repo):
    # Seed just the disposable object database, independently of the worktree/index.
    git(repo, "fast-import", "--quiet", data=(
        b"commit refs/heads/main\ncommitter Briar Writer <briar@example.test> 1 +0000\n"
        b"data 4\nseed\nM 100644 inline analysis/old.txt\ndata 8\nbase-v1\n\n"
        b"M 100644 inline analysis/shared.py\ndata 9\n# stable\n\ndone\n"
    ))
    track(repo, "analysis/shared.py", "# Briar Writer\n")
    track(repo, "analysis/new.txt", "added")
    run(repo, status=1)
    run(repo, "--source", "HEAD")
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert archive.read("analysis/shared.py") == b"# stable\n"
        assert archive.read("analysis/old.txt") == b"base-v1\n"
        assert "analysis/new.txt" not in archive.namelist()
    run(repo, "--redact")
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert archive.read("analysis/shared.py") == b"# anon\n"
        assert "analysis/new.txt" in archive.namelist() and "analysis/old.txt" not in archive.namelist()


def test_redaction_collision_and_rescan_fail_closed(repo):
    track(repo, "analysis/iris-lab/code.py", "# clean")
    track(repo, "analysis/iris-code/other.py", "# clean")
    assert "collision" in run(repo, "--redact", status=1)
    (repo / "analysis/iris-code/other.py").unlink()
    assert "final anonymity" in run(repo, "--redact", "--term", "anon", status=1)
    assert not (repo / "dist/supplement.zip").exists()
    assert not (repo / "dist/manifest.txt").exists()


def test_generated_readme_is_scanned(repo):
    assert "README.md:" in run(repo, "--term", "extracted", status=1)
    run(repo, "--term", "extracted", "--redact")
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert b"extracted" not in archive.read("README.md").lower()


def test_unicode_text_and_quoted_paths(repo):
    text = 'path = "/Users/Private Folder/work"\n# IRI\u0301S and Café\n'
    track(repo, "analysis/notes.txt", text.encode("utf-16"))
    log = run(repo, "--redact", "--term", "irís", "--term", "Cafe\u0301")
    assert "analysis/notes.txt:1:absolute-path" in log
    assert log.count("analysis/notes.txt:2:identity-term") == 2
    with ZipFile(repo / "dist/supplement.zip") as archive:
        assert archive.read("analysis/notes.txt") == 'path = "/path/to/resource"\n# anon and anon\n'.encode("utf-16")


def test_manifest_scan_and_publication_rollback(repo):
    track(repo, "analysis/unit.py", "#" * 1234)
    assert "manifest.txt:" in run(repo, "--term", "1234", "--redact", status=1)
    assert not (repo / "dist/manifest.txt").exists()
    target = repo / "dist/directory"
    target.mkdir(parents=True)
    previous = write(repo, "dist/manifest.txt", "previous")
    run(repo, "--out", target, status=2)
    assert previous.read_text() == "previous"
    assert sorted(p.name for p in target.parent.iterdir()) == ["directory", "manifest.txt"]


def test_run_tests_uses_extracted_copy_and_preserves_previous_output_on_failure(repo):
    source = track(repo, "tests/ravd/test_origin.py",
                   "from pathlib import Path\nfrom sibling import VALUE\n\ndef test_origin():\n"
                   "    assert VALUE == 10\n"
                   "    assert not Path('local-only').exists()\n"
                   "    assert Path('manifest.txt').is_file()\n")
    write(repo, "local-only", "outside the ZIP")
    track(repo, "tests/ravd/sibling.py", "VALUE = 10\n")
    track(repo, "analysis/example.py", "VALUE = 12\n")
    track(repo, "tests/analysis/__init__.py", "")
    track(repo, "tests/analysis/test_redacted.py",
          "from analysis.example import VALUE\ndef test_clean():\n"
          "    assert VALUE == 12 and 'iris-lab' == 'anon'\n")
    assert "2 passed, 0 failed" in run(repo, "--redact", "--run-tests")
    archive, manifest = repo / "dist/supplement.zip", repo / "dist/manifest.txt"
    before = archive.read_bytes(), manifest.read_bytes()
    source.write_text("def test_broken():\n    assert False\n", encoding="utf-8")
    assert "1 passed, 1 failed" in run(repo, "--redact", "--run-tests", status=1)
    assert (archive.read_bytes(), manifest.read_bytes()) == before
