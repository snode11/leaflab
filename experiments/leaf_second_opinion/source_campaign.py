"""Finite source campaign. Local operator authority is not adversarial-host attestation.

No model imports at module import time. Only independently pinned run approval
can reach native workers; generated collection remains a separate entrypoint.
"""
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
import os
import hashlib
import platform
import re
import shutil
import time
import uuid
import weakref

from .admission import read_small
from .contracts import (CollectionError, Limits, canonical_bytes, decode_json,
                        digest, freeze, historical_profile, plain, require, sha)
from .cuda_monitor import CudaMonitor, alive, join
from .cuda_kit import Channel, _spawn, _direct_drain

PURPOSE = 'source_only_second_opinion_v1'
CAMPAIGN_LIMITS = dict(plain(Limits()), host_bytes=32*2**30, device_bytes=24*2**30,
                      fits=252, cleanup_seconds=5, finalization_seconds=10)
ALLOWANCE = dict(loads=16, predictions=6389, qwen_predictions=583,
                 specialist_predictions=5806, fits=252, retries=0, warmups=0)
_ISSUER = object()
_ISSUED = weakref.WeakKeyDictionary()
BOOTSTRAP_BYTES = 2*2**20
BOOTSTRAP_SECONDS = 10.
FAILURE_STAGES = frozenset(('monitor_start', 'writer_start', 'writer_ready',
    'model_start', 'collection', 'analysis_start', 'analysis', 'finalize'))
CLEANUP_STAGES = frozenset(('none', 'drain', 'writer_protocol', 'finalize', 'direct_drain'))
LIFECYCLE_PHASES = frozenset(('writer_start', 'writer_ready', 'collection', 'load',
    'prediction', 'attempt_ack', 'close_send', 'close_ack', 'worker_exit',
    'descendants', 'load_ack', 'collection_ack', 'analysis'))
LIFECYCLE_REASONS = frozenset(('unconfirmed', 'timeout', 'nonzero_exit',
    'live_descendant', 'check_refused', 'cancelled', 'deadline', 'interrupted'))


def validate_lifecycle(value):
    """Copy only closed supervisor observations, never third-party error text."""
    flags = ('last_attempt_acked', 'close_sent', 'close_acked', 'worker_reaped')
    require(type(value) is dict and set(value) == {'phase', 'reason', *flags},
            'closed lifecycle fields')
    require(type(value['phase']) is str and value['phase'] in LIFECYCLE_PHASES
            and type(value['reason']) is str and value['reason'] in LIFECYCLE_REASONS
            and all(type(value[name]) is bool for name in flags), 'closed lifecycle values')
    return dict(value)


class CampaignFailure(CollectionError):
    """Closed stage evidence for operator capture, never raw exception text."""
    def __init__(self, stage, cleanup_stage='none', *, lifecycle=None):
        require(stage in FAILURE_STAGES and cleanup_stage in CLEANUP_STAGES, 'closed failure stage')
        self.stage, self.cleanup_stage = stage, cleanup_stage
        self.lifecycle = None if lifecycle is None else validate_lifecycle(lifecycle)
        super().__init__(f'campaign incomplete; stage={stage}; cleanup={cleanup_stage}; no retry')


def _bootstrap_worker(sock, target, deadline):
    """Private inherited socket only; no listener, CLI, or external pickle input.

    The trusted parent already holds the authenticated bundle. This transport
    creates no authority: targets keep their existing admission/load/RPC gates.
    """
    import base64
    import pickle
    channel = Channel(sock)
    try:
        header = channel.receive(deadline, lambda:None)
        _closed(header, 'op size sha256')
        require(header['op'] == 'bootstrap' and type(header['size']) is int
                and 0 < header['size'] <= BOOTSTRAP_BYTES and digest(header['sha256']),
                'bounded parent bootstrap')
        raw = bytearray()
        while len(raw) < header['size']:
            message = channel.receive(deadline, lambda:None)
            _closed(message, 'op data')
            require(message['op'] == 'bootstrap_chunk' and type(message['data']) is str,
                    'bootstrap chunk')
            chunk = base64.b64decode(message['data'], validate=True)
            require(0 < len(chunk) <= 24000 and len(raw)+len(chunk) <= header['size'],
                    'bootstrap byte bound')
            raw.extend(chunk)
        require(sha(raw) == header['sha256'], 'bootstrap content differs')
        args = pickle.loads(raw)  # Only the inherited trusted-parent socket above.
        require(type(args) is tuple, 'bootstrap argument tuple')
        channel.send({'kind':'bootstrapped'}, deadline, lambda:None)
        require(channel.receive(deadline, lambda:None) == {'op':'activate'}
                and time.monotonic() < deadline, 'parent activation required')
        channel.send({'kind':'activated'}, deadline, lambda:None)
        target(sock, *args)
    except Exception:
        pass  # Parent retains the closed stage and treats EOF as unknown.
    finally:
        sock.close()


def _start_worker(target, args, deadline, check, register):
    """Register the lightweight child before transferring its bounded bundle.

    Serialization and the remaining small process.start are checked, not exempt
    from genuine monitor gaps. Caller owns registered handles on every failure.
    """
    import base64
    import pickle
    deadline = min(deadline, time.monotonic()+BOOTSTRAP_SECONDS)
    check()
    raw = pickle.dumps(args, protocol=5)
    require(0 < len(raw) <= BOOTSTRAP_BYTES, 'bootstrap byte bound')
    check()
    process, channel = _spawn(_bootstrap_worker, (target, deadline))
    register(process, channel)
    channel.send({'op':'bootstrap', 'size':len(raw), 'sha256':sha(raw)}, deadline, check)
    for start in range(0, len(raw), 24000):
        channel.send({'op':'bootstrap_chunk',
            'data':base64.b64encode(raw[start:start+24000]).decode('ascii')}, deadline, check)
    require(channel.receive(deadline, check) == {'kind':'bootstrapped'}, 'bootstrap ACK')
    channel.send({'op':'activate'}, deadline, check)
    require(channel.receive(deadline, check) == {'kind':'activated'}, 'activation ACK')
    return process, channel


def _date(value):
    require(type(value) is str, 'UTC approval time required')
    try:
        parsed = datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        require(parsed.strftime('%Y-%m-%dT%H:%M:%SZ') == value, 'canonical approval time')
        return parsed
    except ValueError:
        raise CollectionError('canonical UTC approval time required') from None


