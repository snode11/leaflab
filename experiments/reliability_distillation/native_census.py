"""Native joins and full-denominator publication, with injected engineering tests.

Generated evidence never passes the real gate. Opaque failures stop work and
refuse publication; exception text is never a failure classifier or evidence.
The reviewed caller supplies receipts, execution release and resource records.
"""
from dataclasses import asdict, dataclass, replace
import hashlib
import os
from pathlib import Path

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import DEVELOPMENT, ReliabilityError
from .census import census_id_for, COUNTERS
from .native_admission import immutable_json, read_document, private_directory, CSV_REVISION, CSV_SHA256
from .native_assets import AssetReceipt, BackendAuthority, RuntimeBinding
from .native_backend import OperationEvidence


def validate_resources(record):
    fields={'record_id','review_record_id','storage_record_id','backup_record_id',
            'max_seconds','max_rss_bytes','max_evidence_bytes','min_free_bytes','max_images','max_patches'}
    if type(record) is not dict or set(record)!=fields:
        raise ReliabilityError('explicit reviewed resource envelope required')
    from leaflab.reliability.contracts import identifier
    for key in ('record_id','review_record_id','storage_record_id','backup_record_id'): identifier(record[key])
    for key in fields-{'record_id','review_record_id','storage_record_id','backup_record_id'}:
        if type(record[key]) is not int or record[key]<=0:
            raise ReliabilityError('positive reviewed resource bounds required')
    return record


@dataclass(frozen=True)
class CensusInputs:
    manifest: n.RoleManifest
    specs: tuple
    checkpoint_receipt: AssetReceipt
    checkpoint_path: Path
    assets: dict
    authorities: tuple
    code_revision: str
    admission_ledger_sha256: str
    resources: dict
    release: dict

    @property
    def expected_rows(self):
        return tuple(r for r in self.manifest.rows if r.role in ('fit','tune'))

    @property
    def census_id(self): return census_id_for(self.manifest,self.specs)

    @property
    def execution_phase(self): return self.authorities[0].runtime_binding.execution_phase

    def binding(self):
        return dict(manifest=n.to_document(self.manifest),specs=[n.to_document(s) for s in self.specs],
            checkpoint_receipt=self.checkpoint_receipt.to_dict(),
            assets={i:receipt.to_dict() for i,(_,receipt) in sorted(self.assets.items())},
            authorities=[a.to_dict() for a in self.authorities],code_revision=self.code_revision,
            admission_ledger_sha256=self.admission_ledger_sha256,resources=self.resources,release=self.release)


