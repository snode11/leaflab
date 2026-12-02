import importlib.util
import copy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def subject():
    file = ROOT / 'tools/workshop/serve_decision_playground.py'
    spec = importlib.util.spec_from_file_location('decision_playground_server', file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Packet:
    def __init__(self):
        self.reads = []


def test_server_has_a_bounded_source_and_packet_route():
    server = subject()
    assert hasattr(server, 'resolve_playground')
    status, mime, body = server.resolve_playground(Packet(), '/', 'GET', '127.0.0.1:54321')
    assert status == 200 and 'html' in mime and b'Decision Playground' in body
    status, mime, body = server.resolve_playground(Packet(), '/lab.mjs', 'GET', 'localhost:42')
    assert status == 200 and mime == 'text/javascript' and b'counterfactual' in body


@pytest.mark.parametrize('path', ['/../PROJECT.md', '/%2e%2e/PROJECT.md', '//other/file', '/.git/config', '/unknown.js'])
def test_unknown_and_unsafe_paths_do_not_read_owner_files(path):
    status, _, _ = subject().resolve_playground(Packet(), path, 'GET', 'localhost:42')
    assert status in (400, 404)


@pytest.mark.parametrize('method', ['POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
def test_all_write_methods_are_refused_before_any_route(method):
    assert subject().resolve_playground(Packet(), '/', method, 'localhost:42')[0] == 405


@pytest.mark.parametrize('host', ['attacker.test', '127.0.0.1.evil.test:42', '', 'localhost.evil:80'])
def test_non_loopback_hosts_are_refused(host):
    assert subject().resolve_playground(Packet(), '/', 'GET', host)[0] == 403


def test_packet_routes_delegate_to_verified_read_only_resolver(monkeypatch):
    server = subject()
    seen = []
    monkeypatch.setattr(server.review, 'resolve', lambda *args: seen.append(args) or (200, 'application/json', b'{}'))
    packet = Packet()
    assert server.resolve_playground(packet, '/presenter/data/demo-data.json', 'GET', 'localhost:42')[0] == 200
    assert seen == [(packet, '/presenter/data/demo-data.json', 'GET', 'localhost:42')]


def test_unrelated_routes_are_not_forwarded(monkeypatch):
    server = subject()
    monkeypatch.setattr(server.review, 'resolve', lambda *args: pytest.fail('Unexpected delegation'))
    assert server.resolve_playground(Packet(), '/tools/private', 'GET', 'localhost:42')[0] == 404


def test_extended_studio_is_additive_not_a_replacement():
    server = subject()
    status, _, body = server.resolve_playground(Packet(), '/studio', 'GET', 'localhost:42')
    assert status == 200 and b'studio.mjs' in body
    assert b'studio.mjs' not in server.resolve_playground(Packet(), '/', 'GET', 'localhost:42')[2]


def test_study_projection_uses_only_manifest_verified_canonical_sources():
    server = subject()
    assert hasattr(server, 'project_study'), 'The study lens needs a verified projection'
    with pytest.raises((KeyError, ValueError, AttributeError)):
        server.project_study(Packet())


@pytest.mark.parametrize('name', ['studio.mjs', 'study.mjs', 'studio-render.mjs', 'studio.css'])
def test_extended_sources_are_whitelisted_but_tests_are_not(name):
    server = subject()
    assert server.resolve_playground(Packet(), '/' + name, 'GET', 'localhost:42')[0] == 200
    assert server.resolve_playground(Packet(), '/study.test.mjs', 'GET', 'localhost:42')[0] == 404


class StudyPacket:
    def __init__(self):
        self.mapping = {'api': {'/api/demo/field-guide/catalog': {'file': 'catalog.json'}}}
        self.members = {subject().STUDY: {'sha256': 'a' * 64}}
        names = [f'Flower {i}' for i in range(102)]
        self.catalog = {'tasks': [dict(task_id='flowers', class_names=names,
            references=[dict(class_id=i, split='train', display_name=names[i], image_url=f'/api/demo/field-guide/images/{i}') for i in range(102)])]}
        arms = {key: {'seeds': []} for key in ('A', 'B')}
        paired = []
        for seed in (17, 29, 43):
            p = {'seed': seed, 'classes': []}
            for key in arms:
                c, matrix = [], []
                for i in range(102):
                    support = 4129 if i == 0 else 20
                    correct = support - (4 if key == 'A' else 2)
                    c.append(dict(label=i, support=support, correct=correct, recall=correct/support))
                    counts = [0] * 102
                    counts[i], counts[(i+1) % 102] = correct, support-correct
                    matrix.append(counts)
                    if key == 'A':
                        p['classes'].append(dict(label=i, support=support, corrections=3, regressions=1))
                arms[key]['seeds'].append(dict(seed=seed, classes=c, confusion=matrix))
            paired.append(p)
        self.canonical = {'metrics': {'arms': arms, 'contrasts': {'B-A': {'seeds': paired}}}}
        self.reads = []

    def json(self, path):
        self.reads.append(path)
        return copy.deepcopy(self.catalog if path == 'catalog.json' else self.canonical)


def test_actual_projection_preserves_all_three_integer_count_fits():
    server, packet = subject(), StudyPacket()
    x = server.project_study(packet)
    assert packet.reads == [server.STUDY, 'catalog.json']
    assert x['source']['sha256'] == 'a' * 64 and x['native_execution'] is False
    assert len(x['classes']) == 102 and sum(c['support'] for c in x['classes']) == 6149
    assert set(x['classes'][76]['fits']) == {17, 29, 43}
    assert x['classes'][76]['fits'][29]['A']['confusion'][76] == 16


@pytest.mark.parametrize('fault', ['sum', 'diagonal', 'seed', 'label', 'pair', 'reference'])
def test_projection_refuses_drift_instead_of_reporting_a_plausible_result(fault):
    server, packet = subject(), StudyPacket()
    row = packet.canonical['metrics']['arms']['A']['seeds'][0]
    if fault == 'sum':
        row['confusion'][0][1] += 1
    elif fault == 'diagonal':
        row['confusion'][0][0] -= 1
        row['confusion'][0][1] += 1
    elif fault == 'seed':
        row['seed'] = 18
    elif fault == 'label':
        row['classes'][0]['label'] = 1
    elif fault == 'pair':
        packet.canonical['metrics']['contrasts']['B-A']['seeds'][0]['classes'][0]['corrections'] = 4
    elif fault == 'reference':
        packet.catalog['tasks'][0]['references'][0]['split'] = 'test'
    with pytest.raises(ValueError):
        server.project_study(packet)
