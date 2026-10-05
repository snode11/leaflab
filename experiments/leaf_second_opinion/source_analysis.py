"""Analysis under the continuing trusted parent; never a standalone native gate."""
from dataclasses import dataclass
from pathlib import Path
import hashlib

from .contracts import canonical_bytes, sha, require, plain, freeze, digest, finite
from .analysis_admission import admit_collection
from .features import build_feature_rows
from .selector import fit_selectors
from .evaluation import evaluate_policies
from .replay import replay_costs

RECORD_LIMIT=65536


@dataclass(frozen=True)
class VerifiedNativeAnalysis:
    data: object
    identity: object
    envelope: object
    parent: object


def _check_context(context):
    require(finite(context.started_monotonic) and finite(context.deadline_monotonic)
            and 0<context.deadline_monotonic-context.started_monotonic<=14400,
            'original study clock required')
    require(context.started_monotonic<=context.clock()<context.deadline_monotonic,'original deadline expired')
    context.check_budget()


def admit_native_analysis(admission,collection,context):
    _check_context(context)
    # Only B's continuing authenticated parent supplies this trust boundary.
    envelope=context.validate_collection(admission,collection)
    require(type(envelope) is dict and envelope,'authenticated collection envelope required')
    identity=plain(context.identity)
    require(admission.synthetic is False,'synthetic collection is not native')
    for key in ('manifest_sha256','approval_sha256','package_sha256','admission_sha256','profile_sha256'):
        require(digest(identity.get(key)),'native identity digest')
    require(identity['admission_sha256']==admission.admission_sha256
            and identity['profile_sha256']==admission.profile_sha256
            and identity.get('clock_domain'),'native identity conflict')
    data=admit_collection(admission,collection)
    require(all(r.run_id==identity.get('run_id') for r in data.production+data.cold),'native run identity')
    return VerifiedNativeAnalysis(data,freeze(identity),freeze(envelope),context)


def _chunks(records,context):
    for record in records():
        context.check_budget()
        raw=canonical_bytes(record)
        require(len(raw)<=RECORD_LIMIT,'publication record exceeds 64KiB')
        yield raw


def publish_records(path,records,context):
    hasher=hashlib.sha256(); size=0
    for raw in _chunks(records,context):
        size+=len(raw); hasher.update(raw)
    value=hasher.hexdigest()
    context.check_budget(incoming_bytes=size)
    context.reserve_publication(path,size,value)
    ack=context.write_publication(path,_chunks(records,context),size=size,sha256=value)
    require(type(ack) is dict and ack.get('size')==size and ack.get('sha256')==value,'publication ACK conflict')
    context.finish_publication(path,size,value)
    return dict(size=size,sha256=value)


def run_source_analysis(verified,output_root,*,context):
    require(type(verified) is VerifiedNativeAnalysis and verified.parent is context,'continuing parent required')
    require(Path(output_root).absolute()==Path(context.output_root).absolute(),'native output root conflict')
    fresh=admit_native_analysis(verified.data.admission,verified.data.collection,context)
    require(fresh.identity==verified.identity and fresh.envelope==verified.envelope,'changed native authority')
    rows=build_feature_rows(fresh.data)
    result=fit_selectors(rows,deadline=context.deadline_monotonic,clock=context.clock,
                         reserve_fit=context.reserve_fit,finish_fit=context.finish_fit)
    context.check_budget()
    evaluation=evaluate_policies(fresh.data,rows,result)
    context.check_budget()
    replay=replay_costs(fresh.data,evaluation['decisions'])
    context.check_budget()
    admission=fresh.data.admission
    outputs={}
    def publish(name,records):
        path='analysis/'+name
        outputs[path]=publish_records(path,records,context)
    header={k:v for k,v in plain(admission).items() if k not in ('source_items','fold_states')}
    publish('admission_header.json',lambda:iter((header,)))
    publish('source_items.jsonl',lambda:iter(admission.source_items))
    publish('fold_states.jsonl',lambda:iter(admission.fold_states))
    publish('features.jsonl',lambda:iter(rows))
    publish('fits.jsonl',lambda:iter(result.fits))
    publish('decisions.jsonl',lambda:iter(evaluation['decisions']))
    publish('metrics.jsonl',lambda:iter(evaluation['metrics']))
    publish('random_expectations.jsonl',lambda:iter(evaluation['random_expectations']))
    publish('random_summary.jsonl',lambda:iter(evaluation['random_summary']))
    publish('evaluation_header.json',lambda:iter(({k:v for k,v in evaluation.items()
        if k not in ('decisions','metrics','random_expectations','random_summary')},)))
    publish('cost_header.json',lambda:iter(({k:v for k,v in replay.items() if k!='policies'},)))
    publish('cost_policies.jsonl',lambda:({k:v for k,v in r.items() if k!='source_groups'} for r in replay['policies']))
    publish('cost_groups.jsonl',lambda:(dict(policy=r['policy'],budget=r['budget'],**g)
                                       for r in replay['policies'] for g in r['source_groups']))
    publish('report.json',lambda:iter((dict(exploratory=True,cached_ancestry_leakage=True,
        synthetic=False,bootstrap=None,cost_kind='estimated_component_replay',
        measured_routed_latency=False,scientific_success_gate=False,
        warning='Source development only; no confirmatory, clinical or app-promotion claim.'),)))
    require(len(result.fits)==252,'fixed fit count')
    receipt=dict(schema_version=1,phase='analysis_complete',synthetic=False,writer_confirmed=False,
        identity=plain(fresh.identity),collection_envelope=plain(fresh.envelope),
        collection_sha256=sha(canonical_bytes(fresh.data.collection)),
        started_monotonic=context.started_monotonic,deadline_monotonic=context.deadline_monotonic,
        counts=dict(images=580,production=6380,cold=9,fits=252),outputs=outputs)
    publish_records('analysis/manifest.json',lambda:iter((receipt,)),context)
    return receipt