def validate_inputs(context, *, phase='run'):
    if type(context) is not CensusInputs: raise ReliabilityError('typed census inputs required')
    n._hex(context.code_revision,40); n._hex(context.admission_ledger_sha256)
    if type(context.manifest) is not n.RoleManifest or type(context.specs) is not tuple:
        raise ReliabilityError('frozen manifest/specs required')
    n.validate_role_manifest(n.to_document(context.manifest))
    if (context.manifest.source_revision!=CSV_REVISION or context.manifest.source_csv_sha256!=CSV_SHA256):
        raise ReliabilityError('pinned admission required')
    if (len(context.specs)!=6 or {s.category for s in context.specs}!=DEVELOPMENT
            or tuple(s.category for s in context.specs)!=tuple(sorted(DEVELOPMENT))):
        raise ReliabilityError('six ordered development profiles required')
    if type(context.checkpoint_receipt) is not AssetReceipt or replace(context.checkpoint_receipt).kind!='checkpoint':
        raise ReliabilityError('actual reviewed checkpoint receipt required')
    if type(context.authorities) is not tuple or len(context.authorities)!=len(context.specs):
        raise ReliabilityError('exact per-profile authority required')
    allowed=set()
    for spec,authority in zip(context.specs,context.authorities):
        n.validate_profile_spec(n.to_document(spec),context.manifest)
        if len(spec.score_representatives)<100: raise ReliabilityError('incomplete reference eligibility')
        if type(authority) is not BackendAuthority: raise ReliabilityError('reviewed authority required')
        for operation in ('load_checkpoint','prepare_image','build_bank','load_bank','score_reference','capture'):
            authority.require(operation,spec=spec,manifest=context.manifest)
        if (spec.checkpoint_record_id,spec.checkpoint_sha256,authority.checkpoint_receipt_sha256)!=(
                context.checkpoint_receipt.record_id,context.checkpoint_receipt.sha256,
                n.canonical_digest(context.checkpoint_receipt.to_dict())):
            raise ReliabilityError('checkpoint receipt/profile mismatch')
        ids=set(spec.bank_member_ids)|{r.sample_id for r in spec.score_representatives}|{
            r.sample_id for r in context.expected_rows if r.category==spec.category}
        for sample in ids: authority.require('prepare_image',sample_id=sample)
        allowed.update(ids)
    if len({n.canonical_digest(a.runtime_binding.to_dict()) for a in context.authorities})!=1:
        raise ReliabilityError('one exact runtime required')
    if type(context.assets) is not dict or set(context.assets)!=allowed:
        raise ReliabilityError('exact permitted asset membership required')
    rows={r.sample_id:r for r in context.manifest.rows}
    for sample,value in context.assets.items():
        if type(value) is not tuple or len(value)!=2: raise ReliabilityError('asset path/receipt pair required')
        path,receipt=value
        if (not isinstance(path,Path) or not path.is_absolute() or '..' in path.parts
                or type(receipt) is not AssetReceipt or replace(receipt).kind!='image'
                or receipt.sha256!=rows[sample].content_sha256):
            raise ReliabilityError('asset/full row mismatch')
    if not isinstance(context.checkpoint_path,Path) or not context.checkpoint_path.is_absolute() or '..' in context.checkpoint_path.parts:
        raise ReliabilityError('absolute checkpoint location required')
    validate_resources(context.resources)
    release=context.release
    fields={'record_id','phase','execution_phase','census_id','manifest_id','runtime_sha256',
            'resource_sha256','native_numerical_gate'}
    if phase=='resource-profile': fields.add('sample_ids')
    if type(release) is not dict or set(release)!=fields:
        raise ReliabilityError('explicit reviewed execution release required')
    from leaflab.reliability.contracts import identifier
    identifier(release['record_id'])
    expected=dict(phase=phase,execution_phase=context.execution_phase,census_id=context.census_id,
        manifest_id=context.manifest.manifest_id,
        runtime_sha256=n.canonical_digest(context.authorities[0].runtime_binding.to_dict()),
        resource_sha256=n.canonical_digest(context.resources))
    if any(release[k]!=v or type(release[k]) is not type(v) for k,v in expected.items()):
        raise ReliabilityError('execution release/input mismatch')
    if release['native_numerical_gate']!=('PASS' if context.execution_phase=='native_cpu' else 'NOT RUN'):
        raise ReliabilityError('numerical closure prerequisite missing')
    work_ids=set(context.assets)
    if phase=='resource-profile':
        sample_ids=release['sample_ids']
        normal_ids={r.sample_id for r in context.manifest.rows if r.category in DEVELOPMENT
                    and r.role in ('bank','score_reference')}
        if (type(sample_ids) is not list or not sample_ids or len(set(sample_ids))!=len(sample_ids)
                or not set(sample_ids)<=normal_ids or not set(sample_ids)<=set(context.assets)):
            raise ReliabilityError('reviewed finite development normal membership required')
        work_ids=set(sample_ids)
    if (len(work_ids)>context.resources['max_images'] or 784*len(work_ids)>context.resources['max_patches']):
        raise ReliabilityError('reviewed workload bound exceeded')
    return context


