"""Generated resource/schema checks; these values are not rental authorization."""
import importlib
import math

import pytest

from tests.leaf_dino_followup._support.runner import resource


def api():
    return importlib.import_module('experiments.leaf_dino_followup.runner')


def test_exact_queue_duration_and_original_resource_clock():
    r=resource()
    assert api().total_seconds(r)==2400
    assert api().resource_stop(r,1000,remaining=2400)==9900
    assert api().resource_stop(r,9000,remaining=100)==9900
    with pytest.raises(ValueError): api().resource_stop(r,9000,remaining=2400)


@pytest.mark.parametrize('bad',['missing','extra','zero','nan','bool','ceiling','reserve','prior','cost','deadline'])
def test_missing_or_unsafe_resource_values_refuse(bad):
    r=resource()
    if bad=='missing': r.pop('prediction_seconds')
    if bad=='extra': r['retry_seconds']=1
    if bad=='zero': r['cpu_seconds']=0
    if bad=='nan': r['fit_seconds']=math.nan
    if bad=='bool': r['profile_seconds']=True
    if bad=='ceiling': r['cumulative_ceiling']='301'
    if bad=='reserve': r['reserve']='119'
    if bad=='prior': r['observed_spend']='0'
    if bad=='cost': r['hourly_rate']='1000'
    if bad=='deadline': r['deadline']=1500
    with pytest.raises(ValueError): api().resource_stop(r,1000,remaining=2400)


def test_budget_does_not_depend_on_ambient_decimal_precision():
    import decimal
    with decimal.localcontext() as context:
        context.prec=2
        assert api().resource_stop(resource(),1000,remaining=2400)==9900
