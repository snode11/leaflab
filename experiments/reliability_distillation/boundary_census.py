"""Decoded fixture evidence around GENERATED accounting; native gate never run."""
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import ReliabilityError
from .local_inputs import KIND, FixtureReceipt, PreparedPixels


@dataclass(frozen=True)
class BoundaryEvidence:
    receipt: FixtureReceipt
    sample_id: str
    frame_id: str
    observation_id: str
    pixels: PreparedPixels
    capture_kind: str = 'injected_fixture'


@dataclass(frozen=True)
class BoundaryReport:
    census_id: str
    manifest_id: str
    pixel_operations: int
    checkpoint_boundary_operations: int
    simulated_capture_count: int
    accounting: object
    fixture_evidence_ids: tuple[str, ...]
    schema_version: int = 1
    evidence_kind: str = KIND
    real_specialist_operations: int = 0
    native_gate: str = 'NOT RUN'
    scientific_support_met: bool = False

    def __post_init__(self):
        from .census import CensusReport
        counts=(self.pixel_operations,self.checkpoint_boundary_operations,
                self.simulated_capture_count,self.real_specialist_operations)
        if (type(self.schema_version) is not int or self.schema_version != 1
                or self.evidence_kind != KIND or self.native_gate != 'NOT RUN'
                or self.scientific_support_met is not False
                or any(type(v) is not int or v < 0 for v in counts)
                or self.real_specialist_operations != 0
                or type(self.accounting) is not CensusReport
                or self.accounting.evidence_kind != 'generated'
                or self.census_id != self.accounting.census_id
                or self.manifest_id != self.accounting.manifest_id
                or type(self.fixture_evidence_ids) is not tuple
                or any(type(v) is not str for v in self.fixture_evidence_ids)
                or self.fixture_evidence_ids != tuple(sorted(set(self.fixture_evidence_ids)))
                or self.pixel_operations != len(self.fixture_evidence_ids)
                or self.simulated_capture_count != self.pixel_operations):
            raise ReliabilityError('closed fixture report required')
        successful_images=sum(self.accounting.totals[role]['ok_images']
                              for role in ('fit','tune'))
        if self.pixel_operations != successful_images:
            raise ReliabilityError('fixture witnesses must match successful accounting')

    @property
    def fixture_accounting(self):
        return self.accounting.to_dict()

    def to_dict(self):
        return dict(schema_version=self.schema_version,evidence_kind=self.evidence_kind,
                    census_id=self.census_id,manifest_id=self.manifest_id,
                    pixel_operations=self.pixel_operations,
                    checkpoint_boundary_operations=self.checkpoint_boundary_operations,
                    simulated_capture_count=self.simulated_capture_count,
                    real_specialist_operations=0,native_gate='NOT RUN',scientific_support_met=False,
                    fixture_accounting=self.fixture_accounting,
                    fixture_evidence_ids=list(self.fixture_evidence_ids))

    def __getitem__(self,key):
        return self.to_dict()[key]


def boundary_census(manifest, specs, terminals, *, profiles, observations, census_id,
                    fixture_receipts, boundary_evidence, checkpoint_boundary_operations=0):
    from .census import census
    # Accepted accounting validates containers/types before we access their fields.
    accounting = census(manifest, specs, terminals, profiles=profiles, observations=observations,
                        census_id=census_id)
    if type(fixture_receipts) is not dict or type(boundary_evidence) is not dict:
        raise ReliabilityError('fixture evidence maps required')
    expected = {r.sample_id: r for r in manifest.rows if r.role in ('fit', 'tune')}
    if not set(boundary_evidence) <= set(expected) or not set(fixture_receipts) <= set(expected):
        raise ReliabilityError('extra fixture evidence')
    checked = set()
    for t in terminals:
        if t.status != 'ok':
            continue
        row = expected.get(t.sample_id)
        evidence = boundary_evidence.get(t.sample_id)
        receipt = fixture_receipts.get(t.sample_id)
        if row is None or type(evidence) is not BoundaryEvidence or type(receipt) is not FixtureReceipt:
            raise ReliabilityError('decoded fixture evidence missing')
        if type(evidence.pixels) is not PreparedPixels:
            raise ReliabilityError('actual decoded fixture pixels required')
        pixels = replace(evidence.pixels)  # Revalidate finite arrays/frame/normalization.
        obs = observations.get(t.observation_id)
        if (obs is None or evidence.capture_kind != 'injected_fixture'
                or evidence.receipt != receipt or pixels.receipt != receipt
                or evidence.sample_id != row.sample_id or receipt.sample_id != row.sample_id
                or receipt.sha256 != row.content_sha256 or evidence.frame_id != pixels.frame_id
                or evidence.observation_id != t.observation_id
                or obs.frame != pixels.frame or n.observation_id(obs) != evidence.observation_id):
            raise ReliabilityError('fixture evidence binding mismatch')
        checked.add(t.sample_id)
    return BoundaryReport(census_id,manifest.manifest_id,len(checked),
                          checkpoint_boundary_operations,len(checked),accounting,tuple(sorted(checked)))