def reconstruct(manifest,specs,terminals,*,profiles,observations,census_id,execution_phase):
    """Pure accounting is not native authentication and cannot publish support."""
    if execution_phase not in ('generated_injected','native_cpu'):
        raise ReliabilityError('explicit census evidence phase required')
    if census_id!=census_id_for(manifest,specs) or type(terminals) is not tuple:
        raise ReliabilityError('frozen census identity/terminals required')
    by_category={s.category:s for s in specs}
    for spec in specs:
        if spec.profile_id in profiles: n.validate_profile_binding(spec,profiles[spec.profile_id],manifest)
    expected={r.sample_id:r for r in manifest.rows if r.role in ('fit','tune')}
    indexed={}
    for terminal in terminals:
        if (type(terminal) is not n.TerminalAttempt or terminal.sample_id not in expected
                or terminal.sample_id in indexed): raise ReliabilityError('duplicate/extra terminal')
        row=expected[terminal.sample_id];spec=by_category[row.category]
        profile=profiles.get(spec.profile_id)
        if profile is None: raise ReliabilityError('terminal compiled profile missing')
        env=observations.get(terminal.observation_id) if terminal.status=='ok' else None
        indexed[row.sample_id]=n.validate_terminal(n.to_document(terminal),census_id=census_id,
            manifest=manifest,spec=spec,profile=profile,observation=env)
    counters=[];error_categories=set()
    for role,category in sorted({(r.role,r.category) for r in expected.values()}):
        subset=[r for r in expected.values() if (r.role,r.category)==(role,category)]
        counter={key:0 for key in COUNTERS}
        counter.update(role=role,category=category,expected_images=len(subset),missing_images=0,
                       false_positive_images=0,false_negative_images=0)
        groups={}
        for row in subset:
            groups.setdefault(row.component_id,[]).append(row.sample_id)
            t=indexed.get(row.sample_id)
            if t is None: counter['missing_images']+=1;continue
            counter['terminal_images']+=1
            if t.status=='ok':
                counter['ok_images']+=1;counter['error_images' if t.error else 'correct_images']+=1
                if t.error: counter['false_positive_images' if t.reference_label==0 else 'false_negative_images']+=1
            else:
                counter[{'failed':'failed_images','unavailable':'unavailable_images','invalid_input':'invalid_images'}[t.status]]+=1
        counter['expected_components']=len(groups)
        for ids in groups.values():
            members=[indexed.get(i) for i in ids]
            complete=all(t is not None and t.status=='ok' for t in members)
            errors=sum(t.error for t in members if t is not None and t.status=='ok')
            counter['complete_components' if complete else 'incomplete_components']+=1
            if complete and errors: counter['error_components']+=1;error_categories.add(category)
            if not complete: counter['observed_errors_in_incomplete_components']+=errors
        counters.append(counter)
    keys=COUNTERS+('missing_images','false_positive_images','false_negative_images')
    totals={role:{key:sum(c[key] for c in counters if c['role']==role) for key in keys} for role in ('fit','tune')}
    missing=sorted(expected.keys()-indexed.keys())
    complete=(not missing and all(t.status=='ok' for t in indexed.values())
              and all(s.profile_id in profiles for s in specs))
    minima=(totals['fit']['error_components']>=50 and totals['tune']['error_components']>=20
            and len(error_categories)>=3)
    return dict(schema_version=1,census_id=census_id,manifest_id=manifest.manifest_id,
        execution_phase=execution_phase,expected_membership=[dict(sample_id=r.sample_id,
            component_id=r.component_id,category=r.category,role=r.role,label=r.label) for r in expected.values()],
        component_membership={c:sorted(r.sample_id for r in expected.values() if r.component_id==c)
            for c in sorted({r.component_id for r in expected.values()})},
        terminals=[n.to_document(indexed[i]) for i in sorted(indexed)],rows=counters,totals=totals,
        missing_ids=missing,error_categories=sorted(error_categories),minima_observed=minima,
        technical_complete=complete,scientific_support_met=False,real_census_gate='NOT RUN',
        valid_scientific_publication=False,fine_cause_counts='not_observed' if complete else 'unidentifiable',
        outcome=('generated_technical_complete' if execution_phase=='generated_injected' else
                 'native_accounting_complete') if complete else 'INCOMPLETE')


@dataclass(frozen=True)
class ProfileResult:
    profile: object
    normal_scores: tuple
    operation: OperationEvidence
    bank_receipt_id: str
    bank_receipt_sha256: str


@dataclass(frozen=True)
class QueryResult:
    observation: n.ObservationEnvelope
    operation: OperationEvidence