def _path(value):
    require(type(value) is str, 'path string required')
    path = Path(value)
    require(path.is_absolute() and path.resolve() == path and '..' not in path.parts,
            'absolute real path required')
    return path


def _closed(value, fields):
    require(type(value) is dict and set(value) == set(fields.split()), 'closed campaign fields')


def _package_names():
    from scripts.package_second_opinion_source import ALLOWLIST
    return ALLOWLIST


def _executing_root():
    return Path(__file__).resolve().parents[2]


def _check_package(root, mapping):
    require(type(mapping) is dict and set(mapping) == set(_package_names())
            and all(digest(value) for value in mapping.values()), 'exact package map required')
    actual = set()
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'linked package entry')
        if path.is_file(): actual.add(path.relative_to(root).as_posix())
        else: require(path.is_dir(), 'special package entry')
    require(actual == set(mapping), 'package file set differs')
    total = 0
    for name, pin in mapping.items():
        raw = read_small(root/name, 2**20)
        total += len(raw)
        require(total <= 8*2**20 and sha(raw) == pin, 'package content differs')


def _admit_manifest(manifest):
    from .specialist_assets import _metadata
    return _metadata(_path(manifest['repository_root']))


def _state(context):
    value = _ISSUED.get(context)
    require(value is not None and value['pid'] == os.getpid(), 'issued same-process context required')
    return value


class VerifiedSourceRun:
    """Parent-owned issued state; the constructor alone cannot authorize work."""
    def __init__(self, issuer=None, **state):
        require(issuer is _ISSUER, 'context is issued by verified admission only')
        _ISSUED[self] = dict(state, pid=os.getpid(), rpc=None)

    @property
    def identity(self): return _state(self)['identity']
    @property
    def started_monotonic(self): return _state(self)['started']
    @property
    def deadline_monotonic(self): return _state(self)['deadline']
    @property
    def collection_root(self): return self.output_root/'collection'
    @property
    def output_root(self): return _path(_state(self)['manifest']['output_root'])
    def clock(self): return time.monotonic()

    def validate_admission(self, admission, root, started):
        state = _state(self)
        require(admission.synthetic is False and admission == state['admission']
                and canonical_bytes(admission) == state['admission_bytes']
                and Path(root) == self.collection_root and started == state['started'],
                'native journal authority differs')
        return dict(self.identity)

    def _call(self, op, **values):
        state = _state(self)
        require(state['rpc'] is not None, 'context has no continuing live supervisor')
        require(self.clock() < self.deadline_monotonic, 'original campaign deadline')
        return state['rpc'](dict(op=op, **values))

    def validate_collection(self, admission, collection):
        return self._call('validate_collection', admission_sha256=admission.admission_sha256,
                          collection_sha256=sha(canonical_bytes(collection)))

    def check_budget(self, incoming_bytes=0):
        self._call('check_budget', incoming_bytes=incoming_bytes)

    def reserve_fit(self, fit_id): self._call('reserve_fit', fit_id=fit_id)
    def finish_fit(self, fit_id, record_digest):
        self._call('finish_fit', fit_id=fit_id, record_digest=record_digest)
    def reserve_publication(self, relative_path, size, sha256):
        self._call('reserve_publication', relative_path=relative_path, size=size, sha256=sha256)
    def finish_publication(self, relative_path, size, sha256):
        self._call('finish_publication', relative_path=relative_path, size=size, sha256=sha256)
    def write_publication(self, relative_path, chunks, *, size, sha256):
        import base64
        self._call('open_publication', relative_path=relative_path, size=size, sha256=sha256)
        for chunk in chunks:
            require(type(chunk) is bytes, 'publication bytes required')
            for start in range(0, len(chunk), 24000):
                self._call('publication_chunk', data=base64.b64encode(chunk[start:start+24000]).decode('ascii'))
        return self._call('close_publication')


def verify_source_run(manifest_path, approval_path, expected_approval_sha256, *, package_root):
    return _verify_source_run(manifest_path, approval_path, expected_approval_sha256,
                              package_root=package_root, started=time.monotonic(), fresh=True)


