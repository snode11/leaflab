#!/usr/bin/env python3
"""Main-workspace entry point. No automatic installation or scientific reruns."""
import argparse
from datetime import date
import json
import os
import re
from pathlib import Path, PurePosixPath
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PATH_KEYS = {'code', 'tests', 'checkpoint', 'source_manifest', 'image_root',
             'comparison_md', 'comparison_json', 'deployment_bundle'}
DIRECTORIES = {'code', 'tests', 'image_root', 'deployment_bundle'}
PINS = {'torch': '2.11.0', 'torchvision': '0.26.0', 'numpy': '1.26.4', 'Pillow': '12.2.0'}
FOCUSED_TESTS = ['tests/repo/test_project.py', 'tests/leaf_reference/test_deployment_app.py',
                 'tests/leaf_reference/test_deployment_cpu.py']
REFINEMENT_TESTS = ['tests/repo/test_project.py', 'tests/leaf_refinement', 'tests/leaf_interactive']
REFINEMENT_PATHS = {
    'plan': 'docs/superpowers/plans/2026-09-24-substantive-leaf-refinement.md',
    'model code': 'experiments/leaf_refinement',
    'interactive code': 'experiments/leaf_interactive',
    'asset admission record': 'outputs/leaf_refinement/assets/dinov2_vits14/admission.json',
    'engineering CPU evidence': 'outputs/leaf_refinement/readiness_20260924/cpu_feasibility.json',
    'implementation checkpoint': 'outputs/research_notes/2026-09-24_substantive_refinement_integration.md',
}


def relative_path(root, value):
    if type(value) is not str or not value or '\\' in value or any(ord(c) < 32 for c in value):
        raise ValueError('catalog paths must be nonempty repository-relative strings')
    path = PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or path.as_posix() != value or value == '.':
        raise ValueError('catalog path must remain inside the project')
    target = root.joinpath(*path.parts)
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError('catalog path resolves outside the project')
    return target


def load_catalog(root=ROOT):
    def unique(entries):
        result = {}
        for key, value in entries:
            if key in result: raise ValueError('duplicate catalog key')
            result[key] = value
        return result
    catalog = json.loads((root/'catalog/project.json').read_text(), object_pairs_hook=unique)
    required = {'schema_version', 'updated', 'project', 'labels', 'cohort', 'paths', 'artifacts'}
    if (type(catalog) is not dict or set(catalog) != required
            or type(catalog['schema_version']) is not int or catalog['schema_version'] != 1
            or catalog['labels'] != ['early_blight', 'late_blight', 'leaf_mold']
            or type(catalog['cohort']) is not dict or type(catalog['paths']) is not dict
            or set(catalog['paths']) != PATH_KEYS or type(catalog['artifacts']) is not list):
        raise ValueError('catalog schema_version 1 and complete project/label/path records required')
    if type(catalog['updated']) is not str: raise ValueError('catalog date must be a string')
    date.fromisoformat(catalog['updated'])
    if not isinstance(catalog['project'], (str, dict)) or not catalog['project']:
        raise ValueError('catalog project description required')
    for value in catalog['paths'].values(): relative_path(root, value)
    seen = set()
    for row in catalog['artifacts']:
        fields = {'id', 'kind', 'status', 'path', 'description'}
        if (type(row) is not dict or not fields <= set(row)
                or set(row)-fields-{'receipt', 'verification'}
                or any(type(row[k]) is not str or not row[k].strip() for k in fields)
                or row['id'] in seen):
            raise ValueError('catalog artifacts require unique IDs and complete string fields')
        seen.add(row['id']); relative_path(root, row['path'])
        if 'receipt' in row: relative_path(root, row['receipt'])
        if 'verification' in row and type(row['verification']) is not str:
            raise ValueError('catalog verification must describe retained evidence')
    return catalog


def select_python(root=ROOT, environ=None):
    env = os.environ if environ is None else environ
    if 'LEAF_PYTHON' in env:
        path = Path(env['LEAF_PYTHON']).expanduser()
        if not path.is_absolute(): path = root/path
        if not path.is_file(): raise ValueError('LEAF_PYTHON must name an existing Python executable; no silent fallback')
        return path
    for path in (root/'.venv-leaf/bin/python', root/'.venv/bin/python',
                 root/'.worktrees/qwen-paired/.venv/bin/python'):
        if path.is_file(): return path
    return Path(sys.executable)


