from pathlib import Path
from types import MappingProxyType
import hashlib
import pytest

from tests.leaf_second_opinion._support import trusted_native_exchange


class TrustedContext:
    """Test-only stand-in for B's authenticated continuing parent, never a CLI bypass."""
    def __init__(self, root, admission, collection):
        self.output_root=Path(root); self.collection_root=Path(root)/'collection'
        self.identity=MappingProxyType(dict(run_id='1'*64,run_uuid='12345678-1234-4234-8234-123456789abc',
            manifest_sha256='1'*64,approval_sha256='2'*64,package_sha256='3'*64,
            admission_sha256=admission.admission_sha256,profile_sha256=admission.profile_sha256,
            clock_domain='generated-parent',host={'synthetic_test':True}))
        self.started_monotonic=10.; self.deadline_monotonic=14410.; self.now=20.
        self.fits={}; self.publications={}; self.reserved={}; self.used=0
        self.cap=512*2**20; self.free=30*2**30

    def bind(self,collection):
        from dataclasses import replace
        from experiments.leaf_second_opinion.contracts import sha,canonical_bytes
        run_id=self.identity['run_id']
        return replace(collection,attempts=tuple(replace(r,run_id=run_id) for r in collection.attempts),
                       loads=tuple(replace(r,run_id=run_id) for r in collection.loads))

    def clock(self): return self.now

    def check_budget(self,incoming_bytes=0):
        if self.now >= self.deadline_monotonic: raise ValueError('deadline')
        if self.used+sum(v[0] for v in self.reserved.values())+incoming_bytes>self.cap: raise ValueError('cap')
        if self.free-incoming_bytes<15*2**30: raise ValueError('headroom')

    def validate_collection(self,a,c):
        self.check_budget()
        from experiments.leaf_second_opinion.contracts import sha,canonical_bytes
        return dict(collection_sha256=sha(canonical_bytes(c)),collection_ack=True,workers_reaped=True)

    def reserve_fit(self,i):
        self.check_budget()
        if i in self.fits or len(self.fits)>=252: raise ValueError('duplicate/limit')
        self.fits[i]=None

    def finish_fit(self,i,d): self.fits[i]=d

    def reserve_publication(self,p,size,d):
        self.check_budget(size)
        if p in self.publications or p in self.reserved: raise ValueError('no overwrite')
        self.reserved[p]=(size,d)

    def write_publication(self,p,chunks,*,size,sha256):
        raw=b''.join(chunks)
        assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha256
        self.publications[p]=raw
        return {'size':size,'sha256':sha256}

    def finish_publication(self,p,size,d):
        assert self.reserved.pop(p)==(size,d)
        self.used+=size


def test_native_analysis_parent_hooks_and_bounded_publication(tmp_path):
    from experiments.leaf_second_opinion.source_analysis import admit_native_analysis,run_source_analysis
    a,c=trusted_native_exchange(); context=TrustedContext(tmp_path,a,c); c=context.bind(c)
    verified=admit_native_analysis(a,c,context)
    receipt=run_source_analysis(verified,tmp_path,context=context)
    assert len(context.fits)==252 and all(context.fits.values())
    assert receipt['synthetic'] is False and receipt['writer_confirmed'] is False
    assert receipt['counts']['production']==6380
    assert list(context.publications)[-1]=='analysis/manifest.json'
    for path,raw in context.publications.items():
        assert all(len(line)+1<=65536 for line in raw.splitlines()),path
    with pytest.raises(ValueError):
        run_source_analysis(verified,tmp_path,context=context)


@pytest.mark.parametrize('defect',['expired','synthetic','partial','identity'])
def test_admission_refuses_before_fits(tmp_path,defect):
    from dataclasses import replace
    from experiments.leaf_second_opinion.source_analysis import admit_native_analysis
    a,c=trusted_native_exchange(); context=TrustedContext(tmp_path,a,c); c=context.bind(c)
    if defect=='expired': context.now=14411
    if defect=='synthetic': a=replace(a,synthetic=True)
    if defect=='partial': c=replace(c,status='partial')
    if defect=='identity': context.identity=dict(context.identity,admission_sha256='0'*64)
    with pytest.raises(ValueError): admit_native_analysis(a,c,context)
    assert not context.fits and not context.publications


@pytest.mark.parametrize('limit',['cap','headroom'])
def test_parent_rejects_publication_capacity(tmp_path,limit):
    from experiments.leaf_second_opinion.source_analysis import admit_native_analysis,run_source_analysis
    a,c=trusted_native_exchange(); context=TrustedContext(tmp_path,a,c); c=context.bind(c)
    if limit=='cap': context.cap=1
    else: context.free=15*2**30
    with pytest.raises(ValueError,match=limit):
        run_source_analysis(admit_native_analysis(a,c,context),tmp_path,context=context)
    assert 'analysis/manifest.json' not in context.publications
