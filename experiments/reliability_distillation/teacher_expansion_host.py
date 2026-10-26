"""Additive 240/1020 host: no automatic launch or original-pilot mutation.

Main supplies typed admitted inputs and independently pinned lifecycle authority.
Imports are stdlib-only. No acquisition, inference, retry or bank construction is
performed by prepare(). launch() delegates exactly one invocation to the reviewed
collector, whose receipt records actual child exit/reaping. Local POSIX only.
"""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import sys

SMALL_RECORD_BYTES = 1024*1024
# Accepted source/census metadata envelope, not tensors/model/image bytes.
CENSUS_METADATA_BYTES = 64*1024*1024


class HostError(ValueError):
    pass

def _safe_refusal(value):
    fields = {'phase','outcome','reason','planned_views','load_attempts','forward_attempts'}
    if (type(value) is dict and set(value) == fields and value['phase'] == 'preflight'
            and value['outcome'] == 'REFUSED' and value['reason'] in ('selected_support','control_binding')
            and type(value['planned_views']) is int and value['planned_views'] == 1020
            and type(value['load_attempts']) is int and value['load_attempts'] == 0
            and type(value['forward_attempts']) is int and value['forward_attempts'] == 0):
        return dict(value)
    return None


@dataclass(frozen=True)
class TeacherInputs:
    manifest: object
    census: object
    profiles: dict
    observations: dict
    catalogs: dict
    model_receipt: dict
    runtime_recipe: dict
    limits: object
    selection: dict
    controls: dict
    rgb_expectations: dict
    census_reuse_admission: dict | None = None
    wire_snapshot: object = None
    catalog_retrievals: tuple = ()


@dataclass(frozen=True)
class ReadyBundle:
    inputs: TeacherInputs
    publisher_path: Path
    publisher_sha256: str
    authority_path: Path
    authority_sha256: str
    pilot_id: str
    spec: object = None


def _now():
    return datetime.now(timezone.utc)


def _host():
    return socket.gethostname()


def _hex(value, size=64):
    if type(value) is not str or len(value) != size or any(c not in '0123456789abcdef' for c in value):
        raise HostError('exact digest required')


def _path(path):
    if not isinstance(path, Path) or not path.is_absolute() or '..' in path.parts:
        raise HostError('absolute local path required')
    for parent in (*reversed(path.parents), path):
        if parent.is_symlink():
            raise HostError('symlink location refused')
    return path


def _read(path, sha, maximum=SMALL_RECORD_BYTES, *, private=True):
    if type(maximum) is not int or not 0 < maximum <= CENSUS_METADATA_BYTES:
        raise HostError('explicit finite metadata bound required')
    _hex(sha)
    _path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_uid != os.getuid() or before.st_size > maximum
                or (private and before.st_mode & 0o077)):
            raise HostError('unsafe pinned file')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            data = stream.read(maximum+1)
        after = os.fstat(fd)
        named = path.stat(follow_symlinks=False)
        identity_fields = ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode','st_uid','st_nlink')
        if (any(getattr(before, key) != getattr(after, key) for key in identity_fields)
                or (named.st_dev, named.st_ino) != (before.st_dev, before.st_ino)
                or len(data) > maximum or hashlib.sha256(data).hexdigest() != sha):
            raise HostError('pinned file changed')
        return data
    finally:
        os.close(fd)


def _document(path, sha, *, private=True, maximum=SMALL_RECORD_BYTES):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result: raise HostError('duplicate pinned field')
            result[key] = value
        return result
    return json.loads(_read(path, sha, private=private, maximum=maximum), object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(HostError('nonfinite JSON')))


