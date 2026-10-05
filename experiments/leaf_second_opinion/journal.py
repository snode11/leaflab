"""Single-parent immutable local journal; uncertain attempts are never retried."""
from dataclasses import replace
import fcntl
import os
from pathlib import Path
import shutil
import stat
import time
import uuid

from .admission import expected_keys, read_small
from .contracts import (AttemptKey, AttemptRecord, AttemptReservation, CollectionError,
    CollectionResult, Limits, LoadRecord, LoadReservation, PARSER, TIMING_FIELDS,
    canonical_bytes, decode_json, freeze, plain, require, sha, validate_attempt)


def _root_fd(root):
    require(root.is_absolute() and root.resolve() == root, "real absolute output required")
    info = root.stat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700, "private owned output required")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise CollectionError("collection writer active") from None
    return fd


def _check_root(root, fd):
    a, b = root.lstat(), os.fstat(fd)
    require((a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)
            and stat.S_ISDIR(a.st_mode), "output directory changed")


def _write(root, fd, name, raw):
    _check_root(root, fd)
    pending = ".pending-" + uuid.uuid4().hex
    temporary = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    owned = os.fstat(temporary)
    try:
        with os.fdopen(temporary, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        _check_root(root, fd)
        os.link(pending, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        os.unlink(pending, dir_fd=fd)
        os.fsync(fd)
        _check_root(root, fd)
    except OSError:
        raise CollectionError("durable publication refused; preserve partial output") from None
    finally:
        try:
            info = os.stat(pending, dir_fd=fd, follow_symlinks=False)
            if (info.st_dev, info.st_ino) == (owned.st_dev, owned.st_ino):
                os.unlink(pending, dir_fd=fd)
        except FileNotFoundError:
            pass


def _checkpoint(admission, model, fold):
    return None if model == "qwen" else next(
        s.checkpoint_sha256 for s in admission.fold_states if (s.model, s.fold) == (model, fold))


def unknown_row(admission, run_id, reservation):
    key = reservation.key
    item = next(i for i in admission.source_items if i.image_id == key.image_id)
    return dict(schema_version=1, run_id=run_id, admission_sha256=admission.admission_sha256,
        synthetic=admission.synthetic, key=plain(key), attempt_id=reservation.attempt_id,
        reservation_sha256=reservation.sha256, load_id=reservation.load_id,
        dataset_id=item.dataset_id, group_id=item.group_id, true_label_id=item.label_id,
        labels=list(admission.labels), input_sha256=item.image_sha256, view=None,
        checkpoint_sha256=_checkpoint(admission, key.model, key.fold), profile_sha256=admission.profile_sha256,
        status="unknown", error_code="worker_exit", probabilities=None, predicted_label=None, raw_text=None,
        parser_version=PARSER if key.model == "qwen" else None,
        timing={k:None for k in TIMING_FIELDS}, worker_reaped=False)


class CollectionJournal:
    @classmethod
    def create(cls, root, admission, limits, *, clock=time.monotonic):
        require(admission.synthetic is True, "native collection blocked")
        return cls._create(root, admission, limits, clock=clock)

    @classmethod
    def create_native(cls, root, admission, limits, *, authority, started, clock=time.monotonic):
        from .source_campaign import VerifiedSourceRun
        require(type(authority) is VerifiedSourceRun, "issued native authority required")
        identity = authority.validate_admission(admission, Path(root).absolute(), started)
        return cls._create(root, admission, limits, clock=clock, started=started, identity=identity)

    @classmethod
    def _create(cls, root, admission, limits, *, clock, started=None, identity=None):
        root = Path(root).absolute()
        require(root.resolve() == root and not root.exists(), "new output root required; no resume")
        require(root.parent.is_dir() and root.parent.resolve() == root.parent, "existing real parent required")
        require(shutil.disk_usage(root.parent).free >= limits.headroom_bytes + limits.output_bytes,
                "disk headroom budget")
        try:
            root.mkdir(mode=0o700)
        except OSError:
            raise CollectionError("output already exists or cannot be created") from None
        self = cls()
        self.root, self.admission, self.limits, self.clock = root, admission, limits, clock
        self.fd = _root_fd(root)
        self.started = clock() if started is None else started
        self.run_id = identity['run_id'] if identity else sha(canonical_bytes(
            dict(admission=admission.admission_sha256, nonce=uuid.uuid4().hex)))
        self.native_identity = identity
        self.events = []
        self.used = 0
        self.reservations, self.load_reservations = {}, {}
        self.responses, self.load_results = {}, {}
        self.session_keys = {}
        self.keys = set()
        self.published = False
        self.unreaped = False
        try:
            (root/"events").mkdir(mode=0o700)
            self.event_fd = os.open(root/"events", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            for name, raw in _admission_payloads(admission).items():
                self._publish_file(name, raw)
            self._publish_file("run.json", canonical_bytes(dict(
                run_id=self.run_id, admission_sha256=admission.admission_sha256, limits=plain(limits),
                **({"native_identity": identity, "started_monotonic": self.started} if identity else {}))))
        except BaseException:
            self.close()
            raise
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        require(not self.unreaped, "unreaped child: retain writer ownership and intervene")
        if getattr(self, "fd", None) is not None:
            if getattr(self, "event_fd", None) is not None:
                os.close(self.event_fd)
                self.event_fd = None
            os.close(self.fd)
            self.fd = None

    def elapsed(self):
        return self.clock() - self.started

    def check_budget(self):
        require(self.fd is not None and not self.published, "journal closed/published")
        require(self.elapsed() < self.limits.total_seconds, "cumulative time budget exhausted")
        _check_root(self.root, self.fd)
        require(shutil.disk_usage(self.root).free >= self.limits.headroom_bytes,
                "disk headroom budget")

    def _publish_file(self, name, raw):
        if hasattr(self, '_external_budget'):
            self._external_budget(len(raw))
        require(self.used + len(raw) <= self.limits.output_bytes, "output byte budget")
        require(shutil.disk_usage(self.root).free >= self.limits.headroom_bytes + len(raw),
                "disk headroom budget")
        _write(self.root, self.fd, name, raw)
        self.used += len(raw)

    def _event(self, kind, value):
        require(self.fd is not None and not self.published, "journal closed/published")
        event = dict(sequence=len(self.events)+1, kind=kind, value=plain(value),
                     previous_sha256=sha(canonical_bytes(self.events[-1])) if self.events else None)
        raw = canonical_bytes(event)
        if hasattr(self, '_external_budget'):
            self._external_budget(len(raw))
        require(len(raw) <= self.limits.record_bytes and self.used+len(raw) <= self.limits.output_bytes,
                "event byte budget")
        require(shutil.disk_usage(self.root).free >= self.limits.headroom_bytes + len(raw),
                "disk headroom budget")
        _check_root(self.root, self.fd)
        _write(self.root/"events", self.event_fd, f"{len(self.events)+1:06d}.json", raw)
        self.events.append(event)
        self.used += len(raw)

    def reserve_load(self, session):
        self.check_budget()
        require(len(self.load_reservations) < self.limits.loads, "load budget")
        expected = set(expected_keys(self.admission, purpose=session.purpose))
        require(session.keys and all(k in expected and k.model == session.model
                and (session.model == "qwen" or k.fold == session.fold) for k in session.keys),
                "session identity")
        session_value = dict(purpose=session.purpose, model=session.model, fold=session.fold,
                             key_count=len(session.keys), keys_sha256=sha(canonical_bytes(session.keys)))
        require(not any(session_value == v["session"] for v in self.load_reservations.values()),
                "duplicate load/session")
        sequence = len(self.load_reservations)+1
        value = dict(sequence=sequence, session=session_value, run_id=self.run_id)
        load_id = sha(canonical_bytes(value))
        value["load_id"] = load_id
        reservation = LoadReservation(load_id, sequence, sha(canonical_bytes(value)))
        self._event("reserve_load", value)
        self.load_reservations[load_id] = value
        self.session_keys[load_id] = frozenset(session.keys)
        return reservation

    def finish_load(self, reservation, result):
        value = self.load_reservations.get(reservation.load_id)
        require(value is not None and reservation.sha256 == sha(canonical_bytes(value))
                and reservation.load_id not in self.load_results, "load reservation/result conflict")
        session = value["session"]
        row = dict(schema_version=1, run_id=self.run_id, load_id=reservation.load_id,
            purpose=session["purpose"], model=session["model"], fold=session["fold"],
            profile_sha256=self.admission.profile_sha256,
            checkpoint_sha256=_checkpoint(self.admission, session["model"], session["fold"]),
            reserved_sequence=reservation.sequence, **result)
        _validate_load(row)
        self._event("load_result", row)
        self.load_results[reservation.load_id] = row

    def reserve_attempt(self, key, load_id):
        self.check_budget()
        require(len(self.reservations) < self.limits.attempts, "attempt budget")
        family = sum((r.key.model == "qwen") == (key.model == "qwen") for r in self.reservations.values())
        require(family < (self.limits.qwen_attempts if key.model == "qwen" else self.limits.specialist_attempts),
                "family attempt budget")
        require(key not in self.keys and load_id in self.load_reservations, "duplicate/missing reservation")
        session = self.load_reservations[load_id]["session"]
        require(key in self.session_keys[load_id], "attempt outside session")
        value = dict(sequence=len(self.reservations)+1, key=plain(key), load_id=load_id, run_id=self.run_id)
        attempt_id = sha(canonical_bytes(value))
        value["attempt_id"] = attempt_id
        reserve = AttemptReservation(attempt_id, key, load_id, value["sequence"], sha(canonical_bytes(value)))
        self._event("reserve_attempt", value)
        self.reservations[attempt_id] = reserve
        self.keys.add(key)
        return reserve

    def finish_attempt(self, reservation, result):
        require(self.reservations.get(reservation.attempt_id) == reservation
                and reservation.attempt_id not in self.responses, "attempt reservation/result conflict")
        row = validate_attempt(result, self.admission)
        require(row.run_id == self.run_id and row.attempt_id == reservation.attempt_id
                and row.reservation_sha256 == reservation.sha256 and row.key == reservation.key
                and row.load_id == reservation.load_id, "exact reservation response binding")
        started = self.clock()
        self._event("attempt_result", plain(row))
        self.responses[reservation.attempt_id] = row
        self._event("write_timing", dict(attempt_id=reservation.attempt_id,
                    write_seconds=self.clock()-started))

    def publish(self):
        require(not self.published and not self.unreaped, "cannot publish")
        result = _reconstruct(self.admission, self.run_id, self.events, self.elapsed())
        if self.elapsed() >= self.limits.total_seconds:
            return replace(result, status="partial")
        payloads = dict(
            **{"attempts.jsonl": b"".join(canonical_bytes(r) for r in result.attempts),
               "loads.jsonl": b"".join(canonical_bytes(r) for r in result.loads),
               "timings.jsonl": b"".join(canonical_bytes(r) for r in result.timing_events)})
        hashes = {}
        for name, raw in payloads.items():
            if self.elapsed() >= self.limits.total_seconds:
                return replace(result, status="partial", elapsed_seconds=self.elapsed())
            self._publish_file(name, raw)
            hashes[name] = sha(raw)
        hashes.update({name: sha(raw) for name, raw in _admission_payloads(self.admission).items()})
        hashes["run.json"] = sha(read_small(self.root/"run.json"))
        manifest = dict(schema_version=1, run_id=self.run_id, status=result.status,
            synthetic=self.admission.synthetic, input_sha256s=dict(self.admission.bindings),
            admission_sha256=self.admission.admission_sha256, output_sha256s=hashes,
            event_count=len(self.events), event_tail=sha(canonical_bytes(self.events[-1])) if self.events else None,
            elapsed_seconds=self.elapsed(), limits=plain(self.limits))
        if self.elapsed() >= self.limits.total_seconds:
            return replace(result, status="partial", elapsed_seconds=self.elapsed())
        self._publish_file("collection.json", canonical_bytes(manifest))
        self.published = True
        return replace(result, elapsed_seconds=manifest["elapsed_seconds"],
                       output_sha256s=tuple(sorted(hashes.items())))


def _validate_load(row):
    from .contracts import finite
    require(set(row) == set(LoadRecord.__dataclass_fields__) and row["status"] in ("loaded", "failed", "unknown")
            and type(row["worker_reaped"]) is bool and row["error_code"] in (None, "load_failed", "timeout",
            "cancelled", "worker_exit", "prediction_failed"), "load fields/status")
    require(all(row[k] is None or finite(row[k]) for k in ("elapsed_seconds", "cleanup_seconds")),
            "load timing")


def _reconstruct(admission, run_id, events, elapsed):
    loads, attempts, load_results, results, timings = {}, {}, {}, {}, {}
    previous = None
    for number, event in enumerate(events, 1):
        require(set(event) == {"sequence", "kind", "value", "previous_sha256"}
                and event["sequence"] == number and event["previous_sha256"] == previous, "event chain")
        previous = sha(canonical_bytes(event))
        value, kind = event["value"], event["kind"]
        if kind == "reserve_load":
            load_id = value["load_id"]
            require(load_id not in loads and value["run_id"] == run_id
                    and value["sequence"] == len(loads)+1, "load sequence")
            unsigned = {k:v for k,v in value.items() if k != "load_id"}
            require(sha(canonical_bytes(unsigned)) == load_id, "load digest")
            loads[load_id] = value
        elif kind == "reserve_attempt":
            key = AttemptKey(**value["key"])
            require(value["attempt_id"] not in attempts and value["run_id"] == run_id
                    and value["sequence"] == len(attempts)+1 and value["load_id"] in loads,
                    "attempt sequence")
            session = loads[value["load_id"]]["session"]
            require(key.purpose == session["purpose"] and key.model == session["model"]
                    and (key.model == "qwen" or key.fold == session["fold"]), "attempt session")
            require(sha(canonical_bytes({k:v for k,v in value.items() if k != "attempt_id"}))
                    == value["attempt_id"], "attempt digest")
            attempts[value["attempt_id"]] = AttemptReservation(value["attempt_id"], key, value["load_id"],
                value["sequence"], sha(canonical_bytes(value)))
        elif kind == "attempt_result":
            row = validate_attempt(value, admission)
            reserve = attempts.get(row.attempt_id)
            require(reserve is not None and row.attempt_id not in results and row.run_id == run_id
                    and row.reservation_sha256 == reserve.sha256 and row.key == reserve.key
                    and row.load_id == reserve.load_id, "result reservation")
            results[row.attempt_id] = row
        elif kind == "load_result":
            _validate_load(value)
            require(value["load_id"] in loads and value["load_id"] not in load_results
                    and value["run_id"] == run_id, "load result binding")
            load_results[value["load_id"]] = LoadRecord(**value)
        elif kind == "write_timing":
            from .contracts import finite
            require(set(value) == {"attempt_id", "write_seconds"} and value["attempt_id"] in results
                    and value["attempt_id"] not in timings and finite(value["write_seconds"]), "write timing")
            timings[value["attempt_id"]] = freeze(value)
        else:
            raise CollectionError("unknown event")
    rows = []
    for reserve in attempts.values():
        row = results.get(reserve.attempt_id)
        if row is None:
            row = validate_attempt(unknown_row(admission, run_id, reserve), admission)
        elif reserve.load_id in load_results:
            # Projection records later session reaping; the durable response event is unchanged.
            row = replace(row, worker_reaped=load_results[reserve.load_id].worker_reaped)
        rows.append(row)
    load_rows = []
    for key, value in loads.items():
        if key in load_results:
            load_rows.append(load_results[key])
        else:
            session = value["session"]
            load_rows.append(LoadRecord(1, run_id, key, session["purpose"], session["model"],
                session["fold"], admission.profile_sha256,
                _checkpoint(admission, session["model"], session["fold"]), value["sequence"],
                "unknown", "worker_exit", None, None, False))
    expected = expected_keys(admission, purpose="production") + expected_keys(admission, purpose="cold")
    order = {key:i for i,key in enumerate(expected)}
    require(all(row.key in order for row in rows) and len({row.key for row in rows}) == len(rows),
            "duplicate/unexpected key")
    rows.sort(key=lambda r:order[r.key])
    complete = (len(rows) == 6389 and len(load_rows) == 16 and len(timings) == 6389
                and all(r.status == "loaded" and r.worker_reaped for r in load_rows)
                and all(r.status == "valid" or (r.key.model == "qwen" and r.status in ("invalid", "failed"))
                        for r in rows))
    return CollectionResult("complete" if complete else "partial", tuple(rows), tuple(load_rows),
                            admission.bindings, elapsed, (), tuple(timings.values()))


def _admission_payloads(admission):
    if admission.synthetic:
        return {"admission.json": canonical_bytes(admission)}
    value = plain(admission)
    items = b''.join(canonical_bytes(row) for row in value.pop('source_items'))
    folds = b''.join(canonical_bytes(row) for row in value.pop('fold_states'))
    value.update(source_items_sha256=sha(items), fold_states_sha256=sha(folds))
    payloads = {'admission.json': canonical_bytes(value),
                'admission-items.jsonl': items, 'admission-folds.jsonl': folds}
    require(all(len(line)+1 <= 65536 for raw in payloads.values() for line in raw.splitlines()),
            'native admission record bound')
    return payloads


def inspect_collection(root, admission):
    root = Path(root).absolute()
    fd = _root_fd(root)
    try:
        for name, raw in _admission_payloads(admission).items():
            require(read_small(root/name) == raw, "changed admission")
        run = decode_json(read_small(root/"run.json"))
        events = []
        names = sorted(p.name for p in (root/"events").iterdir())
        for sequence, name in enumerate(names, 1):
            require(name == f"{sequence:06d}.json", "partial/foreign event file")
            raw = read_small(root/"events"/name, 65536)
            value = decode_json(raw)
            require(canonical_bytes(value) == raw, "noncanonical event")
            events.append(value)
        manifest_path = root/"collection.json"
        if not manifest_path.exists():
            return replace(_reconstruct(admission, run["run_id"], events, 0.), status="partial")
        manifest = decode_json(read_small(manifest_path))
        require(manifest["admission_sha256"] == admission.admission_sha256
                and manifest["input_sha256s"] == dict(admission.bindings)
                and manifest["run_id"] == run["run_id"]
                and manifest["event_count"] == len(events)
                and manifest["event_tail"] == (sha(canonical_bytes(events[-1])) if events else None),
                "manifest input/event conflict")
        result = _reconstruct(admission, run["run_id"], events, manifest["elapsed_seconds"])
        expected = {"attempts.jsonl": b"".join(canonical_bytes(r) for r in result.attempts),
                    "loads.jsonl": b"".join(canonical_bytes(r) for r in result.loads),
                    "timings.jsonl": b"".join(canonical_bytes(r) for r in result.timing_events),
                    **_admission_payloads(admission), "run.json": canonical_bytes(run)}
        require(manifest.get('synthetic') is admission.synthetic, 'synthetic/native manifest conflict')
        require(set(manifest["output_sha256s"]) == set(expected) and manifest["status"] == result.status,
                "manifest output/status conflict")
        for name, canonical in expected.items():
            raw = read_small(root/name, 512*2**20)
            require(raw == canonical and sha(raw) == manifest["output_sha256s"][name], "output tampered")
        _check_root(root, fd)
        return replace(result, output_sha256s=tuple(sorted(manifest["output_sha256s"].items())))
    except (OSError, KeyError, TypeError):
        raise CollectionError("collection integrity refused") from None
    finally:
        os.close(fd)
