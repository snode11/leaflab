"""Generated metadata only: no scientific fit or resource authorization."""
import importlib
import json
import subprocess
import sys

import pytest


def config(tmp_path):
    return dict(schema_version=1, execution_authorized=False,
        prepared_root=str(tmp_path/'prepared'), inventory_sha256='a'*64,
        admission_path=str(tmp_path/'admission.json'), admission_sha256='b'*64,
        image_root=str(tmp_path/'images'), output_root=str(tmp_path/'run'),
        device='cpu', producer_sha256='c'*64,
        resource=dict(started_at=1000, deadline=2000, max_campaign_seconds=1000,
            fit_seconds=100, evaluation_seconds=100, preservation_seconds=100,
            cumulative_ceiling='300', observed_spend='20', outstanding='0',
            reserve='120', hourly_rate='1', storage_transfer='1'))


def api():
    return importlib.import_module('experiments.leaf_adaptation.runner')


def test_closed_config_and_fixed_workload(tmp_path):
    c = config(tmp_path)
    assert api().validate_config(c, now=1000) == c
    assert api().workload() == dict(fits=6, order=['fold-0-B','fold-0-R',
        'fold-1-B','fold-1-R','fold-2-B','fold-2-R'], final_fits=0,
        target_predictions=0, automatic_promotion=False)


@pytest.mark.parametrize('change', ['unknown','authorized_type','deadline','nan',
    'zero','ceiling','reserve','obligations','cost','bool_clock','device','relative'])
def test_config_refusals(tmp_path, change):
    c = config(tmp_path)
    if change == 'unknown': c['resume'] = True
    if change == 'authorized_type': c['execution_authorized'] = 1
    if change == 'deadline': c['resource']['deadline'] = 1001
    if change == 'nan': c['resource']['hourly_rate'] = 'NaN'
    if change == 'zero': c['resource']['fit_seconds'] = 0
    if change == 'ceiling': c['resource']['cumulative_ceiling'] = '301'
    if change == 'reserve': c['resource']['reserve'] = '119'
    if change == 'obligations': c['resource']['observed_spend'] = '0'
    if change == 'cost': c['resource']['hourly_rate'] = '1000'
    if change == 'bool_clock': c['resource']['started_at'] = True
    if change == 'device': c['device'] = 'cuda:9'
    if change == 'relative': c['output_root'] = 'run'
    with pytest.raises(ValueError): api().validate_config(c, now=1000)


def test_import_is_lazy_and_help_never_loads_models():
    code = '''import sys
from experiments.leaf_adaptation.runner import main
assert not any(n.split('.')[0] in ('torch','PIL','numpy','transformers') for n in sys.modules)
try: main(['--help'])
except SystemExit as e: assert e.code == 0
'''
    out = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr


def test_bounded_subprocess_success_failure_and_timeout(tmp_path):
    api().supervise([sys.executable, '-B', '-c', 'pass'], tmp_path/'ok.log', 2)
    with pytest.raises(ValueError, match='worker'):
        api().supervise([sys.executable, '-B', '-c', 'raise SystemExit(7)'], tmp_path/'bad.log', 2)
    with pytest.raises(ValueError, match='deadline'):
        api().supervise([sys.executable, '-B', '-c', 'import time; time.sleep(10)'], tmp_path/'slow.log', .05)


def test_sha_bound_config_rejects_duplicate_and_changed_bytes(tmp_path):
    p = tmp_path/'config.json'; p.write_text('{"schema_version":1,"schema_version":1}')
    import hashlib
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match='duplicate'): api().load_config(p, sha, now=1000)
    p.write_text(json.dumps(config(tmp_path)))
    with pytest.raises(ValueError, match='digest'): api().load_config(p, sha, now=1000)


def test_internal_worker_also_requires_explicit_execution_opt_in(tmp_path):
    from types import SimpleNamespace
    c=config(tmp_path); c['execution_authorized']=True
    with pytest.raises(ValueError,match='opt-in'):
        api()._worker(SimpleNamespace(execute=False),{'config':c})