def _authority(path, sha, publisher_sha):
    doc = _document(path, sha)
    fields = {'schema_version','record_id','review_record_id','pilot_id','host_id','expires_utc',
              'cancelled','view_limit','forward_limit','load_limit','publisher_sha256',
              'capture_root','backup_root','claim_path','phase','original_limit','selection_sha256'}
    if type(doc) is not dict or set(doc) != fields:
        raise HostError('closed Main lifecycle record required')
    for key in ('record_id','review_record_id','host_id'):
        if type(doc[key]) is not str or not doc[key] or not doc[key].isascii() or any(c.isspace() for c in doc[key]):
            raise HostError('explicit lifecycle identity required')
    for key, value in dict(schema_version=1, phase='teacher-expansion', original_limit=240, cancelled=False, view_limit=1020,
                           forward_limit=2040, load_limit=1, publisher_sha256=publisher_sha,
                           host_id=_host()).items():
        if type(doc[key]) is not type(value) or doc[key] != value:
            raise HostError('host/lifecycle conflict or cancellation')
    _hex(doc['pilot_id'])
    _hex(doc['selection_sha256'])
    text = doc['expires_utc']
    if type(text) is not str: raise HostError('exact UTC expiration required')
    expires = datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    if expires.strftime('%Y-%m-%dT%H:%M:%SZ') != text or expires <= _now():
        raise HostError('expired lifecycle authority')
    paths = []
    for key in ('capture_root','backup_root','claim_path'):
        if type(doc[key]) is not str: raise HostError('exact lifecycle location required')
        path = _path(Path(doc[key]))
        if path.exists() or not path.parent.is_dir():
            raise HostError('fresh lifecycle location with existing parent required')
        if key == 'claim_path':
            parent_stat = path.parent.stat(follow_symlinks=False)
            if parent_stat.st_uid != os.getuid() or parent_stat.st_mode & 0o077:
                raise HostError('private owned one-run claim parent required')
        paths.append(path)
    if any(a == b or a in b.parents or b in a.parents for i,a in enumerate(paths) for b in paths[i+1:]):
        raise HostError('distinct disjoint lifecycle locations required')
    return doc


def _build(inputs):
    from .teacher_pilot import RetainedNativeCensus
    from .teacher_expansion_capture import build_expansion_spec
    if type(inputs) is not TeacherInputs or type(inputs.census) is not RetainedNativeCensus:
        raise HostError('actual typed retained native census required')
    if type(inputs.runtime_recipe) is not dict or inputs.runtime_recipe.get('generated') is not False:
        raise HostError('generated inputs never authorize native collection')
    from .teacher_expansion_admission import _WireSnapshot
    if inputs.wire_snapshot is not None and type(inputs.wire_snapshot) is not _WireSnapshot:
        raise HostError('exact private wire snapshot required')
    if inputs.wire_snapshot is not None:
        inputs.wire_snapshot.verify()
    result = build_expansion_spec(inputs.manifest, inputs.census, inputs.profiles,
        inputs.observations, inputs.catalogs, inputs.model_receipt, inputs.runtime_recipe, inputs.limits,
        selection=inputs.selection,controls=inputs.controls,rgb_expectations=inputs.rgb_expectations,
        census_reuse_admission=inputs.census_reuse_admission)
    if inputs.wire_snapshot is not None:
        inputs.wire_snapshot.verify()
        from .teacher_expansion_admission import _registered_spec
        _registered_spec(result)['wires'] = inputs.wire_snapshot
    return result


def _refresh_spec(ready):
    from .teacher_expansion_capture import ExpansionSpec, _validate_spec
    from .teacher_expansion_admission import input_key
    if type(ready.spec) is not ExpansionSpec:
        # Old fake-only tests retain their isolated builder seam. Real inputs
        # without a produced spec must still go through the complete builder.
        return _build(ready.inputs)
    spec, inputs = ready.spec, ready.inputs
    if type(inputs) is not TeacherInputs:
        raise HostError('typed prepared inputs required')
    from .teacher_expansion_admission import _WireSnapshot
    if inputs.wire_snapshot is not None and type(inputs.wire_snapshot) is not _WireSnapshot:
        raise HostError('exact private wire snapshot required')
    def key():
        return input_key((inputs.manifest,inputs.census,inputs.profiles,inputs.observations,
            inputs.catalogs,inputs.model_receipt,inputs.runtime_recipe),inputs.limits,
            inputs.selection,inputs.controls,inputs.rgb_expectations,inputs.census_reuse_admission)
    expected = input_key(spec.context,spec.limits,
        json.loads(spec.selection_json),json.loads(spec.controls_json),json.loads(spec.rgb_json),
        json.loads(spec.census_reuse_json))
    if key() != expected:
        raise HostError('prepared input identity drift')
    _validate_spec(spec)
    if inputs.wire_snapshot is not None:
        inputs.wire_snapshot.verify()
    if key() != expected:
        raise HostError('prepared input drift during authentication')
    return spec


