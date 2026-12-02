"""Root command contracts, generated catalog/files and stubbed subprocesses only."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


def mod():
    path = Path(__file__).resolve().parents[2]/'project.py'
    spec = importlib.util.spec_from_file_location('leaf_project_command', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


@pytest.fixture
def fixture(tmp_path):
    paths = dict(code='experiments/leaf_reference', tests='tests/leaf_reference',
        checkpoint='outputs/model/selected.pt', source_manifest='outputs/source.json',
        image_root='outputs/images', comparison_md='outputs/report.md',
        comparison_json='outputs/report.json', deployment_bundle='outputs/bundle')
    catalog = dict(schema_version=1, updated='2026-09-24', project={'name':'Leaf project'},
        labels=['early_blight','late_blight','leaf_mold'], cohort={'train':580}, paths=paths,
        artifacts=[dict(id='selected',kind='checkpoint',status='current',path=paths['checkpoint'],
                        description='Selected source-only model')])
    (tmp_path/'catalog').mkdir(); (tmp_path/'catalog/project.json').write_text(json.dumps(catalog))
    for name,relative in paths.items():
        path = tmp_path/relative
        if name in ('code','tests','image_root','deployment_bundle'): path.mkdir(parents=True,exist_ok=True)
        else: path.parent.mkdir(parents=True,exist_ok=True); path.write_text('generated')
    (tmp_path/paths['code']/'deployment_app.py').write_text('# generated')
    return tmp_path, catalog


def test_root_from_file_not_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert mod().ROOT == Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('mode',['status','results'])
def test_readonly_commands_stdlib_no_subprocess(fixture, monkeypatch, capsys, mode):
    m = mod(); root, _ = fixture
    monkeypatch.setattr(m.subprocess,'run',lambda *a,**k:pytest.fail('read-only command launched subprocess'))
    assert m.main([mode], root=root) == 0
    output = capsys.readouterr().out
    assert 'presence' in output.lower() and 'not' in output.lower()
    assert 'outputs/' in output


@pytest.mark.parametrize('bad',['../escape','/absolute','a/../b','a\\b'])
def test_unsafe_catalog_refused(fixture, bad):
    m = mod(); root,catalog = fixture; catalog['paths']['checkpoint'] = bad
    (root/'catalog/project.json').write_text(json.dumps(catalog))
    with pytest.raises(ValueError): m.load_catalog(root)


def test_bad_catalog_and_duplicate_keys_fail_honestly(fixture, capsys):
    m = mod(); root,catalog = fixture
    catalog['schema_version']=2; (root/'catalog/project.json').write_text(json.dumps(catalog))
    assert m.main(['status'],root=root) != 0
    assert 'catalog' in capsys.readouterr().err.lower()
    (root/'catalog/project.json').write_text('{"schema_version":1,"schema_version":1}')
    with pytest.raises(ValueError):m.load_catalog(root)


def test_interpreter_override_is_explicit_and_missing_override_never_falls_back(fixture):
    m = mod();root,_=fixture; python=root/'fake-python'; python.write_text('')
    assert m.select_python(root, {'LEAF_PYTHON':str(python)}) == python
    with pytest.raises(ValueError,match='LEAF_PYTHON'):m.select_python(root, {'LEAF_PYTHON':'/missing/python'})


def test_prefer_main_leaf_env_then_reuse_existing_env(fixture):
    m=mod();root,_=fixture
    old=root/'.worktrees/qwen-paired/.venv/bin/python';old.parent.mkdir(parents=True);old.write_text('')
    assert m.select_python(root,{}) == old
    new=root/'.venv-leaf/bin/python';new.parent.mkdir(parents=True);new.write_text('')
    assert m.select_python(root,{}) == new


def good_probe(*a,**k):
    return dict(compatible=True,python='3.11.15',versions={'torch':'2.11.0'},issues=[])


@pytest.mark.parametrize('model', ['dino', 'compact'])
def test_predict_dispatch_preserves_invoking_cwd_and_exit(fixture, monkeypatch, model):
    m = mod(); root, _ = fixture; seen = []
    caller = root/'caller'; caller.mkdir(); monkeypatch.chdir(caller)
    monkeypatch.setattr(m, 'select_python', lambda *a, **k: Path('/known/python'))
    monkeypatch.setattr(m, 'probe_python', good_probe)
    monkeypatch.setattr(m.subprocess, 'run', lambda argv, **kw:
                        seen.append((argv, kw)) or SimpleNamespace(returncode=1))
    assert m.main(['predict', '--model', model, '--input', 'leaf.jpg',
                   '--output', 'export'], root=root) == 1
    argv, kw = seen[0]
    assert argv[:4] == ['/known/python', '-B', '-m', 'experiments.leaf_inference']
    assert argv[argv.index('--input')+1] == str(caller/'leaf.jpg')
    assert argv[argv.index('--output')+1] == str(caller/'export')
    assert argv[argv.index('--model')+1] == model
    assert kw['cwd'] == root and kw['env']['PYTHONPATH'] == ''


def test_predict_requires_explicit_model_and_help_is_light(fixture, monkeypatch, capsys):
    m = mod(); root, _ = fixture
    monkeypatch.setattr(m.subprocess, 'run', lambda *a, **k: pytest.fail('must not spawn'))
    with pytest.raises(SystemExit) as missing:
        m.main(['predict', '--input', 'x', '--output', 'y'], root=root)
    assert missing.value.code == 2
    with pytest.raises(SystemExit) as help_exit:
        m.main(['predict', '--help'], root=root)
    assert help_exit.value.code == 0
    assert 'dino,compact' in capsys.readouterr().out


def test_doctor_inspects_metadata_not_torch_and_reports_missing_inputs(fixture, monkeypatch, capsys):
    m=mod();root,catalog=fixture;seen=[]
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    def run(argv,**kw):
        seen.append((argv,kw));return SimpleNamespace(returncode=0,stdout=json.dumps(good_probe()),stderr='')
    monkeypatch.setattr(m.subprocess,'run',run)
    assert m.main(['doctor'],root=root)==0
    script=seen[0][0][-1]
    assert 'importlib.metadata' in script and 'import torch' not in script
    assert 'cuda' not in script and 'socket' not in script
    (root/catalog['paths']['checkpoint']).unlink()
    assert m.main(['doctor'],root=root)!=0
    assert 'checkpoint' in capsys.readouterr().out


def test_demo_exact_main_tree_arguments_and_clean_path(fixture,monkeypatch):
    m=mod();root,catalog=fixture;seen=[]
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m,'port_available',lambda port:True)
    monkeypatch.setenv('PYTHONPATH','/hidden/worktree')
    monkeypatch.setattr(m.subprocess,'run',lambda argv,**kw:seen.append((argv,kw)) or SimpleNamespace(returncode=0))
    assert m.main(['demo','--port','8779'],root=root)==0
    argv,kw=seen[0]
    assert argv[:4]==['/known/python','-B','-m','experiments.leaf_reference.deployment_app']
    assert argv[argv.index('--checkpoint')+1]==str(root/catalog['paths']['checkpoint'])
    assert argv[argv.index('--source-manifest')+1]==str(root/catalog['paths']['source_manifest'])
    assert argv[-2:]==['--port','8779'] and kw['cwd']==root
    assert kw['env']['PYTHONPATH']=='' and kw['env']['PYTHONDONTWRITEBYTECODE']=='1'


def test_occupied_port_and_missing_dependencies_do_not_spawn(fixture,monkeypatch,capsys):
    m=mod();root,_=fixture
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m,'port_available',lambda port:False)
    monkeypatch.setattr(m.subprocess,'run',lambda *a,**k:pytest.fail('must not launch'))
    assert m.main(['demo'],root=root)!=0
    assert '8768' in capsys.readouterr().err
    monkeypatch.setattr(m,'probe_python',lambda *a,**k:dict(compatible=False,issues=['torch missing']))
    assert m.main(['demo'],root=root)!=0
    assert 'torch missing' in capsys.readouterr().err


def test_test_command_is_focused_no_cache_and_no_shell(fixture,monkeypatch):
    m=mod();root,_=fixture;seen=[]
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m.subprocess,'run',lambda argv,**kw:seen.append((argv,kw)) or SimpleNamespace(returncode=0))
    assert m.main(['test'],root=root)==0
    argv,kw=seen[0];assert 'pytest' in argv and 'no:cacheprovider' in argv
    assert 'tests/repo/test_project.py' in argv and 'tests/leaf_reference/test_deployment_app.py' in argv
    assert 'shell' not in kw


def test_refinement_status_is_metadata_only_not_a_deployment_claim(fixture, monkeypatch, capsys):
    m=mod();root,_=fixture
    monkeypatch.setattr(m.subprocess, 'run', lambda *a, **k: pytest.fail('metadata must not launch work'))
    assert m.main(['refinement'], root=root) == 0
    output=capsys.readouterr().out
    assert 'Not a trained model' in output and 'unchanged' in output
    assert 'substantive-leaf-refinement.md' in output
    assert 'missing' in output


def test_refinement_tests_are_separate_from_accepted_producer_suite(fixture,monkeypatch):
    m=mod();root,_=fixture;seen=[]
    for path in ('tests/repo','tests/leaf_refinement','tests/leaf_interactive'):
        (root/path).mkdir(parents=True)
    (root/'tests/repo/test_project.py').write_text('# generated root test fixture')
    monkeypatch.setattr(m, 'select_python', lambda *a, **k: Path('/known/python'))
    monkeypatch.setattr(m, 'probe_python', good_probe)
    monkeypatch.setattr(m.subprocess, 'run', lambda argv, **kw: seen.append(argv) or SimpleNamespace(returncode=0))
    assert m.main(['test-refinement'], root=root) == 0
    assert 'tests/leaf_refinement' in seen[0] and 'tests/leaf_interactive' in seen[0]
    assert 'tests/leaf_reference' not in seen[0]


def test_refinement_tests_refuse_missing_package_tests(fixture,monkeypatch,capsys):
    m=mod();root,_=fixture
    monkeypatch.setattr(m, 'select_python', lambda *a, **k: Path('/known/python'))
    monkeypatch.setattr(m, 'probe_python', good_probe)
    monkeypatch.setattr(m.subprocess, 'run', lambda *a, **kw: pytest.fail('missing tests cannot pass'))
    assert m.main(['test-refinement'], root=root) == 2
    assert 'Missing refinement test' in capsys.readouterr().err


def test_inspection_requires_explicit_admission_and_keeps_old_demo_separate(fixture, monkeypatch):
    m=mod();root,catalog=fixture;seen=[]
    manifest=root/'admitted.json';manifest.write_text('{}')
    (root/catalog['paths']['checkpoint']).unlink()
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m,'port_available',lambda port:True)
    monkeypatch.setattr(m.subprocess,'run',lambda argv,**kw:seen.append((argv,kw)) or SimpleNamespace(returncode=0))
    assert m.main(['inspect','--manifest','admitted.json','--manifest-sha256','a'*64,'--port','8771'],root=root)==0
    argv,kw=seen[0]
    assert argv[:4]==['/known/python','-B','-m','experiments.leaf_interactive.launch']
    assert argv[argv.index('--manifest')+1]==str(manifest)
    assert argv[argv.index('--manifest-sha256')+1]=='a'*64
    assert argv[-2:]==['--port','8771'] and kw['cwd']==root
    assert '--checkpoint' not in argv and 'shell' not in kw


@pytest.mark.parametrize('problem',['missing','digest','port'])
def test_inspection_bad_admission_inputs_never_spawn(fixture, monkeypatch, problem):
    m=mod();root,_=fixture;manifest=root/'admitted.json';manifest.write_text('{}')
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m,'port_available',lambda port:problem!='port')
    monkeypatch.setattr(m.subprocess,'run',lambda *a,**k:pytest.fail('bad inputs must not launch'))
    if problem=='missing':manifest.unlink()
    digest='invalid' if problem=='digest' else 'a'*64
    assert m.main(['inspect','--manifest',str(manifest),'--manifest-sha256',digest],root=root)==2


def test_investigate_routes_only_to_explicit_incumbent_launcher(fixture, monkeypatch):
    m=mod();root,_=fixture;seen=[]
    manifest=root/'incumbent.json';manifest.write_text('{}')
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m,'port_available',lambda port:True)
    monkeypatch.setattr(m.subprocess,'run',lambda argv,**kw:seen.append((argv,kw)) or SimpleNamespace(returncode=0))
    assert m.main(['investigate','--manifest','incumbent.json','--manifest-sha256','c'*64,'--port','8772'],root=root)==0
    argv,kw=seen[0]
    assert argv[:4]==['/known/python','-B','-m','experiments.leaf_interactive.incumbent_launch']
    assert argv[argv.index('--manifest')+1]==str(manifest)
    assert argv[argv.index('--manifest-sha256')+1]=='c'*64
    assert argv[-2:]==['--port','8772'] and kw['cwd']==root
    assert kw['env']['PYTHONPATH']=='' and 'shell' not in kw


@pytest.mark.parametrize('problem',['missing','digest','port','range'])
def test_investigate_bad_admission_inputs_never_spawn(fixture, monkeypatch, problem):
    m=mod();root,_=fixture;manifest=root/'incumbent.json';manifest.write_text('{}')
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m,'port_available',lambda port:problem!='port')
    monkeypatch.setattr(m.subprocess,'run',lambda *a,**k:pytest.fail('bad inputs must not launch'))
    if problem=='missing':manifest.unlink()
    digest='invalid' if problem=='digest' else 'c'*64
    port='0' if problem=='range' else '8769'
    assert m.main(['investigate','--manifest',str(manifest),'--manifest-sha256',digest,'--port',port],root=root)==2


@pytest.mark.parametrize('command,phase',[('check-refinement','check'),('run-refinement','run')])
def test_campaign_commands_require_explicit_pinned_configuration(fixture, monkeypatch,command,phase):
    m=mod();root,_=fixture;seen=[];config=root/'bounded.json';config.write_text('{}')
    monkeypatch.setattr(m,'select_python',lambda *a,**k:Path('/known/python'))
    monkeypatch.setattr(m,'probe_python',good_probe)
    monkeypatch.setattr(m.subprocess,'run',lambda argv,**kw:seen.append((argv,kw)) or SimpleNamespace(returncode=0))
    assert m.main([command,'--config','bounded.json','--config-sha256','b'*64],root=root)==0
    argv,kw=seen[0]
    assert argv[:5]==['/known/python','-B','-m','experiments.leaf_refinement.runner',phase]
    assert argv[argv.index('--config')+1]==str(config)
    assert argv[-2:]==['--config-sha256','b'*64]
    assert kw['cwd']==root and 'shell' not in kw