def _operation(operation,context,spec,authority,frames,kind,bank_id):
    if type(operation) is not OperationEvidence: raise ReliabilityError('authentic operation evidence required')
    replace(operation)
    if (operation.spec,operation.authority,operation.manifest,operation.runtime_binding,
            operation.execution_phase,operation.bank_receipt_id,operation.frames)!=(
            spec,authority,context.manifest,authority.runtime_binding,context.execution_phase,bank_id,frames):
        raise ReliabilityError('actual operation/input/frame/bank mismatch')
    if dict(operation.operation_counts).get(kind)!=len(frames):
        raise ReliabilityError('actual operation/count mismatch')


def _profile_result(result,context,spec,authority):
    if type(result) is not ProfileResult or type(result.normal_scores) is not tuple:
        raise ReliabilityError('complete profile evidence required')
    n._hex(result.bank_receipt_id);n._hex(result.bank_receipt_sha256)
    compiled=n.compile_profile(spec,result.normal_scores,context.manifest)
    if result.profile!=compiled: raise ReliabilityError('actual reference score/profile mismatch')
    frames=result.operation.frames
    if tuple(f.sample_id for f in frames)!=tuple(r.sample_id for r in spec.score_representatives):
        raise ReliabilityError('ordered complete reference frames required')
    _operation(result.operation,context,spec,authority,frames,'score_reference',result.bank_receipt_id)
    return result


def _decode_operation(doc,context,spec,authority):
    if type(doc) is not dict: raise ReliabilityError('operation document required')
    try:
        op=OperationEvidence(spec,authority,context.manifest,doc['bank_receipt_id'],
            RuntimeBinding(**doc['runtime_binding']),doc['execution_phase'],
            tuple(n.decode_frame(f) for f in doc['frames']),tuple(sorted(doc['operation_counts'].items())),
            doc['kernel_config_sha256'],doc['loader_torch_version'],doc['loader_torchvision_version'],
            doc['projection_torch_version'],doc['projection_numpy_version'])
    except (KeyError,TypeError,ValueError): raise ReliabilityError('invalid retained operation') from None
    if n.canonical_digest(op.to_dict())!=n.canonical_digest(doc):
        raise ReliabilityError('retained operation content mismatch')
    return op


def _profile_wire(result):
    return dict(normal_scores=[n.to_document(r) for r in result.normal_scores],
                operation=result.operation.to_dict(),bank_receipt_id=result.bank_receipt_id,
                bank_receipt_sha256=result.bank_receipt_sha256)


def _decode_profile(doc,context,spec,authority):
    if type(doc) is not dict or set(doc)!={'normal_scores','operation','bank_receipt_id','bank_receipt_sha256'}:
        raise ReliabilityError('closed retained profile required')
    try: scores=tuple(n.NormalScoreRow(**row) for row in doc['normal_scores'])
    except (TypeError,KeyError): raise ReliabilityError('invalid retained reference rows') from None
    result=ProfileResult(n.compile_profile(spec,scores,context.manifest),scores,
        _decode_operation(doc['operation'],context,spec,authority),doc['bank_receipt_id'],doc['bank_receipt_sha256'])
    return _profile_result(result,context,spec,authority)