def fixture_context(directory):
    """Actual small PNGs, fake state/captures, no benchmark data or weights."""
    import hashlib
    import numpy as np
    from PIL import Image
    from .local_inputs import decode_fixture
    from .specialist import Capture, adapt_capture
    from .census import census_id_for
    from .normal_pool_boundary import validate_normal_pool
    categories = ('pcb1', 'pcb2', 'candle')
    rows, receipts = [], {}

    def row(sample, category, role, digest):
        return dict(sample_id=sample, source_relative_path=sample+'.png', content_sha256=digest,
                    official_split='train' if role in ('bank', 'score_reference') else 'test',
                    category=category, label=0 if role in ('bank', 'score_reference') else 1,
                    original_group_ids=[], component_id=sample, alias_ids=[], role=role)

    for category in categories:
        for sample, role in [(category+'-bank','bank')] + [
                (f'{category}-ref-{i:03}','score_reference') for i in range(100)]:
            rows.append(row(sample,category,role,hashlib.sha256(sample.encode()).hexdigest()))
    for i, (category, role) in enumerate(zip(categories, ('fit','fit','tune'))):
        sample=f'query-{i}'
        path=directory/(sample+'.png')
        Image.new('RGB',(301,199),(255,0,128+i)).save(path)
        payload=path.read_bytes()
        digest=hashlib.sha256(payload).hexdigest()
        receipts[sample]=FixtureReceipt(KIND,'fixture-'+sample,sample,digest,len(payload))
        rows.append(row(sample,category,role,digest))
    state_digest=hashlib.sha256(b'BOUNDARY-NOT-PRETRAINED-STATE').hexdigest()
    document=dict(schema_version=1,source_id='boundary-fixture-not-assets',source_revision='a'*40,
                  source_csv_sha256=hashlib.sha256(b'fixture-membership').hexdigest(),
                  licence_record_id='fixture-not-rights',admission_record_id='fixture-not-admitted',
                  grouping_version='known-links-v1',allocation_version='fixture-only-v1',allocation_seed=17,
                  rows=sorted(rows,key=lambda r:r['sample_id']))
    document['manifest_id']=n.canonical_digest(document)
    manifest=n.validate_role_manifest(document)
    specs, profiles = [], {}
    for category in categories:
        spec=n.make_profile_spec(manifest,category=category,checkpoint_record_id='fixture-state',
                                 checkpoint_sha256=state_digest)
        scores=tuple(n.NormalScoreRow(r.component_id,r.sample_id,spec.profile_id,spec.bank_id,
                                     spec.specialist_id,spec.preprocessing_id,spec.backend_id,float(i))
                     for i,r in enumerate(spec.score_representatives))
        bank=dict(evidence_kind=KIND,manifest_id=manifest.manifest_id,profile_id=spec.profile_id,
                  bank_id=spec.bank_id,backend_id=spec.backend_id,bank_member_ids=list(spec.bank_member_ids),
                  bank_component_ids=list(spec.bank_component_ids),index_available=False)
        profiles[spec.profile_id]=validate_normal_pool(manifest,spec,scores,bank_receipt=bank).profile
        specs.append(spec)
    specs=tuple(specs)
    cid=census_id_for(manifest,specs)
    observations, evidence, terminals = {}, {}, []
    for row in manifest.rows:
        if row.role not in ('fit','tune'):
            continue
        p=decode_fixture(directory/row.source_relative_path,receipts[row.sample_id],row)
        spec=next(s for s in specs if s.category==row.category)
        capture=Capture(np.zeros((784,1024),dtype=np.float32),(28,28),np.zeros(784),0.)
        env=adapt_capture(row,profiles[spec.profile_id],p.frame,capture,manifest=manifest,spec=spec)
        oid=n.observation_id(env)
        observations[oid]=env
        evidence[row.sample_id]=BoundaryEvidence(p.receipt,row.sample_id,p.frame_id,oid,p)
        terminals.append(n.TerminalAttempt(1,cid,row.sample_id,row.component_id,row.category,row.role,
                         manifest.manifest_id,spec.profile_id,spec.specialist_id,spec.bank_id,
                         spec.preprocessing_id,spec.backend_id,'ok',None,oid,0.,0,row.label,1))
    return manifest,specs,profiles,observations,cid,tuple(terminals),receipts,evidence


