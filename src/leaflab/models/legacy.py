"""Fixed legacy entry point rooted in an explicitly trusted local checkout."""
import hashlib
import importlib
import importlib.abc
import importlib.machinery
import importlib.util
from pathlib import Path
import re
import sys

from leaflab.inference.contracts import ConfigurationError, OutputError, canonical

# Only modules admitted here may be reused. Never evict someone else's cache.
_ADMITTED = {}
CHECKPOINTS = {
    'compact': 'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad',
    'dino': '316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6',
}
DECODERS = {
    'compact': 'experiments.leaf_reference.investigator_app.decode_image',
    'dino': 'experiments.leaf_refinement.runtime.decode_image',
}


def _source(path):
    if path.is_symlink() or path.resolve()!=path or not path.is_file():
        raise ConfigurationError('Legacy source must be an original regular path.')
    raw=path.read_bytes()
    if len(raw)>2**20:raise ConfigurationError('Legacy source is oversized.')
    return raw


class _SourceLoader(importlib.abc.Loader):
    def __init__(self, root, path, directory):
        self.root,self.path,self.directory=root,path,directory

    def create_module(self,spec):
        return None

    def exec_module(self,module):
        if self.path is None:
            module.__path__=[str(self.directory)]
            sha=None
        else:
            raw=_source(self.path);sha=hashlib.sha256(raw).hexdigest()
            # Compile exactly the source whose digest is recorded, not stale pyc.
            exec(compile(raw,str(self.path),'exec'),module.__dict__)
        _ADMITTED[module.__name__]=(module,self.root,self.path,sha)


class LegacyScope(importlib.abc.MetaPathFinder):
    """One fixed namespace, not a user-selectable module/plugin loader."""
    def __init__(self,root):
        if (not isinstance(root,Path) or not root.is_absolute() or '..' in root.parts
                or root.resolve()!=root or not root.is_dir()):
            raise ConfigurationError('Explicit absolute real legacy root required.')
        self.root=root

    def __enter__(self):
        _source(self.root/'experiments/leaf_inference/backends.py')
        self.check()
        sys.meta_path.insert(0,self)
        return self

    def __exit__(self,*args):
        if self in sys.meta_path:sys.meta_path.remove(self)

    def find_spec(self,fullname,path=None,target=None):
        if fullname!='experiments' and not fullname.startswith('experiments.'):return None
        base=self.root.joinpath(*fullname.split('.'))
        if base.resolve()!=base:raise ConfigurationError('Legacy symlink origin refused.')
        source=base.with_suffix('.py')
        package=base/'__init__.py'
        if source.is_file() or package.is_file():
            source=source if source.is_file() else package
            _source(source)
            return importlib.util.spec_from_file_location(fullname,source,
                loader=_SourceLoader(self.root,source,base),
                submodule_search_locations=[str(base)] if source.name=='__init__.py' else None)
        if base.is_dir():
            spec=importlib.machinery.ModuleSpec(fullname,_SourceLoader(self.root,None,base),is_package=True)
            spec.submodule_search_locations=[str(base)]
            return spec
        raise ConfigurationError('Required legacy source absent from trusted root.')

    def check(self):
        for name,module in list(sys.modules.items()):
            if name!='experiments' and not name.startswith('experiments.'):continue
            record=_ADMITTED.get(name)
            if record is None or record[0] is not module or record[1]!=self.root:
                raise ConfigurationError('Foreign or unverified cached legacy module; use a clean process.')
            _,_,path,sha=record
            expected_dir=self.root.joinpath(*name.split('.'))
            if path is None:
                if list(getattr(module,'__path__',()))!=[str(expected_dir)]:
                    raise ConfigurationError('Legacy namespace origin changed.')
            elif (getattr(module,'__file__',None)!=str(path)
                  or getattr(getattr(module,'__spec__',None),'origin',None)!=str(path)
                  or hashlib.sha256(_source(path)).hexdigest()!=sha):
                raise ConfigurationError('Legacy source/cache identity changed.')

    def backends(self):
        self.check()
        module=importlib.import_module('experiments.leaf_inference.backends')
        self.check()
        return module

    def producer(self):
        self.check()
        return {str(path.relative_to(self.root)):sha
                for name,(module,root,path,sha) in sorted(_ADMITTED.items())
                if root==self.root and path is not None and sys.modules.get(name) is module}


def backend_identity(model,backend):
    value=getattr(backend,'identity',None)
    common={'checkpoint_sha256','preprocess_identity','device','dtype'}
    fields=(common|{'checkpoint_receipt_sha256','selection_sha256','source_manifest_sha256','arm','primary_seed'}
            if model=='compact' else common|{'fit_receipt_sha256','source_authority_sha256','job_id','scope'})
    if type(value) is not dict or set(value)!=fields:
        raise OutputError('Closed original backend identity required.')
    if (value['checkpoint_sha256']!=CHECKPOINTS[model] or value['device']!='cpu' or value['dtype']!='float32'
            or any(type(v) is not str or re.fullmatch('[0-9a-f]{64}',v) is None
                   for k,v in value.items() if k.endswith('_sha256'))):
        raise OutputError('Pinned CPU FP32 backend identity required.')
    if model=='compact':
        if value['arm']!='cross_source' or type(value['primary_seed']) is not int or value['primary_seed']!=20260926:
            raise OutputError('Original compact primary identity required.')
        recipe=importlib.import_module('experiments.leaf_interactive.incumbent').RECIPE
    else:
        if value['job_id']!='final-20260926-B' or value['scope']!='uncalibrated_closed_set':
            raise OutputError('Original plain DINO identity required.')
        recipe=importlib.import_module('experiments.leaf_refinement.runtime').PREPROCESS_IDENTITY
    if type(value['preprocess_identity']) is not dict or canonical(value['preprocess_identity'])!=canonical(recipe):
        raise OutputError('Unchanged original preprocessing required.')
    return canonical(value)