def _publisher(path, sha, model):
    # Publisher JSON is metadata, not asset admission. Existing builder first
    # authenticates the independently retained complete actual SHA256 inventory.
    doc = _document(path, sha, private=False)
    files = model['files']
    if (doc['kind'] != 'publisher_metadata_only_not_asset_admission'
            or doc['model_id'] != model['model_id'] or doc['revision'] != model['revision']
            or set(doc['selected_files']) != set(files) or len(files) != 12):
        raise HostError('publisher/model inventory conflict')
    root = _path(model['path'])
    for name, expected in doc['selected_files'].items():
        if '/' in name or '\\' in name: raise HostError('invalid inventory name')
        item = root/name
        if item.stat(follow_symlinks=False).st_size != expected['expected_bytes']:
            raise HostError('publisher byte-size conflict')
        if 'publisher_lfs_sha256' in expected:
            if files[name] != expected['publisher_lfs_sha256']:
                raise HostError('publisher LFS identity conflict')
        else:
            data = _read(item, files[name], maximum=16777216, private=False)
            blob = b'blob '+str(len(data)).encode()+b'\0'+data
            if hashlib.sha1(blob).hexdigest() != expected['publisher_git_blob_sha1']:
                raise HostError('publisher Git-blob identity conflict')


def prepare(*, inputs, publisher_path, publisher_sha256, authority_path, authority_sha256):
    """Read-only readiness: no roots, claim, model load or collect invocation."""
    failed, refusal = False, None
    try:
        authority = _authority(authority_path, authority_sha256, publisher_sha256)
        spec = _build(inputs)
        if (spec.generated or spec.pilot_id != authority['pilot_id']
                or spec.document['selection_sha256'] != authority['selection_sha256']):
            raise HostError('native pilot identity conflict')
        _publisher(publisher_path, publisher_sha256, inputs.model_receipt)
        result = ReadyBundle(inputs, publisher_path, publisher_sha256,
                             authority_path, authority_sha256, spec.pilot_id, spec)
    except Exception as external:
        refusal = _safe_refusal(getattr(external,'refusal',None))
        failed = True
    if failed:
        error = HostError('teacher expansion readiness refused')
        error.refusal = refusal
        raise error
    return result


def _collect(*args, **kwargs):
    from .teacher_expansion_capture import collect_expansion
    return collect_expansion(*args, **kwargs)


def _export(*args, **kwargs):
    from .teacher_expansion_capture import export_selected
    return export_selected(*args, **kwargs)