def _verify_source_run(manifest_path, approval_path, expected_approval_sha256,
                       *, package_root, started, fresh):
    raw, approved = read_small(manifest_path, 65536), read_small(approval_path, 65536)
    require(digest(expected_approval_sha256) and sha(approved) == expected_approval_sha256,
            'independent approval digest differs')
    manifest, approval = decode_json(raw), decode_json(approved)
    require(canonical_bytes(manifest) == raw and canonical_bytes(approval) == approved,
            'canonical campaign records required')
    _closed(manifest, 'schema_version purpose run_id package_sha256s admission_sha256 profile_sha256 '
            'output_root host_id gpu_uuid pci_bus_id limits repository_root source_root specialist_root qwen_root')
    _closed(approval, 'schema_version manifest_sha256 run_id purpose operator host_id gpu_uuid '
            'not_before_utc expires_at_utc allowance')
    require(type(manifest['schema_version']) is int and manifest['schema_version'] == 1
            and type(approval['schema_version']) is int and approval['schema_version'] == 1,
            'campaign schema')
    require(manifest['purpose'] == approval['purpose'] == PURPOSE
            and sha(raw) == approval['manifest_sha256'], 'approved scope differs')
    try:
        require(type(manifest['run_id']) is str and str(uuid.UUID(manifest['run_id'])) == manifest['run_id'],
                'canonical run UUID required')
    except (ValueError, TypeError):
        raise CollectionError('canonical run UUID required') from None
    require(all(manifest[k] == approval[k] for k in ('run_id', 'host_id', 'gpu_uuid'))
            and manifest['host_id'] == platform.node(), 'approved host/run differs')
    require(type(approval['operator']) is str and 0 < len(approval['operator']) <= 256,
            'named operator required')
    require(type(manifest['gpu_uuid']) is str and re.fullmatch(
        r'GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', manifest['gpu_uuid'])
        and type(manifest['pci_bus_id']) is str and re.fullmatch(
            r'[0-9A-Fa-f]{8}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-7]', manifest['pci_bus_id']), 'exact device identity')
    paired_monotonic = time.monotonic()
    now = datetime.now(timezone.utc)
    require(_date(approval['not_before_utc']) <= now < _date(approval['expires_at_utc']), 'approval expired/not active')
    require(canonical_bytes(manifest['limits']) == canonical_bytes(CAMPAIGN_LIMITS)
            and canonical_bytes(approval['allowance']) == canonical_bytes(ALLOWANCE), 'fixed campaign caps')
    require(manifest['profile_sha256'] == sha(canonical_bytes(historical_profile())), 'frozen profile differs')
    for key in ('repository_root', 'source_root', 'specialist_root', 'qwen_root'):
        require(_path(manifest[key]).is_dir(), 'existing admitted asset root required')
    output = _path(manifest['output_root'])
    require(output.parent.is_dir() and (not fresh or not output.exists()), 'fresh output required; no resume')
    package = _path(str(package_root))
    require(package == _executing_root(), 'approved package is not executing code')
    _check_package(package, manifest['package_sha256s'])
    admission = _admit_manifest(manifest)
    require(admission.synthetic is False and admission.admission_sha256 == manifest['admission_sha256']
            and admission.profile_sha256 == manifest['profile_sha256'], 'exact native admission required')
    deadline = min(started+14400, paired_monotonic+(_date(approval['expires_at_utc'])-now).total_seconds())
    require(time.monotonic() < deadline-10, 'admission exhausted campaign interval')
    identity = freeze(dict(run_id=sha(raw), run_uuid=manifest['run_id'], manifest_sha256=sha(raw),
        approval_sha256=sha(approved), admission_sha256=admission.admission_sha256,
        package_sha256=sha(canonical_bytes(manifest['package_sha256s'])),
        profile_sha256=manifest['profile_sha256'], clock_domain=f'{platform.node()}:{os.getpid()}:{started}',
        host_id=manifest['host_id'], gpu_uuid=manifest['gpu_uuid'], pci_bus_id=manifest['pci_bus_id']))
    return VerifiedSourceRun(_ISSUER, manifest=manifest, approval=approval, admission=admission,
        admission_bytes=canonical_bytes(admission), identity=identity, started=started, deadline=deadline,
        paths=(str(manifest_path), str(approval_path), expected_approval_sha256, str(package_root)))


ANALYSIS_FILES = frozenset('analysis/'+name for name in (
    'admission_header.json', 'source_items.jsonl', 'fold_states.jsonl', 'features.jsonl',
    'fits.jsonl', 'decisions.jsonl', 'metrics.jsonl', 'random_expectations.jsonl',
    'random_summary.jsonl', 'evaluation_header.json', 'cost_header.json',
    'cost_policies.jsonl', 'cost_groups.jsonl', 'report.json', 'manifest.json'))


