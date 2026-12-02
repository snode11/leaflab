import pytest

from tests.presentation._support import Engine, module, pixels


@pytest.fixture
def workshop(tmp_path, monkeypatch):
    import hashlib, json
    m = module(); raw, _ = pixels(); engine = Engine()
    cases = [dict(id='flowers-' + str(i), image=dict(url='assets/' + str(i) + '.png', sha256=hashlib.sha256(raw).hexdigest())) for i in (74, 4)]
    monkeypatch.setattr(m.retained, 'resolve_playground', lambda packet, path: (200, 'image/png', json.dumps({'flowers': {'cases': cases}}).encode() if path.endswith('demo-data.json') else raw))
    return m.Workshop(None, tmp_path, tmp_path / 'session', engine=engine, reserve=False), engine, m