class NativeOperations:
    """Thin lazy calls to the existing descriptor/asset/bank safety machinery."""
    def __init__(self): self.backend=None

    def _pixels(self,context,row,spec,authority):
        from .native_assets import prepare_native_rgb
        path,receipt=context.assets[row.sample_id]
        return prepare_native_rgb(path,receipt,row=row,spec=spec,authority=authority)

    def _backend(self,context,spec,authority,root,trusted_sha=None):
        # The analytic envelope is per category, not six resident model/banks.
        self.backend=None
        import gc
        gc.collect()
        from .native_assets import load_local_backbone
        from .native_bank import build_bank,load_bank
        from .native_backend import open_backend
        backbone=load_local_backbone(context.checkpoint_path,context.checkpoint_receipt,spec=spec,authority=authority)
        bank_root=root/('bank-'+spec.category)
        if trusted_sha is None:
            source={r.sample_id:r for r in context.manifest.rows}
            images=tuple(self._pixels(context,source[i],spec,authority) for i in spec.bank_member_ids)
            artifact=build_bank(bank_root,manifest=context.manifest,spec=spec,authority=authority,
                                backbone=backbone,prepared_images=images)
            trusted_sha=artifact.receipt_sha256
        bank=load_bank(bank_root,manifest=context.manifest,spec=spec,authority=authority,
                       trusted_receipt_sha256=trusted_sha)
        backend=open_backend(backbone=backbone,bank=bank,spec=spec,authority=authority)
        self.backend=backend
        return backend,trusted_sha

    def profile(self,context,spec,authority,root,resume):
        if resume is not None:
            # Retained query terminals are authenticated before any loader call.
            return _decode_profile(resume,context,spec,authority)
        from .native_backend import score_references_with_evidence
        backend,sha=self._backend(context,spec,authority,root)
        rows={r.sample_id:r for r in context.manifest.rows}
        images=tuple(self._pixels(context,rows[rep.sample_id],spec,authority) for rep in spec.score_representatives)
        scores,op=score_references_with_evidence(backend,images,manifest=context.manifest,spec=spec,authority=authority)
        return ProfileResult(n.compile_profile(spec,scores,context.manifest),scores,op,backend.bank.bank_receipt_id,sha)

    def query(self,context,row,spec,authority,profile_result):
        from .native_backend import capture_with_evidence
        from .specialist import PreprocessingIntent,adapt_capture
        backend=self.backend
        if backend is None or backend.spec!=spec:
            backend=None
            backend,_=self._backend(context,spec,authority,self.root,profile_result.bank_receipt_sha256)
        if backend.bank.bank_receipt_id!=profile_result.bank_receipt_id:
            raise ReliabilityError('loaded bank/retained profile mismatch')
        pixels=self._pixels(context,row,spec,authority)
        capture,operation=capture_with_evidence(backend,pixels,manifest=context.manifest,
            preprocessing=PreprocessingIntent(spec.preprocessing_id,pixels.frame_id))
        env=adapt_capture(row,profile_result.profile,pixels.frame,capture,manifest=context.manifest,spec=spec)
        return QueryResult(env,operation)


def _name(sample): return 'query-'+hashlib.sha256(sample.encode()).hexdigest()+'.json'


def _terminal(context,row,spec,*,observation=None,failed_backend=False):
    out=observation.output if observation is not None else None
    return n.TerminalAttempt(1,context.census_id,row.sample_id,row.component_id,row.category,row.role,
        context.manifest.manifest_id,spec.profile_id,spec.specialist_id,spec.bank_id,spec.preprocessing_id,
        spec.backend_id,'failed' if failed_backend else 'ok','backend' if failed_backend else None,
        n.observation_id(observation) if observation is not None else None,
        out.raw_score if out else None,out.decision if out else None,row.label,
        int(out.decision!=row.label) if out else None)


def _validate_query(result,context,row,spec,authority,profile_result):
    if type(result) is not QueryResult: raise ReliabilityError('actual query evidence required')
    env=n.validate_observation(n.to_document(result.observation),manifest=context.manifest,
        spec=spec,profile=profile_result.profile)
    if env.frame.sample_id!=row.sample_id: raise ReliabilityError('query sample mismatch')
    _operation(result.operation,context,spec,authority,(env.frame,),'capture',profile_result.bank_receipt_id)
    return env


def _read_query(doc,context,row,spec,authority,profile_result):
    if type(doc) is not dict or set(doc)!={'terminal','observation','operation','record_id'}:
        raise ReliabilityError('closed retained query required')
    core={k:v for k,v in doc.items() if k!='record_id'}
    if n.canonical_digest(core)!=doc['record_id']: raise ReliabilityError('query content identity mismatch')
    if doc['observation'] is None:
        t=n.validate_terminal(doc['terminal'],census_id=context.census_id,manifest=context.manifest,
            spec=spec,profile=profile_result.profile,observation=None)
        if (t.sample_id!=row.sample_id or t.status!='failed' or t.failure_code!='backend'
                or doc['operation'] is not None):
            raise ReliabilityError('unsupported retained failure boundary')
        return t,None
    env=n.validate_observation(doc['observation'],manifest=context.manifest,spec=spec,profile=profile_result.profile)
    op=_decode_operation(doc['operation'],context,spec,authority)
    _validate_query(QueryResult(env,op),context,row,spec,authority,profile_result)
    terminal=n.validate_terminal(doc['terminal'],census_id=context.census_id,manifest=context.manifest,
        spec=spec,profile=profile_result.profile,observation=env)
    if terminal.sample_id!=row.sample_id: raise ReliabilityError('retained query ID mismatch')
    return terminal,env


