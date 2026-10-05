import math
import pytest


def test_feature_order_and_control_reference():
    from experiments.leaf_second_opinion.features import feature_names, feature_vector
    compact = ((.6,.3,.1), (.5,.4,.1), (.1,.8,.1), (.7,.2,.1), (.5,.4,.1))
    dino = ((.2,.7,.1),) * 5
    assert [len(feature_names(s)) for s in ('S','S+D+A','S+T','S+D+A+T')] == [3,7,17,21]
    full = feature_vector(compact, dino, 'S+D+A+T')
    assert full[:3] == pytest.approx((.6,.3,-sum(p*math.log(p) for p in compact[0])))
    assert full[6] == 1
    assert full[7:14] == pytest.approx((.1,.4,1,.2,0,0,0))
    assert full[14:] == (0,0,0,0,0,0,0)


@pytest.mark.parametrize('status', ['invalid','failed'])
def test_terminal_fallback_targets(status):
    from experiments.leaf_second_opinion.features import learning_targets
    assert learning_targets('a','b',None,status) == (0,0,1)
    assert learning_targets('a','a',None,status) == (0,0,0)


def test_unknown_not_a_fallback():
    from experiments.leaf_second_opinion.features import learning_targets
    with pytest.raises(ValueError):
        learning_targets('a','b',None,'unknown')


def test_help_harm_and_binary_columns():
    from experiments.leaf_second_opinion.features import learning_targets, binary_columns
    assert learning_targets('a','b','a','valid') == (1,0,1)
    assert learning_targets('a','a','b','valid') == (0,1,0)
    assert binary_columns('S+D+A+T') == (6,9,11,13,16,18,20)


@pytest.mark.parametrize('probabilities', [(True,0,0),(float('nan'),0,0),(.8,.2,.1)])
def test_probabilities_not_repaired(probabilities):
    from experiments.leaf_second_opinion.features import feature_vector
    with pytest.raises(ValueError):
        feature_vector((probabilities,)*5,((.8,.1,.1),)*5,'S')


def test_probability_tolerances_and_first_maximum():
    from experiments.leaf_second_opinion.features import feature_vector, argmax
    assert argmax((.5,.5,0)) == 0
    feature_vector(((.5,.5,5e-6),)*5,((.5,.5,0),)*5,'S')
    with pytest.raises(ValueError):
        feature_vector(((.5,.5,0),)*5,((.5,.5,5e-6),)*5,'S')