class _CampaignWriter:
    """Single writer's finite ledger; every ACK follows durable evidence."""
    def __init__(self, context):
        from .journal import CollectionJournal, _root_fd
        self.context, self.root = context, context.output_root
        self.fd = self.control_fd = self.publication_fd = None
        self.journal = None
        self.used = 0
        self.members, self.fits, self.fit_results, self.publications = {}, {}, {}, {}
        self.control_count = 0
        self.collection_phase = None
        self.active_publication = None
        self.closed = False
        self.check_budget()
        self.root.mkdir(mode=0o700)
        self.fd = _root_fd(self.root)
        try:
            (self.root/'control').mkdir(mode=0o700)
            self.control_fd = os.open(self.root/'control', os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            state = _state(context)
            self._small('run-manifest.json', read_small(state['paths'][0], 65536))
            self._small('approval.json', read_small(state['paths'][1], 65536))
            self._small('authority.json', canonical_bytes(dict(identity=plain(context.identity),
                bindings=plain(state['admission'].bindings), started_monotonic=context.started_monotonic,
                deadline_monotonic=context.deadline_monotonic)))
            self.journal = CollectionJournal.create_native(context.collection_root,
                state['admission'], Limits(), authority=context, started=context.started_monotonic)
            self.journal._external_budget = self.check_budget
        except BaseException:
            self.close()
            raise

    def total_used(self):
        return self.used + (self.journal.used if self.journal is not None else 0) + sum(
            row['size'] for row in self.publications.values())

    def check_budget(self, incoming_bytes=0):
        require(type(incoming_bytes) is int and incoming_bytes >= 0, 'bounded incoming byte count')
        require(not self.closed and self.context.clock() < self.context.deadline_monotonic,
                'original campaign deadline/closed')
        used = self.total_used()
        require(used+incoming_bytes <= Limits().output_bytes, 'aggregate output budget')
        # Unwritten publication reservations still consume free-space allowance.
        pending = sum(p['size'] for p in self.publications.values() if not p['written'])
        if self.active_publication is not None:
            pending -= self.active_publication['size']
        location = self.root if self.root.exists() else self.root.parent
        require(shutil.disk_usage(location).free >= Limits().headroom_bytes+incoming_bytes+pending,
                'retained output headroom')
        if self.fd is not None:
            from .journal import _check_root
            _check_root(self.root, self.fd)

    def _small(self, name, raw):
        from .journal import _write
        require(len(raw) <= 65536, 'record/header bound')
        self.check_budget(len(raw))
        _write(self.root, self.fd, name, raw)
        self.used += len(raw)
        self.members[name] = dict(path=name, size=len(raw), sha256=sha(raw))

    def _event(self, kind, value):
        from .journal import _write
        raw = canonical_bytes(dict(sequence=self.control_count+1, kind=kind, value=value))
        require(len(raw) <= 65536, 'control record bound')
        self.check_budget(len(raw))
        name = f'{self.control_count+1:06d}.json'
        _write(self.root/'control', self.control_fd, name, raw)
        self.control_count += 1
        self.used += len(raw)
        path = 'control/'+name
        self.members[path] = dict(path=path, size=len(raw), sha256=sha(raw))

    def request(self, message):
        require(type(message) is dict and len(canonical_bytes(message)) <= 65536, 'bounded writer command')
        op = message.get('op')
        self.check_budget()
        if op == 'check_budget':
            _closed(message, 'op incoming_bytes')
            self.check_budget(message['incoming_bytes'])
            return {}
        if op == 'reserve_fit':
            _closed(message, 'op fit_id')
            fit = message['fit_id']
            require(self.collection_phase is not None and type(fit) is str and 0 < len(fit) <= 256
                    and fit not in self.fits and len(self.fits) < 252
                    and len(self.fits) == len(self.fit_results), 'fit reservation conflict/ceiling')
            self._event(op, dict(fit_id=fit))
            self.fits[fit] = True
            return {}
        if op == 'finish_fit':
            _closed(message, 'op fit_id record_digest')
            fit, pin = message['fit_id'], message['record_digest']
            require(fit in self.fits and fit not in self.fit_results and digest(pin), 'fit completion conflict')
            self._event(op, dict(fit_id=fit, record_digest=pin))
            self.fit_results[fit] = pin
            return {}
        if op in ('reserve_publication', 'open_publication', 'finish_publication'):
            _closed(message, 'op relative_path size sha256')
            path, size, pin = (message[k] for k in ('relative_path', 'size', 'sha256'))
            require(path in ANALYSIS_FILES and type(size) is int and size >= 0 and digest(pin)
                    and self.collection_phase is not None, 'closed publication identity')
            if op == 'reserve_publication':
                require(path not in self.publications, 'duplicate publication')
                self.check_budget(size+1024)
                self._event(op, dict(path=path, size=size, sha256=pin))
                self.publications[path] = dict(size=size, sha256=pin, written=False, finished=False)
                return {}
            row = self.publications.get(path)
            require(row is not None and (row['size'], row['sha256']) == (size, pin), 'publication reservation differs')
            if op == 'open_publication':
                require(not row['written'] and self.active_publication is None, 'publication already entered')
                return self._open_publication(path, row)
            require(row['written'] and not row['finished'], 'publication not durably written')
            self._event(op, dict(path=path, size=size, sha256=pin))
            row['finished'] = True
            return {}
        if op == 'publication_chunk':
            _closed(message, 'op data')
            import base64
            try:
                raw = base64.b64decode(message['data'], validate=True)
            except (ValueError, TypeError):
                raise CollectionError('publication chunk refused') from None
            return self._chunk(raw)
        if op == 'close_publication':
            _closed(message, 'op')
            return self._close_publication()
        return self._collection_request(message)

    def _open_publication(self, path, row):
        require(self.publication_fd is None or (self.root/'analysis').is_dir(), 'analysis directory differs')
        if self.publication_fd is None:
            (self.root/'analysis').mkdir(mode=0o700)
            self.publication_fd = os.open(self.root/'analysis', os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        name = path.split('/')[1]
        fd = os.open(name+'.partial', os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                     0o600, dir_fd=self.publication_fd)
        self.active_publication = dict(path=path, name=name, fd=fd, row=row,
            digest=hashlib.sha256(), size=0, line=b'')
        return {}

    def _chunk(self, raw):
        from .journal import _check_root
        active = self.active_publication
        require(active is not None and type(raw) is bytes and 0 < len(raw) <= 24000, 'bounded active chunk')
        _check_root(self.root/'analysis', self.publication_fd)
        require(active['size']+len(raw) <= active['row']['size'], 'publication exceeds reservation')
        remaining = active['line']+raw
        lines = remaining.split(b'\n')
        active['line'] = lines.pop()
        require(len(active['line']) < 65536, 'publication record bound')
        for line in lines:
            require(len(line)+1 <= 65536 and canonical_bytes(decode_json(line)) == line+b'\n',
                    'canonical bounded publication record')
        view = memoryview(raw)
        while view:
            self.check_budget()
            count = os.write(active['fd'], view)
            require(count > 0, 'publication write failed')
            active['digest'].update(view[:count])
            active['size'] += count
            view = view[count:]
        return {}

    def _close_publication(self):
        from .journal import _check_root
        active = self.active_publication
        require(active is not None, 'no open publication')
        row = active['row']
        require(not active['line'] and active['size'] == row['size']
                and active['digest'].hexdigest() == row['sha256'], 'publication bytes differ')
        _check_root(self.root/'analysis', self.publication_fd)
        os.fsync(active['fd'])
        name = active['name']
        opened = os.fstat(active['fd'])
        named = os.stat(name+'.partial', dir_fd=self.publication_fd, follow_symlinks=False)
        require((opened.st_dev, opened.st_ino) == (named.st_dev, named.st_ino)
                and opened.st_nlink == 1, 'publication inode differs')
        os.link(name+'.partial', name, src_dir_fd=self.publication_fd,
                dst_dir_fd=self.publication_fd, follow_symlinks=False)
        os.unlink(name+'.partial', dir_fd=self.publication_fd)
        os.fsync(self.publication_fd)
        os.close(active['fd'])
        self.active_publication = None
        row['written'] = True
        self.members[active['path']] = dict(path=active['path'], size=row['size'], sha256=row['sha256'])
        return dict(size=row['size'], sha256=row['sha256'])

    def _collection_request(self, message):
        from .collector import sessions
        from .contracts import AttemptKey, AttemptReservation, LoadReservation
        from .journal import inspect_collection
        op = message.get('op')
        journal = self.journal
        if op == 'reserve_load':
            _closed(message, 'op session_index')
            index = message['session_index']
            require(type(index) is int and index == len(journal.load_reservations) and 0 <= index < 16,
                    'fixed serial load order')
            require(len(journal.load_results) == index and all(
                r['status'] == 'loaded' and r['worker_reaped'] for r in journal.load_results.values()),
                'previous model not complete/reaped')
            return plain(journal.reserve_load(sessions(journal.admission)[index]))
        if op == 'reserve_attempt':
            _closed(message, 'op key load_id')
            return plain(journal.reserve_attempt(AttemptKey(**message['key']), message['load_id']))
        if op == 'finish_attempt':
            _closed(message, 'op reservation row')
            value = message['reservation']
            reserve = AttemptReservation(**dict(value, key=AttemptKey(**value['key'])))
            journal.finish_attempt(reserve, message['row'])
            return {}
        if op == 'finish_load':
            _closed(message, 'op reservation result')
            journal.finish_load(LoadReservation(**message['reservation']), message['result'])
            return {}
        if op == 'runtime_observation':
            _closed(message, 'op load_id value')
            require(message['load_id'] in journal.load_reservations and type(message['value']) is dict,
                    'reserved runtime observation required')
            self._event(op, {'load_id':message['load_id'], 'value':message['value']})
            return {}
        if op == 'supervision':
            _closed(message, 'op value')
            require(type(message['value']) is dict, 'supervision record')
            if 'failure_lifecycle' in message['value']:
                validate_lifecycle(message['value']['failure_lifecycle'])
            self._event(op, message['value'])
            return {}
        if op == 'finish_collection':
            _closed(message, 'op')
            result = journal.publish()
            journal.close()
            require(result.status == 'complete', 'partial collection cannot admit analysis')
            result = inspect_collection(self.context.collection_root, journal.admission)
            self.collection_phase = dict(collection_sha256=sha(canonical_bytes(result)),
                collection_manifest_sha256=sha(read_small(self.context.collection_root/'collection.json')),
                model_workers_reaped=True, collection_durable_ack=True,
                final_writer_exited=False)
            return self.collection_phase
        if op == 'validate_collection':
            _closed(message, 'op admission_sha256 collection_sha256')
            require(self.collection_phase is not None and message['admission_sha256'] ==
                    journal.admission.admission_sha256 and message['collection_sha256'] ==
                    self.collection_phase['collection_sha256'], 'collection phase authority differs')
            result = inspect_collection(self.context.collection_root, journal.admission)
            require(sha(canonical_bytes(result)) == message['collection_sha256'], 'collection changed after ACK')
            return dict(self.collection_phase)
        raise CollectionError('unknown writer operation')

    def close(self):
        # Preserve partial publication and charged evidence; never repair or retry.
        for fd in ([self.active_publication['fd']] if self.active_publication else []) + [
                self.publication_fd, self.control_fd, self.fd]:
            if fd is not None:
                os.close(fd)
        self.publication_fd = self.control_fd = self.fd = None
        self.active_publication = None
        if self.journal is not None:
            self.journal.close()
        self.closed = True

    def finalize(self, cleanup):
        from .journal import _admission_payloads
        if not self.journal.published:
            self.journal.publish()
        self.journal.close()
        collection = self.context.collection_root
        names = [*_admission_payloads(self.journal.admission), 'run.json']
        names += [f'events/{index:06d}.json' for index in range(1,len(self.journal.events)+1)]
        if self.journal.published:
            names += ['attempts.jsonl', 'loads.jsonl', 'timings.jsonl', 'collection.json']
        for name in names:
            self.check_budget()
            size, pin = _file_digest(collection/name, self.check_budget)
            path = 'collection/'+name
            self.members[path] = dict(path=path, size=size, sha256=pin)
        complete = (self.collection_phase is not None and len(self.fit_results) == 252
                    and set(self.publications) == ANALYSIS_FILES
                    and all(p['finished'] for p in self.publications.values()) and cleanup['ok'])
        candidate = dict(schema_version=1, run_id=self.context.identity['run_id'],
            identity=plain(self.context.identity), computation_status='complete' if complete else 'partial',
            writer_completion_confirmed=False,
            collection_sha256=(self.collection_phase or {}).get('collection_sha256'),
            analysis_manifest_sha256=self.members.get('analysis/manifest.json', {}).get('sha256'),
            elapsed_seconds=self.context.clock()-self.context.started_monotonic,
            counts=dict(loads=len(self.journal.load_reservations), attempts=len(self.journal.reservations),
                        fits=len(self.fits)), cleanup=cleanup)
        # Inventory is bounded JSONL; it intentionally excludes itself and candidate.
        from .journal import _write
        raw = b''.join(canonical_bytes(self.members[name]) for name in sorted(self.members))
        self.check_budget(len(raw)+65536)
        _write(self.root, self.fd, 'campaign-members.jsonl', raw)
        self.used += len(raw)
        candidate.update(members_sha256=sha(raw), member_count=len(self.members))
        self._small('campaign.json', canonical_bytes(candidate))
        return candidate


def _file_digest(path, check=lambda: None):
    import stat
    require(path.is_absolute() and path.resolve() == path, 'real result file required')
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size <= Limits().output_bytes, 'bounded regular result file')
        hasher = hashlib.sha256()
        size = 0
        while True:
            check()
            chunk = os.read(fd, 65536)
            if not chunk: break
            size += len(chunk)
            require(size <= before.st_size, 'result grew during read')
            hasher.update(chunk)
        after, named = os.fstat(fd), path.stat()
        identity = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        require(size == before.st_size and identity(before) == identity(after) == identity(named),
                'result changed during verification')
        return size, hasher.hexdigest()
    finally:
        os.close(fd)


def _campaign_sessions(admission):
    from .collector import sessions
    return sessions(admission)


def _bundle(context):
    state = _state(context)
    return dict(manifest=state['manifest'], approval=state['approval'], admission=state['admission'],
        admission_bytes=state['admission_bytes'], identity=plain(context.identity),
        started=context.started_monotonic, deadline=context.deadline_monotonic, paths=state['paths'])


def _child_context(bundle):
    # Only spawn targets receive the already verified parent's bundle, not a CLI.
    return VerifiedSourceRun(_ISSUER, **dict(bundle, identity=freeze(bundle['identity'])))


def _writer_worker(sock, bundle):
    channel = Channel(sock)
    context = _child_context(bundle)
    writer = None
    try:
        writer = _CampaignWriter(context)
        channel.send({'kind':'ready'}, context.deadline_monotonic, writer.check_budget)
        while True:
            message = channel.receive(context.deadline_monotonic, writer.check_budget)
            if message.get('op') == 'finalize':
                _closed(message, 'op cleanup')
                result = writer.finalize(message['cleanup'])
                channel.send({'kind':'finalized','value':result}, context.deadline_monotonic, writer.check_budget)
                return
            result = writer.request(message)
            channel.send({'kind':'ack','value':result}, context.deadline_monotonic, writer.check_budget)
    except Exception:
        # Never propagate filesystem/model paths, raw third-party exceptions or images.
        pass
    finally:
        try:
            if writer is not None: writer.close()
        finally:
            sock.close()


def _source_bytes(item, root):
    root = _path(str(root))
    relative = Path(item.relative_path)
    require(not relative.is_absolute() and '..' not in relative.parts, 'source relative path')
    path = root/relative
    require(path.resolve() == path and path.is_relative_to(root), 'source path escaped')
    raw = read_small(path, 8*2**20)
    require(sha(raw) == item.image_sha256, 'source content identity differs')
    return raw


def _probe_exact_device(manifest):
    from .native_preflight import _probe_device
    import torch
    value = _probe_device()
    raw = getattr(torch.cuda.get_device_properties(0), 'uuid', None)
    native = getattr(getattr(torch, '_C', None), '_CUuuid', None)
    if isinstance(native, type) and type(raw) is native:
        values = raw.bytes
        require(type(values) is list and len(values) == 16
                and all(type(v) is int and 0 <= v <= 255 for v in values), 'CUDA UUID byte contract')
        raw = bytes(values)
    if type(raw) is bytes and len(raw) == 16: raw = str(uuid.UUID(bytes=raw))
    require(type(raw) is str, 'CUDA UUID unavailable')
    require((raw if raw.startswith('GPU-') else 'GPU-'+raw) == manifest['gpu_uuid'], 'CUDA UUID differs')
    return value


def _native_adapter(spec, bundle):
    manifest = bundle['manifest']
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    os.environ['CUDA_VISIBLE_DEVICES'] = manifest['gpu_uuid'] if spec.model == 'qwen' else ''
    if spec.model == 'qwen':
        from .qwen_native import QwenCudaAdapter
        adapter = QwenCudaAdapter(Path(manifest['qwen_root']), profile=historical_profile(),
                                  probe_device=lambda: _probe_exact_device(manifest))
        return adapter, dict(profile_sha256=adapter.preflight.profile_sha256,
            snapshot_receipt_sha256=adapter.preflight.snapshot_receipt_sha256,
            software=dict(adapter.preflight.software), environment=_software_observation(),
            device=dict(adapter.preflight.device))
    from .specialist_assets import admit_specialist_assets
    from .specialists import load_specialist
    assets = admit_specialist_assets(manifest['repository_root'], manifest['specialist_root'], bundle['admission'])
    adapter = load_specialist(spec.model, spec.fold, assets, device='cpu')
    return adapter, dict(device='cpu', precision='float32', model=spec.model, fold=spec.fold,
                         local_admission_sha256=assets['local_admission_sha256'],
                         environment=_software_observation())


def _software_observation():
    from importlib.metadata import version, PackageNotFoundError
    packages = {}
    for name in ('torch','torchvision','Pillow','transformers','tokenizers','huggingface-hub',
                 'accelerate','psutil','numpy','scipy','scikit-learn'):
        try: packages[name] = version(name)
        except PackageNotFoundError: packages[name] = None
    return dict(python=platform.python_version(),platform=platform.platform(),packages=packages,
                evidence='Installed distribution metadata; absent distributions recorded as null.')


def _predict(adapter, spec, packet):
    from .contracts import LABELS, TIMING_FIELDS
    started = time.monotonic()
    try:
        output = adapter.predict(packet['data'])
    except CollectionError:
        raise
    except Exception:
        result = dict(status='failed', error_code='prediction_failed', probabilities=None,
                      predicted_label=None, raw_text=None)
    else:
        require(type(output) is dict and set(output) == (
            {'raw_text'} if spec.model == 'qwen' else {'probabilities','predicted_label'}),
            'closed model response')
        if spec.model == 'qwen':
            raw = output['raw_text']
            require(type(raw) is str and len(raw.encode('utf-8')) <= 32768, 'bounded raw Qwen text')
            label = raw if raw in LABELS else None
            result = dict(status='valid' if label else 'invalid', error_code=None if label else 'invalid_output',
                          probabilities=None, predicted_label=label, raw_text=raw)
        else:
            result = dict(output, raw_text=None, status='valid', error_code=None)
    timing = {name:None for name in TIMING_FIELDS}
    timing['predict'] = time.monotonic()-started
    return dict(result, view=packet['view'], timing=timing)


def _model_worker(sock, bundle, index, deadline, adapter_factory=None, source_reader=None):
    from .collector import SourceDispatch
    from .contracts import AttemptKey
    channel = Channel(sock)
    adapter = None
    try:
        require(channel.receive(deadline, lambda:None) == {'op':'load'}, 'load dispatch required')
        spec = _campaign_sessions(bundle['admission'])[index]
        adapter, observation = (adapter_factory or _native_adapter)(spec, bundle)
        channel.send({'kind':'loaded','observation':observation}, deadline, lambda:None)
        reader = source_reader or _source_bytes
        dispatch = SourceDispatch(bundle['admission'], lambda item: reader(item, bundle['manifest']['source_root']))
        for expected in spec.keys:
            command = channel.receive(deadline, lambda:None)
            _closed(command, 'op key')
            require(command['op'] == 'predict' and AttemptKey(**command['key']) == expected,
                    'exact sequential request key required')
            started = time.monotonic()
            packet = dispatch(expected)
            prepared = time.monotonic()-started
            result = _predict(adapter, spec, packet)
            result['timing']['prepare'] = prepared
            result['timing']['total'] = time.monotonic()-started
            channel.send({'kind':'result','value':result}, deadline, lambda:None)
        require(channel.receive(deadline, lambda:None) == {'op':'close'}, 'close dispatch required')
        adapter.close()
        adapter = None
        channel.send({'kind':'closed'}, deadline, lambda:None)
    except Exception:
        # EOF means unknown, not an ordinary completed prediction failure.
        pass
    finally:
        try:
            if adapter is not None: adapter.close()
        finally:
            sock.close()


def _spawn_model(bundle, index, deadline, *, startup_deadline, check, register):
    # Bootstrap/load ceiling is not the lifetime of the subsequent predictions.
    return _start_worker(_model_worker, (bundle,index,deadline), startup_deadline, check, register)


def _analysis_worker(sock, bundle):
    channel = Channel(sock)
    context = _child_context(bundle)
    def rpc(message):
        channel.send(message, context.deadline_monotonic, lambda:None)
        answer = channel.receive(context.deadline_monotonic, lambda:None)
        require(type(answer) is dict and set(answer) == {'kind','value'} and answer['kind'] == 'ack', 'parent ACK')
        return answer['value']
    _state(context)['rpc'] = rpc
    try:
        from .collector import load_collection
        from .source_analysis import admit_native_analysis, run_source_analysis
        collection = load_collection(context.collection_root, bundle['admission'])
        verified = admit_native_analysis(bundle['admission'], collection, context)
        receipt = run_source_analysis(verified, context.output_root, context=context)
        channel.send({'op':'analysis_done','receipt_sha256':sha(canonical_bytes(receipt))},
                     context.deadline_monotonic, lambda:None)
    except Exception:
        pass
    finally:
        sock.close()


def run_source_campaign(package_root, run_manifest, approval_path,
                        expected_approval_sha256, *, cancel=lambda:False):
    context = verify_source_run(run_manifest, approval_path, expected_approval_sha256, package_root=package_root)
    return _run_authorized(context, cancel=cancel)


def _run_authorized(context, *, cancel):
    from .contracts import AttemptKey, AttemptReservation
    from .journal import unknown_row, validate_attempt
    bundle = _bundle(context)
    manifest = bundle['manifest']
    end, work_end = context.deadline_monotonic, context.deadline_monotonic-10
    require(not cancel(), 'cancelled before native work')
    try:
        monitor = CudaMonitor(manifest['gpu_uuid'], manifest['pci_bus_id'], deadline=end)
    except Exception:
        raise CampaignFailure('monitor_start', 'drain') from None
    processes, channels, models = [], [], []
    writer = analysis = None
    interrupted = None
    primary_failed = False
    stage, cleanup_stage = 'writer_start', 'none'
    writer_state = 'bootstrap'
    live = None
    lifecycle = dict(phase='writer_start', reason='unconfirmed', last_attempt_acked=False,
                     close_sent=False, close_acked=False, worker_reaped=False)
    primary_lifecycle = None
    def enter(phase):
        lifecycle.update(phase=phase, reason='unconfirmed')
    def register(process, channel):
        processes.append(process); channels.append(channel)
    def register_writer(process, channel):
        nonlocal writer, writer_channel
        writer, writer_channel = process, channel
        register(process, channel)
    def check():
        if cancel():
            lifecycle['reason'] = 'cancelled'
            raise CollectionError('cancelled')
        if time.monotonic() >= end:
            lifecycle['reason'] = 'deadline'
            raise CollectionError('deadline')
        try:
            monitor.sample(tuple(processes))
        except Exception:
            lifecycle['reason'] = 'check_refused'
            raise
    def consume_ready(stop, checker):
        nonlocal writer_state
        require(writer_state == 'pending', 'writer handshake state')
        answer = writer_channel.receive(stop, checker)
        writer_state = 'ready' if answer == {'kind':'ready'} else 'broken'
        require(writer_state == 'ready', 'writer initialization')
    def rpc(message, deadline=None, checker=None):
        stop = min(work_end if deadline is None else deadline, end)
        require(writer_state == 'ready', 'writer handshake required')
        writer_channel.send(message, stop, checker or check)
        answer = writer_channel.receive(stop, checker or check)
        require(type(answer) is dict and set(answer) == {'kind','value'} and answer['kind'] == 'ack', 'writer ACK')
        return answer['value']
    def exited(process):
        enter('worker_exit')
        # Reaping is elapsed work, not extra allowance. Preserve the final ten
        # seconds and check even an already-exited worker before accepting it.
        stop = min(work_end, time.monotonic()+CAMPAIGN_LIMITS['cleanup_seconds'])
        while True:
            check()
            now = time.monotonic()
            if now >= work_end:
                lifecycle['reason'] = 'deadline'
                raise CollectionError('worker work deadline')
            if now >= stop:
                lifecycle['reason'] = 'timeout'
                raise CollectionError('worker exit unconfirmed')
            if not alive(process):
                break
            join(process, min(.02, stop-now))
        if process.exitcode != 0:
            lifecycle['reason'] = 'nonzero_exit'
            raise CollectionError('worker exit nonzero')
        enter('descendants')
        check()
        for child, owner in monitor.owned.values():
            if owner == process.pid:
                try:
                    if child.is_running():
                        lifecycle['reason'] = 'live_descendant'
                        raise CollectionError('owned worker descendant remains')
                except monitor.psutil.NoSuchProcess: pass
        lifecycle['worker_reaped'] = True
    try:
        writer, writer_channel = _start_worker(_writer_worker, (bundle,), work_end, check, register_writer)
        writer_state = 'pending'
        stage = 'writer_ready'
        enter('writer_ready')
        consume_ready(work_end, check)
        _state(context)['rpc'] = rpc
        stage = 'collection'
        enter('collection')
        for index, spec in enumerate(_campaign_sessions(bundle['admission'])):
            lifecycle.update(last_attempt_acked=False, close_sent=False, close_acked=False,
                             worker_reaped=False)
            enter('load')
            check()
            load_started = time.monotonic()
            load_end = min(work_end, load_started+600)
            reservation = rpc({'op':'reserve_load','session_index':index}, load_end)
            stage = 'model_start'
            model, channel = _spawn_model(bundle, index, work_end, startup_deadline=load_end,
                                         check=check, register=register)
            models.append(model)
            stage = 'collection'
            channel.send({'op':'load'}, load_end, check)
            loaded = channel.receive(load_end, check)
            require(type(loaded) is dict and set(loaded) == {'kind','observation'}
                    and loaded['kind'] == 'loaded', 'model load unconfirmed')
            load_elapsed = time.monotonic()-load_started
            # Runtime observations are retained through the same durable writer.
            rpc({'op':'runtime_observation','load_id':reservation['load_id'], 'value':loaded['observation']})
            for key in spec.keys:
                enter('prediction')
                lifecycle['last_attempt_acked'] = False
                prediction_started = time.monotonic()
                prediction_end = min(work_end, prediction_started+300)
                reserved = rpc({'op':'reserve_attempt','key':plain(key),'load_id':reservation['load_id']}, prediction_end)
                channel.send({'op':'predict','key':plain(key)}, prediction_end, check)
                response = channel.receive(prediction_end, check)
                require(type(response) is dict and set(response) == {'kind','value'}
                        and response['kind'] == 'result', 'model outcome unknown')
                result = response['value']
                require(type(result) is dict and set(result) == {'status','error_code','probabilities',
                    'predicted_label','raw_text','view','timing'}, 'closed prediction result')
                typed = AttemptReservation(**dict(reserved,key=AttemptKey(**reserved['key'])))
                row = unknown_row(bundle['admission'], context.identity['run_id'], typed)
                row.update(result)
                row['timing']['total'] = time.monotonic()-prediction_started
                validate_attempt(row, bundle['admission'])
                enter('attempt_ack')
                rpc({'op':'finish_attempt','reservation':reserved,'row':row}, prediction_end)
                lifecycle['last_attempt_acked'] = True
                require(spec.model == 'qwen' or row['status'] == 'valid', 'specialist failed')
            cleanup_started = time.monotonic()
            enter('close_send')
            channel.send({'op':'close'}, work_end, check)
            lifecycle['close_sent'] = True
            enter('close_ack')
            require(channel.receive(work_end, check) == {'kind':'closed'}, 'model close unknown')
            lifecycle['close_acked'] = True
            exited(model)
            enter('load_ack')
            rpc({'op':'finish_load','reservation':reservation,'result':dict(status='loaded',
                 error_code=None,elapsed_seconds=load_elapsed,cleanup_seconds=time.monotonic()-cleanup_started,
                 worker_reaped=True)})
            enter('collection')
        enter('collection_ack')
        rpc({'op':'finish_collection'})
        stage = 'analysis_start'
        enter('analysis')
        lifecycle.update(last_attempt_acked=False, close_sent=False, close_acked=False,
                         worker_reaped=False)
        analysis, analysis_channel = _start_worker(_analysis_worker, (bundle,), work_end, check, register)
        stage = 'analysis'
        while True:
            request = analysis_channel.receive(work_end, check)
            if request.get('op') == 'analysis_done':
                _closed(request, 'op receipt_sha256')
                require(digest(request['receipt_sha256']), 'analysis receipt identity')
                exited(analysis)
                break
            require(request.get('op') in {'check_budget','validate_collection','reserve_fit','finish_fit',
                'reserve_publication','open_publication','publication_chunk','close_publication','finish_publication'},
                'closed analysis parent operation')
            response = rpc(request)
            analysis_channel.send({'kind':'ack','value':response}, work_end, check)
    except Exception:
        primary_failed = True
        primary_lifecycle = validate_lifecycle(lifecycle)
    except BaseException as error:
        interrupted = error
        primary_failed = True
        lifecycle['reason'] = 'interrupted'
        primary_lifecycle = validate_lifecycle(lifecycle)
    finally:
        cleanup = dict(ok=False,unknown=True,remaining=None)
        cleanup_started = time.monotonic()
        cleanup_end = min(end, cleanup_started+10)
        cleanup_spent = 0.
        def cleanup_check():
            # Evidence-only path after failure: cancellation cannot resume science.
            require(time.monotonic() < cleanup_end, 'cleanup deadline')
            monitor.sample(tuple(processes))
        try:
            nonwriters = tuple(p for p in processes if p is not writer)
            try:
                cleanup_stage = 'drain'
                cleanup = monitor.drain(nonwriters, deadline=min(end-5,cleanup_started+5))
            finally:
                cleanup_spent = time.monotonic()-cleanup_started
            if interrupted is None and writer is not None and alive(writer) and time.monotonic() < cleanup_end:
                cleanup_stage = 'writer_protocol'
                if writer_state == 'pending':
                    consume_ready(min(cleanup_end-1, time.monotonic()+2), cleanup_check)
                require(writer_state == 'ready', 'cleanup handshake unavailable')
                observation = monitor.report()
                if primary_failed:
                    observation = dict(observation, failure_stage=stage,
                                       failure_lifecycle=validate_lifecycle(primary_lifecycle))
                rpc({'op':'supervision','value':observation}, cleanup_end-1, cleanup_check)
                cleanup_stage = 'finalize'
                writer_channel.send({'op':'finalize','cleanup':cleanup}, cleanup_end-1, cleanup_check)
                answer = writer_channel.receive(cleanup_end-1, cleanup_check)
                require(type(answer) is dict and answer.get('kind') == 'finalized', 'final writer ACK')
                join(writer, min(.2,max(0,end-time.monotonic())))
                require(not alive(writer) and writer.exitcode == 0, 'final writer exit unconfirmed')
                live = answer['value']
                cleanup_stage = 'none'
        except BaseException as error:
            primary_failed = True
            if not isinstance(error,Exception) and interrupted is None: interrupted = error
        finally:
            try:
                direct = _direct_drain(tuple(processes),
                    min(cleanup_end,time.monotonic()+max(0.,5-cleanup_spent)))
                if not direct['ok']:
                    primary_failed = True
                    cleanup_stage = 'direct_drain'
            except BaseException as error:
                primary_failed = True
                if not isinstance(error,Exception) and interrupted is None: interrupted = error
            for channel in channels:
                try: channel.sock.close()
                except BaseException as error:
                    primary_failed = True
                    if not isinstance(error,Exception) and interrupted is None: interrupted = error
            _state(context)['rpc'] = None
    if interrupted is not None: raise interrupted
    if live is None or primary_failed or not cleanup['ok']:
        raise CampaignFailure(stage, cleanup_stage, lifecycle=primary_lifecycle) from None
    require(time.monotonic() < end and not cancel(), 'late cancellation/deadline')
    result = dict(live, writer_completion_confirmed=True)
    require(result['computation_status'] == 'complete', 'partial campaign cannot return success')
    return result


def inspect_campaign(output):
    """Read-only candidate verification; never infer writer exit or permit resume."""
    root = _path(str(output))
    candidate = decode_json(read_small(root/'campaign.json',65536))
    require(candidate.get('writer_completion_confirmed') is False, 'candidate cannot assert writer exit')
    raw = read_small(root/'campaign-members.jsonl', Limits().output_bytes)
    require(sha(raw) == candidate['members_sha256'], 'inventory digest differs')
    rows = [decode_json(line) for line in raw.splitlines()]
    require(len(rows) == candidate['member_count'] and len({r['path'] for r in rows}) == len(rows), 'inventory count')
    for row in rows:
        _closed(row, 'path size sha256')
        path = Path(row['path'])
        require(not path.is_absolute() and '..' not in path.parts, 'unsafe inventory member')
        require(_file_digest(root/path) == (row['size'],row['sha256']), 'inventory member differs')
    return candidate