def _retained(context,output):
    profiles={};results={};terminals=[];observations={}
    expected_names={_name(r.sample_id) for r in context.expected_rows}
    for name in os.listdir(output):
        if name.startswith('query-') and name not in expected_names:
            raise ReliabilityError('extra retained query evidence')
    for spec,authority in zip(context.specs,context.authorities):
        name='profile-'+spec.category+'.json'
        if (output/name).exists():
            result=_decode_profile(read_document(output,name),context,spec,authority)
            results[spec.category]=result;profiles[spec.profile_id]=result.profile
    bound={s.category:(s,a) for s,a in zip(context.specs,context.authorities)}
    for row in context.expected_rows:
        name=_name(row.sample_id)
        if (output/name).exists():
            spec,authority=bound[row.category]
            if row.category not in results: raise ReliabilityError('query without retained profile')
            t,env=_read_query(read_document(output,name),context,row,spec,authority,results[row.category])
            terminals.append(t)
            if env is not None: observations[n.observation_id(env)]=env
    return profiles,results,terminals,observations


def retained_accounting(context,output):
    """Read-only recovery after process stop; never loads a model or rescores."""
    validate_inputs(context)
    if not (output/'inputs.json').exists():
        return reconstruct(context.manifest,context.specs,(),profiles={},observations={},
                           census_id=context.census_id,execution_phase=context.execution_phase)
    stored=read_document(output,'inputs.json')
    expected=dict(input_id=n.canonical_digest(context.binding()),binding=context.binding())
    if n.canonical_digest(stored)!=n.canonical_digest(expected):
        raise ReliabilityError('retained input conflict')
    profiles,_,terminals,observations=_retained(context,output)
    report=reconstruct(context.manifest,context.specs,tuple(terminals),profiles=profiles,
        observations=observations,census_id=context.census_id,execution_phase=context.execution_phase)
    if any(t.status!='ok' for t in terminals):
        report.update(outcome='REFUSED',fine_cause_counts='unidentifiable')
        return report
    if (output/'completion.json').exists():
        candidate=_report(context,profiles,observations,terminals,[],False,False)
        if read_document(output,'completion.json')!=_completion(output,context,candidate):
            raise ReliabilityError('completed evidence conflict')
        return candidate
    return report


