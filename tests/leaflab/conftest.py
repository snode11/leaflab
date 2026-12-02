"""Keep bare-name imports working after tests/leaflab was split into area folders.

Test modules here historically import helpers from each other by bare module name
(``from test_app_storage import ...``, ``from selective_generated import ...``).
pytest's default import mode only puts the *current* file's folder on sys.path, so
every area folder and ``_support/`` is added explicitly. Basenames stay unique
across tests/leaflab, so this does not shadow anything.
"""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
for _folder in [_ROOT, _ROOT / '_support', *sorted(p for p in _ROOT.iterdir() if p.is_dir())]:
    if _folder.name.startswith(('.', '__')) or not _folder.is_dir():
        continue
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))