def run_fixture_boundary(output):
    import hashlib
    import numpy as np
    from .checkpoint_boundary import load_checkpoint_fixture
    from leaflab.reliability.runtime import write_json
    if (not isinstance(output,Path) or not output.is_absolute() or output.exists() or output.is_symlink()
            or output.parent.resolve() != output.parent or not output.parent.is_dir()):
        raise ReliabilityError('new absolute fixture output required')
    output.mkdir(mode=0o700)
    m,s,p,o,cid,t,receipts,evidence=fixture_context(output)
    state_path=output/'state.bin'
    payload=b'BOUNDARY-NOT-PRETRAINED-STATE'
    state_path.write_bytes(payload)
    receipt=FixtureReceipt(KIND,'fixture-state','fixture-state',hashlib.sha256(payload).hexdigest(),len(payload))

    def read_state(stream, *, map_location, weights_only):
        if stream.read()!=payload or map_location!='cpu' or weights_only is not True:
            raise ReliabilityError('restricted fixture load intent mismatch')
        return {'fc.weight':np.zeros((1000,2),dtype=np.float32)}

    class FixtureModel:
        def state_dict(self):
            return {'fc.weight':np.zeros((1000,2),dtype=np.float32)}

        def load_state_dict(self,state,*,strict):
            if not strict:
                raise ReliabilityError('strict fixture load required')

    def model_factory(*,backbone,weights):
        if backbone!='wide_resnet50_2' or weights is not None:
            raise ReliabilityError('fixture constructor mismatch')
        return FixtureModel()

    load_checkpoint_fixture(state_path,receipt,s[0],read_state=read_state,model_factory=model_factory)
    report=boundary_census(m,s,t,profiles=p,observations=o,census_id=cid,
                           fixture_receipts=receipts,boundary_evidence=evidence,
                           checkpoint_boundary_operations=1)
    documents={'report.json':report.to_dict(),'manifest.json':n.to_document(m),
               'profiles.json':[n.to_document(x) for x in s],
               'reference_profiles.json':{k:asdict(v) for k,v in p.items()},
               'observations.json':{k:n.to_document(v) for k,v in o.items()},
               'terminals.json':[n.to_document(x) for x in t],
               'fixture_evidence.json':{k:dict(receipt=vars(v.receipt),frame=n.to_document(v.pixels.frame),
                                           frame_id=v.frame_id,observation_id=v.observation_id,
                                           capture_kind=v.capture_kind) for k,v in evidence.items()}}
    for name,value in documents.items():
        write_json(output/name,value)
    hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(output.iterdir()) if f.is_file()}
    write_json(output/'receipt.json',dict(evidence_kind=KIND,native_gate='NOT RUN',production_admitted=False,
                                        scientific_support_met=False,file_sha256s=hashes))
    return report


def main(argv=None):
    import argparse
    parser=argparse.ArgumentParser(description='FIXTURE ONLY — native gate NOT RUN')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        run_fixture_boundary(args.output)
    except (ReliabilityError,OSError):
        print('Fixture boundary refused or publication incomplete; preserve output')
        return 2
    print('FIXTURE ONLY — native gate NOT RUN')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
