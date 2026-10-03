import pytest


def test_incomplete_fit_has_failure_exit_code(monkeypatch):
    from experiments.leaf_reference import investigator_cli, investigator_train
    monkeypatch.setattr(investigator_train,'fit_investigator',lambda *a,**k:{'complete':False})
    with pytest.raises(SystemExit) as error:
        investigator_cli.main(['fit','source','out','--encoder','weights','--minutes','1'])
    assert error.value.code==3


@pytest.mark.parametrize('minutes',['-1','nan','inf'])
def test_invalid_deadline_refuses_before_fit(monkeypatch,minutes):
    from experiments.leaf_reference import investigator_cli, investigator_train
    monkeypatch.setattr(investigator_train,'fit_investigator',lambda *a,**k:pytest.fail('fit started'))
    with pytest.raises(SystemExit) as error:
        investigator_cli.main(['fit','source','out','--encoder','weights','--minutes',minutes])
    assert error.value.code==2