def launch(ready):
    """One claimed invocation. Unknown failures permanently consume the claim.

    No retry, release, warmup, fallback or generic plugin loader. Cancellation or
    authority mutation during collection asks the existing controller to stop.
    """
    failed, failure_process = False, None
    try:
        if type(ready) is not ReadyBundle: raise HostError('prepared bundle required')
        doc = _authority(ready.authority_path, ready.authority_sha256, ready.publisher_sha256)
        spec = _refresh_spec(ready)
        if spec.generated or spec.pilot_id != ready.pilot_id or doc['pilot_id'] != ready.pilot_id:
            raise HostError('readiness conflict')
        _publisher(ready.publisher_path, ready.publisher_sha256, ready.inputs.model_receipt)
        claim = Path(doc['claim_path'])
        parent = os.open(claim.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            opened = os.fstat(parent)
            named = claim.parent.stat(follow_symlinks=False)
            if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
                raise HostError('claim parent identity changed')
            fd = os.open(claim.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=parent)
            try:
                data = json.dumps(dict(pilot_id=ready.pilot_id, authority_sha256=ready.authority_sha256,
                                       state='claimed_no_retry'), sort_keys=True).encode()
                with os.fdopen(fd, 'wb', closefd=False) as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(fd)
            finally:
                os.close(fd)
            os.fsync(parent)
            named = claim.parent.stat(follow_symlinks=False)
            if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
                raise HostError('claim parent identity changed; preserve claim')
        finally:
            os.close(parent)
        def cancelled():
            try:
                # Claim now exists, so validate pin/time/cancellation without
                # reapplying the fresh-location readiness check.
                current = _document(ready.authority_path, ready.authority_sha256)
                expiry = datetime.strptime(current['expires_utc'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
                return current['cancelled'] is not False or expiry <= _now()
            except Exception:
                return True
        receipt = _collect(spec, capture_root=Path(doc['capture_root']), source_rgb=None,
                           teacher_factory=None, observer=None, stop_signal=cancelled)
        backup = _export(receipt, destination=Path(doc['backup_root']))
        result = receipt, backup
    except Exception as external:
        candidate = getattr(external, 'process', None)
        if (type(candidate) is dict and set(candidate) == {'launched','exit_code','terminated','reaped'}
                and all(type(candidate[k]) is bool for k in ('launched','terminated','reaped'))
                and (candidate['exit_code'] is None or type(candidate['exit_code']) is int)):
            failure_process = dict(candidate)
        failed = True
    if failed:
        error = HostError('teacher host launch refused; preserve claim and evidence')
        error.process = failure_process
        raise error
    return result


def _pin(entry, *, maximum=SMALL_RECORD_BYTES):
    if type(entry) is not dict or set(entry) != {'path','sha256'} or type(entry['path']) is not str:
        raise HostError('closed retained path/digest required')
    return _document(Path(entry['path']), entry['sha256'], maximum=maximum)


def _census_metadata_cap(context):
    cap = context.resources['max_evidence_bytes']
    if type(cap) is not int or cap <= 0:
        raise HostError('explicit census metadata resource cap required')
    return min(CENSUS_METADATA_BYTES, cap)


def _load_bundle(path, sha):
    """Decode only existing canonical census/catalog contracts, never code."""
    doc = _document(path, sha)
    fields = {'schema_version','census_inputs','census_root','census_completion_sha256',
              'teacher_release','catalogs','model_receipt','runtime_recipe','limits','selection','controls',
              'rgb_admission','census_reuse_admission'}
    if type(doc) is not dict or set(doc) != fields or type(doc['schema_version']) is not int or doc['schema_version'] != 1:
        raise HostError('closed teacher input bundle required')
    census_wire = _pin(doc['census_inputs'], maximum=CENSUS_METADATA_BYTES)
    from tools.reliability_first_census import decode_bundle
    from .native_census import NativeOperations
    from .native_admission import read_document
    from .teacher_pilot import RetainedNativeCensus, PilotLimits
    from .teacher_expansion_controls import CatalogRetrieval
    from .teacher_expansion_admission import require_census, _WireSnapshot
    from leaflab.reliability import native_contracts as n
    context = decode_bundle(census_wire)
    metadata_cap = _census_metadata_cap(context)
    refs = [doc[name] for name in ('census_inputs','teacher_release','model_receipt','runtime_recipe',
        'selection','controls','rgb_admission','census_reuse_admission')]
    if type(doc['catalogs']) is not dict:
        raise HostError('closed catalog locator mapping required')
    refs.extend(doc['catalogs'].values())
    refs.append(dict(path=str(path),sha256=sha))
    for ref in refs:
        if (type(ref) is not dict or set(ref) != {'path','sha256'} or type(ref['path']) is not str):
            raise HostError('closed pinned metadata locator required')
    wires = _WireSnapshot.capture_paths([Path(ref['path']) for ref in refs], maximum=metadata_cap,
        aggregate_maximum=context.resources['max_evidence_bytes'])
    if any(wires.pins[Path(ref['path'])][0] != ref['sha256'] for ref in refs):
        raise HostError('input metadata changed before admission')
    if metadata_cap < CENSUS_METADATA_BYTES:
        # Bootstrap reads obey the fixed accepted source ceiling; a smaller
        # validated census envelope must also admit the exact pinned record.
        _read(Path(doc['census_inputs']['path']), doc['census_inputs']['sha256'], maximum=metadata_cap)
    if context.execution_phase != 'native_cpu':
        raise HostError('generated census cannot enter native launcher')
    root = _path(Path(doc['census_root']))
    _document(root/'completion.json', doc['census_completion_sha256'], maximum=metadata_cap)
    # Unsupported selected panel must refuse before expensive full accounting or model bytes.
    raw_selection = _pin(doc['selection'])
    if (type(raw_selection) is not dict or raw_selection.get('selection_frozen_before_support') is not True
            or raw_selection.get('outcomes_used_for_selection') is not False
            or raw_selection.get('whole_components') is not True
            or raw_selection.get('manifest_id') != context.manifest.manifest_id):
        raise HostError('frozen score-blind actual selection required')
    selection = dict(panel_rows=raw_selection['panel_rows'],repeat_ids=raw_selection['repeat_ids'],
                     selection_sha256=doc['selection']['sha256'])
    release = doc['teacher_release']
    census = RetainedNativeCensus(context,root,doc['census_completion_sha256'],
                                 Path(release['path']),release['sha256'])
    from .teacher_expansion_capture import selected_rows,native_early_support
    native_early_support(census,selected_rows(context.manifest,selection))
    reuse_admission = _pin(doc['census_reuse_admission'])
    report = require_census(census,context.manifest,reuse_admission)
    if report.get('outcome') != 'COMPLETE_SUPPORT_MET':
        raise HostError('actual original census support missing')
    profiles, observations = {}, {}
    by_category = {s.category:s for s in context.specs}
    reader = NativeOperations()
    for spec, authority in zip(context.specs, context.authorities):
        result = reader.profile(context, spec, authority, root,
            resume=read_document(root, 'profile-'+spec.category+'.json'))
        profiles[spec.profile_id] = (spec, result.profile)
    for terminal in report['terminals']:
        spec = by_category[terminal['category']]
        profile = profiles[spec.profile_id][1]
        name = 'query-'+hashlib.sha256(terminal['sample_id'].encode()).hexdigest()+'.json'
        stored = read_document(root, name)
        if stored['terminal'] != terminal: raise HostError('retained terminal conflict')
        env = n.validate_observation(stored['observation'], manifest=context.manifest,
                                     spec=spec, profile=profile)
        oid = n.observation_id(env)
        if oid != terminal['observation_id'] or oid in observations:
            raise HostError('retained observation identity conflict')
        observations[oid] = env
    if type(doc['catalogs']) is not dict or set(doc['catalogs']) != {'pcb1','pcb2','candle','capsules','cashew','chewinggum'}:
        raise HostError('six genuine Main-pinned normal catalogs required')
    catalogs, retrievals = {}, []
    for category, pin in doc['catalogs'].items():
        spec = by_category[category]
        admitted = CatalogRetrieval.from_document(_pin(pin, maximum=metadata_cap), manifest=context.manifest,
                                                   spec=spec, profile=profiles[spec.profile_id][1])
        catalogs[category] = admitted.catalog
        retrievals.append(admitted)
    release = doc['teacher_release']
    _pin(release)
    census = RetainedNativeCensus(context, root, doc['census_completion_sha256'],
                                 Path(release['path']), release['sha256'])
    model = _pin(doc['model_receipt'])
    model['path'] = _path(Path(model['path']))
    rgb = _pin(doc['rgb_admission'])
    if (type(rgb) is not dict or set(rgb) != {'schema_version','host_id','linux_parity_verified','rgb_sha256s'}
            or type(rgb['schema_version']) is not int or rgb['schema_version'] != 1
            or rgb['host_id'] != _host() or rgb['linux_parity_verified'] is not True):
        raise HostError('actual host-bound Linux RGB parity receipt required')
    result = TeacherInputs(context.manifest, census, profiles, observations, catalogs,
        model, _pin(doc['runtime_recipe']), PilotLimits(**doc['limits']),
        selection,_pin(doc['controls']),rgb['rgb_sha256s'],reuse_admission,wires,tuple(retrievals))
    wires.verify()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description='Inactive admitted teacher expansion: readiness never launches')
    parser.add_argument('mode', choices=('readiness','launch'))
    for name in ('bundle','publisher','authority'):
        parser.add_argument('--'+name, type=Path, required=True)
        parser.add_argument('--'+name+'-sha256', required=True)
    args = parser.parse_args(argv)
    failed, failure_process, refusal = False, None, None
    try:
        # Reject expired/cancelled/wrong-host authority before any native joins.
        _authority(args.authority, args.authority_sha256, args.publisher_sha256)
        inputs = _load_bundle(args.bundle, args.bundle_sha256)
        ready = prepare(inputs=inputs, publisher_path=args.publisher,
            publisher_sha256=args.publisher_sha256, authority_path=args.authority,
            authority_sha256=args.authority_sha256)
        print('METADATA READY', ready.pilot_id, 'not rental/scientific acceptance')
        if args.mode == 'launch':
            receipt, backup = launch(ready)
            print(json.dumps(dict(process=receipt.document['process'], backup=backup.document), sort_keys=True))
    except Exception as external:
        refusal = _safe_refusal(getattr(external,'refusal',None))
        if type(external) is HostError:
            failure_process = getattr(external, 'process', None)
        failed = True
    if failed:
        print('teacher host refused; preserve existing claim and evidence; Main disposition required', file=sys.stderr)
        if refusal is not None:
            print(json.dumps(refusal,sort_keys=True),file=sys.stderr)
        if failure_process is not None:
            print(json.dumps(dict(process=failure_process), sort_keys=True), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

