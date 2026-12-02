"""An isolated static build must not overwrite the older running demo's assets."""
import os
from pathlib import Path
import subprocess
import sys


def test_explicit_static_build_root_is_process_scoped(tmp_path):
    root = Path(__file__).resolve().parents[3]
    result = subprocess.run(
        [sys.executable, '-B', '-c',
         'from leaflab.app.server import CONTACT_ROOT; print(CONTACT_ROOT)'],
        cwd=root, check=True, capture_output=True, text=True,
        env=dict(os.environ, PYTHONPATH=str(root/'src'),
                 PYTHONDONTWRITEBYTECODE='1', LEAFLAB_CONTACT_BUILD_ROOT=str(tmp_path)),
    )
    assert result.stdout.strip() == str(tmp_path)