def child_environment():
    env = dict(os.environ)
    env.update(PYTHONPATH='', PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
    return env


def probe_python(python, root=ROOT, *, include_tests=False):
    """Read installed distribution metadata/module location, never import torch."""
    pins = dict(PINS)
    if include_tests: pins['pytest'] = '8.4.1'
    script = f'''
import importlib.metadata as metadata
import importlib.util
import json, sys
from pathlib import Path
versions = {{}}; issues = []
if sys.version_info[:2] != (3, 11): issues.append('Python 3.11 is required')
for name, expected in {pins!r}.items():
    try: actual = metadata.version(name)
    except metadata.PackageNotFoundError: actual = None
    versions[name] = actual
    if actual != expected: issues.append(name + ': expected ' + expected + ', found ' + str(actual))
expected_source = Path({str(root/'experiments/leaf_reference/deployment_app.py')!r}).resolve()
try:
    spec = importlib.util.find_spec('experiments.leaf_reference.deployment_app')
    if spec is None or spec.origin is None or Path(spec.origin).resolve() != expected_source:
        issues.append('deployment code must resolve inside the main project, not a worktree')
except (ImportError, ModuleNotFoundError, ValueError): issues.append('main deployment code missing')
print(json.dumps(dict(compatible=not issues, python=sys.version.split()[0], versions=versions, issues=issues)))
'''
    try:
        result = subprocess.run([str(python), '-B', '-c', script], cwd=root,
            env=child_environment(), capture_output=True, text=True, timeout=20, check=False)
        if result.returncode != 0: raise ValueError('selected interpreter metadata probe failed')
        value = json.loads(result.stdout)
        if type(value) is not dict or type(value.get('compatible')) is not bool or type(value.get('issues')) is not list:
            raise ValueError('selected interpreter returned an invalid metadata probe')
        return value
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        raise ValueError('cannot inspect selected interpreter; set LEAF_PYTHON to a compatible installed Python') from error


def path_presence(root, catalog):
    return {name: (relative_path(root, value).is_dir() if name in DIRECTORIES
                   else relative_path(root, value).is_file()) for name,value in catalog['paths'].items()}


def setup_hint():
    return ('Use LEAF_PYTHON=/absolute/path/to/compatible/python, or optionally prepare a '
            'fresh main .venv-leaf with Python 3.11 and experiments/leaf_reference/requirements.txt '
            '(pytest==8.4.1 for tests). No installation is performed by this command; '
            'do not merge the historical submission dependency profile.')


def port_available(port):
    # Bind only to detect occupancy; do not connect, kill or replace another server.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try: probe.bind(('127.0.0.1', port))
        except OSError: return False
    return True


def main(argv=None, *, root=None):
    root = ROOT if root is None else Path(root).resolve()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('status', 'doctor', 'results', 'test', 'refinement', 'test-refinement'):
        commands.add_parser(name)
    demo = commands.add_parser('demo'); demo.add_argument('--port', type=int, default=8768)
    predict = commands.add_parser('predict', help='Offline explicit-model image/folder export')
    predict.add_argument('--model', required=True, choices=('dino', 'compact'))
    predict.add_argument('--input', required=True)
    predict.add_argument('--output', required=True)
    for name, help_text in (
        ('inspect', 'Explicitly admitted DINO interactive model; no default model'),
        ('investigate', 'Interactive inspection using the explicitly admitted retained model'),
    ):
        inspection = commands.add_parser(name, help=help_text)
        inspection.add_argument('--manifest', required=True)
        inspection.add_argument('--manifest-sha256', required=True)
        inspection.add_argument('--port', type=int, default=8769)
    for name in ('check-refinement','run-refinement'):
        campaign = commands.add_parser(name, help='Explicit digest-pinned bounded campaign configuration')
        campaign.add_argument('--config',required=True)
        campaign.add_argument('--config-sha256',required=True)
    args = parser.parse_args(argv)
    try:
        catalog = load_catalog(root); presence = path_presence(root, catalog)
        if args.command == 'refinement':
            print('Approved DINOv2 P/A/M implementation and separate local interactive workflow.')
            print('Not a trained model or accuracy claim. Accepted deployment remains unchanged.')
            print('Presence only; no model import, asset verification, experiment, rental or provider query.')
            for name, value in REFINEMENT_PATHS.items():
                print(f"{name}: {'present' if relative_path(root, value).exists() else 'missing'} · {value}")
            return 0
        if args.command == 'status':
            print('Project:', json.dumps(catalog['project'], ensure_ascii=False))
            print('Recorded cohort:', json.dumps(catalog['cohort'], sort_keys=True))
            print('Catalog updated:', catalog['updated'])
            print('Local presence only — not a new integrity verification, scientific status, or live GPU/provider/billing check.')
            for key, value in catalog['paths'].items(): print(f"{key}: {'present' if presence[key] else 'missing'} · {value}")
            for item in catalog['artifacts']:
                exists = relative_path(root, item['path']).exists()
                print(f"{item['id']}: recorded {item['status']}; {'present' if exists else 'missing'} · {item['path']}")
            return 0
        if args.command == 'results':
            print('Retained evidence links (presence only, not new result verification):')
            for key in ('comparison_md', 'comparison_json'):
                print(f"{key}: {'present' if presence[key] else 'missing'} · {catalog['paths'][key]}")
            for item in catalog['artifacts']:
                print(f"{item['id']} [{item['kind']}; recorded {item['status']}]: {item['path']} — {item['description']}")
                if 'receipt' in item:
                    found = relative_path(root, item['receipt']).is_file()
                    print(f"  Receipt {'present' if found else 'missing'}: {item['receipt']}")
                if 'verification' in item: print('  Retained verification:', item['verification'])
            return 0
        python = select_python(root)
        probe = probe_python(python, root, include_tests=args.command in ('test', 'test-refinement'))
        if args.command == 'doctor':
            print('Local read-only doctor; no torch/model import, provider query or new artifact integrity claim.')
            for name,value in catalog['paths'].items(): print(f"{name}: {'present' if presence[name] else 'MISSING'} · {value}")
            print('Selected interpreter:', python)
            print('Dependency metadata:', json.dumps(probe, sort_keys=True))
            if '.worktrees' in python.parts:
                print('Reusing an existing environment only; scientific source resolves from main. The environment remains worktree-located.')
            print(setup_hint())
            return 0 if all(presence.values()) and probe['compatible'] else 2
        if not probe['compatible']:
            raise ValueError('; '.join(probe['issues'])+'. '+setup_hint())
        if args.command == 'predict':
            # Normalize before the child changes cwd; retain explicit symlinks for refusal.
            command = [str(python), '-B', '-m', 'experiments.leaf_inference',
                       '--model', args.model, '--input', os.path.abspath(os.path.expanduser(args.input)),
                       '--output', os.path.abspath(os.path.expanduser(args.output))]
            return subprocess.run(command, cwd=root, env=child_environment(), check=False).returncode
        if args.command in ('check-refinement','run-refinement'):
            config = Path(args.config)
            if not config.is_absolute(): config = root/config
            if not config.is_file() or not re.fullmatch('[0-9a-f]{64}',args.config_sha256):
                raise ValueError('Campaign requires an existing explicit configuration and its expected SHA256')
            phase = 'check' if args.command=='check-refinement' else 'run'
            command = [str(python),'-B','-m','experiments.leaf_refinement.runner',phase,
                       '--config',str(config),'--config-sha256',args.config_sha256]
            return subprocess.run(command,cwd=root,env=child_environment(),check=False).returncode
        if args.command in ('inspect', 'investigate'):
            manifest = Path(args.manifest)
            if not manifest.is_absolute(): manifest = root/manifest
            if not manifest.is_file() or not re.fullmatch('[0-9a-f]{64}',args.manifest_sha256):
                raise ValueError('Inspection requires an existing admitted manifest and its expected SHA256')
            if not 1 <= args.port <= 65535 or not port_available(args.port):
                raise ValueError('Inspection requires an available loopback port between 1 and 65535')
            module = ('experiments.leaf_interactive.incumbent_launch' if args.command == 'investigate'
                      else 'experiments.leaf_interactive.launch')
            command = [str(python), '-B', '-m', module,
                       '--manifest', str(manifest), '--manifest-sha256', args.manifest_sha256,
                       '--port', str(args.port)]
            return subprocess.run(command,cwd=root,env=child_environment(),check=False).returncode
        if args.command == 'test-refinement':
            missing_tests = [p for p in REFINEMENT_TESTS if not relative_path(root, p).exists()]
            if missing_tests:
                raise ValueError('Missing refinement test paths: '+', '.join(missing_tests))
            command = [str(python), '-B', '-m', 'pytest', *REFINEMENT_TESTS, '-q', '-p', 'no:cacheprovider']
            return subprocess.run(command, cwd=root, env=child_environment(), check=False).returncode
        required = {'code','tests'} if args.command == 'test' else {'code','checkpoint','source_manifest','image_root'}
        missing = sorted(name for name in required if not presence[name])
        if missing: raise ValueError('Missing required local paths: '+', '.join(missing))
        if args.command == 'test':
            command = [str(python), '-B', '-m', 'pytest', *FOCUSED_TESTS, '-q', '-p', 'no:cacheprovider']
        else:
            if not 1 <= args.port <= 65535: raise ValueError('Use a local port between 1 and 65535')
            if not port_available(args.port):
                raise ValueError(f'Local port {args.port} is occupied or unavailable. Use the running demo or select --port with a free port; no server was stopped.')
            command = [str(python), '-B', '-m', 'experiments.leaf_reference.deployment_app']
            for flag, key in (('--checkpoint','checkpoint'), ('--source-manifest','source_manifest'), ('--image-root','image_root')):
                command.extend([flag, str(relative_path(root, catalog['paths'][key]))])
            command.extend(['--port', str(args.port)])
            print(f'Starting main-tree CPU demo at http://127.0.0.1:{args.port} with {python}', flush=True)
        return subprocess.run(command, cwd=root, env=child_environment(), check=False).returncode
    except (ValueError, OSError) as error:
        print(f'Project configuration/catalog error: {error}', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