def run_native_census(context,output,*,operations=None,guard=None):
    """One serial worker; completed resume authenticates all evidence before work."""
    validate_inputs(context)
    if operations is not None and context.execution_phase!='generated_injected':
        raise ReliabilityError('injected operations cannot become native evidence')
    if operations is None and context.execution_phase!='native_cpu':
        raise ReliabilityError('generated evidence requires injected operations')
    if operations is None and guard is None and not (output/'completion.json').exists():
        raise ReliabilityError('native work requires finite controller guard')
    binding=context.binding();binding_id=n.canonical_digest(binding)
    immutable_json(output,'inputs.json',dict(input_id=binding_id,binding=binding))
    if (output/'refusal.json').exists() or (output/'controller-refusal.json').exists():
        raise ReliabilityError('fatal refusal requires Main disposition')
    ops=operations if operations is not None else NativeOperations()
    if isinstance(ops,NativeOperations): ops.root=output
    profiles={};results={};terminals=[];observations={};diagnostics=[];refused=False;interrupted=False
    active_query_id=None
    specs={s.category:(s,a) for s,a in zip(context.specs,context.authorities)}
    def check_guard():
        if guard is not None: guard()
    try:
        # Authenticate ALL retained evidence before resuming any native work.
        profiles,results,terminals,observations=_retained(context,output)
        if any(t.status!='ok' for t in terminals):
            raise ReliabilityError('retained opaque refusal requires Main disposition')
        if (output/'completion.json').exists():
            saved=read_document(output,'completion.json')
            report=_report(context,profiles,observations,terminals,diagnostics,False,False)
            expected=_completion(output,context,report)
            if saved!=expected: raise ReliabilityError('completed evidence conflict')
            return report
        from .specialist import CaptureFailure
        for spec,authority in zip(context.specs,context.authorities):
            if spec.category in results: continue
            check_guard()
            result=_profile_result(ops.profile(context,spec,authority,output,None),context,spec,authority)
            immutable_json(output,'profile-'+spec.category+'.json',_profile_wire(result))
            results[spec.category]=result;profiles[spec.profile_id]=result.profile
        done={t.sample_id for t in terminals}
        for row in context.expected_rows:
            active_query_id=None
            if row.sample_id in done: continue
            check_guard();spec,authority=specs[row.category]
            active_query_id=row.sample_id
            try: result=ops.query(context,row,spec,authority,results[row.category])
            except CaptureFailure:
                t=_terminal(context,row,spec,failed_backend=True);terminals.append(t)
                core=dict(terminal=n.to_document(t),observation=None,operation=None)
                immutable_json(output,_name(row.sample_id),dict(core,record_id=n.canonical_digest(core)))
                diagnostics.append(dict(sample_id=row.sample_id,boundary='opaque_capture',observed_code='backend'))
                refused=True;break
            env=_validate_query(result,context,row,spec,authority,results[row.category])
            t=_terminal(context,row,spec,observation=env)
            n.validate_terminal(n.to_document(t),census_id=context.census_id,manifest=context.manifest,
                spec=spec,profile=results[row.category].profile,observation=env)
            core=dict(terminal=n.to_document(t),observation=n.to_document(env),operation=result.operation.to_dict())
            immutable_json(output,_name(row.sample_id),dict(core,record_id=n.canonical_digest(core)))
            terminals.append(t);observations[n.observation_id(env)]=env
        active_query_id=None
        check_guard()
    except (KeyboardInterrupt,InterruptedError):
        interrupted=True;diagnostics.append(dict(boundary='interruption',observed_code='interrupted'))
    except Exception:
        # This catches opaque image/profile/identity boundaries WITHOUT text guesses.
        refused=True
        diagnostic=dict(boundary='opaque_or_integrity',observed_code='unidentifiable')
        if active_query_id is not None: diagnostic['sample_id']=active_query_id
        diagnostics.append(diagnostic)
    report=_report(context,profiles,observations,terminals,diagnostics,refused,interrupted)
    if refused:
        immutable_json(output,'refusal.json',dict(input_id=binding_id,report=report))
    elif report['technical_complete'] and not interrupted:
        immutable_json(output,'completion.json',_completion(output,context,report))
    else:
        immutable_json(output,'interruption-'+n.canonical_digest(report)+'.json',dict(input_id=binding_id,report=report))
    return report


def _report(context,profiles,observations,terminals,diagnostics,refused,interrupted):
    report=reconstruct(context.manifest,context.specs,tuple(terminals),profiles=profiles,
        observations=observations,census_id=context.census_id,execution_phase=context.execution_phase)
    report.update(input_id=n.canonical_digest(context.binding()),diagnostics=diagnostics)
    if refused:
        report.update(outcome='REFUSED',valid_scientific_publication=False,fine_cause_counts='unidentifiable')
    elif interrupted:
        report.update(outcome='INCOMPLETE',valid_scientific_publication=False)
    elif report['technical_complete'] and context.execution_phase=='native_cpu':
        support=report['minima_observed']
        report.update(outcome='COMPLETE_SUPPORT_MET' if support else 'COMPLETE_INSUFFICIENT_SUPPORT',
            scientific_support_met=support,real_census_gate='PASS' if support else 'INSUFFICIENT_SUPPORT',
            valid_scientific_publication=True)
    return report


def _completion(output,context,report):
    names=['inputs.json']+['profile-'+s.category+'.json' for s in context.specs]
    names.extend(_name(r.sample_id) for r in context.expected_rows)
    # Read safe documents and digest canonical CONTENT, not a guessed filename hash.
    hashes={name:n.canonical_digest(read_document(output,name)) for name in sorted(names)}
    return dict(schema_version=1,input_id=n.canonical_digest(context.binding()),report=report,output_digests=hashes)
