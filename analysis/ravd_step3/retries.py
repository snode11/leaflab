"""Read the native attempt history and optional device-retry ledgers."""
from __future__ import annotations

import builtins
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import product
import json
from pathlib import Path
import re
import stat

from experiments.ravd import freeze, single_step3_jobs as jobs, train
from .matrix import _locations, read_json
from .report import table


DEVICE = re.compile(
    r"\b(?:CUDA(?:\s+error\s*:)?\s+out of memory|torch(?:\.cuda)?\.OutOfMemoryError|"
    r"CUBLAS_STATUS_ALLOC_FAILED|CUDNN_STATUS_(?:INTERNAL_ERROR|RESOURCE_EXHAUSTED|[A-Z0-9_]*(?:ALLOC|STREAM)[A-Z0-9_]*)|"
    r"cuDNN(?:\s+error\s*:)?\s+(?:stream mismatch|resource exhausted)|"
    r"devices?(?:\(s\))?\s+(?:(?:is/are|is|are)\s+)?busy or unavailable)\b", re.I)
EXCEPTION = re.compile(r"^(?:\[rank\d+\]:\s*)?(?:(?P<name>[\w.]*?(?:Error|Exception|Interrupt|Exit|Fault|Failure)"
                       r"|StopIteration)(?=\s*:|\s*$)|Cannot start training process:|NaN\b|CUDA error:|cuDNN error:|"
                       r"CU(?:BLAS|DNN)_STATUS_\w+)", re.I)
FAILURES = {"crashed", "failed", "nan", "interrupted"}
CLASSES = ("device", "other", "unknown")
GROUPS = {f"step3_{group}": group for group in (*jobs.MATRIX_GROUPS, jobs.WALL)}


def classify(reason):
    if not reason or reason.strip().lower() in {"", "unknown", "crashed", "failed"}:
        return "unknown"
    lines = [line.strip() for line in reason.splitlines()]
    last = next((line for line in reversed(lines) if EXCEPTION.match(line) or DEVICE.match(line)), reason)
    match = EXCEPTION.match(last)
    if match and match["name"]:
        name = match["name"].split(".")[-1]
        if hasattr(builtins, name) and name not in {"RuntimeError", "Exception"}:
            return "other"
    return "device" if DEVICE.search(last) else "other"


def read_ledger(path):
    ledger = read_json(path)
    if not isinstance(ledger, dict) or any(not isinstance(row, dict)
            or not isinstance(row.get("previous_attempts"), list) for row in ledger.values()):
        raise ValueError(f"{path}: expected a run_name-keyed ledger with previous_attempts")
    return ledger


def _last_exception(path):
    try:
        with path.open("rb") as stream:
            offset = max(0, stream.seek(0, 2) - 65537)
            stream.seek(offset)
            tail = stream.read(65537)
    except (FileNotFoundError, PermissionError):
        return None
    if offset:
        tail = tail.partition(b"\n")[2]
    lines = tail.decode("utf-8", errors="replace").splitlines()
    for line in reversed(lines):
        text = line.strip()
        if EXCEPTION.match(text) or DEVICE.match(text):
            return text
    return None


def _instant(value):
    if value:
        try:
            instant = datetime.fromisoformat(value)
            if instant.tzinfo is not None:
                return instant.astimezone(timezone.utc)
        except ValueError:
            pass
    return None


@dataclass
class Record:
    kind: str
    source: str
    index: int
    data: dict
    reason: str | None
    seed: int | None
    digest: str | None
    config: Path | None
    start: datetime | None
    log: Path | None
    archive: Path | None


def _records(kind, path, row, work):
    field = "previous_attempts" if kind == "ledger" else "attempts"
    attempts = row[field]
    reasons = row.get("reasons", [])
    if not isinstance(attempts, list) or not isinstance(reasons, list):
        raise ValueError(f"{path}: {field} and reasons must be arrays")
    config = row.get("config_path") or row.get("config")
    for i, data in enumerate(attempts):
        if not isinstance(data, dict):
            raise ValueError(f"{path}: invalid {field}[{i}]")
        indexed = reasons[i] if len(reasons) == len(attempts) else None
        reason = indexed or data.get("reason") or data.get("failure_reason") or data.get("error") or data.get("exception")
        if not reason and i == len(attempts) - 1 and row.get("status") in FAILURES:
            reason = row.get("reason")
        if reason is not None and not isinstance(reason, str):
            raise ValueError(f"{path}: invalid reason at {field}[{i}]")
        seed = data.get("seed") if data.get("seed") is not None else row.get("seed")
        yield Record(kind, path, i + 1, data, reason, seed,
                     data.get("config_sha256") or row.get("config_sha256"), work / config if config else None,
                     _instant(data.get("start_utc")), (work / data["log_path"]).resolve() if data.get("log_path") else None,
                     (work / data["renamed_dir"]).resolve() if data.get("renamed_dir") else None)


def _one(values):
    known = {v for v in values if v is not None}
    return known.pop() if len(known) == 1 else None


def _merge(records):
    """Match full pairs first. A partial key must agree with every other known key."""
    groups = [[r] for r in records]
    for fields in (("start", "log"), ("start",), ("log",), ("archive",)):
        buckets = defaultdict(list)
        separate = []
        for group in groups:
            key = tuple(_one(getattr(r, f) for r in group) for f in fields)
            if None in key:
                separate.append(group)
            else:
                buckets[key].append(group)
        for members in buckets.values():
            flat = [r for group in members for r in group]
            if (len({r.source for r in flat}) == len(flat)
                    and all(len({getattr(r, f) for r in flat} - {None}) <= 1 for f in ("start", "log"))):
                separate.append(flat)
            else:
                separate.extend(members)
        groups = separate
    return groups


def _history(records):
    groups = _merge(records)
    starts = [_one(r.start for r in group) for group in groups]
    before = {i: {j for j, t in enumerate(starts) if t and start and t < start}
              for i, start in enumerate(starts)}
    sources = defaultdict(list)
    for i, group in enumerate(groups):
        for r in group:
            sources[r.source].append((r.index, i))
    for rows in sources.values():
        ordered = sorted(rows)
        for (_, earlier), (_, later) in zip(ordered, ordered[1:]):
            before[later].add(earlier)
    # Close the observed order transitively. Contradictory or incomparable
    # records cannot establish that a particular failure preceded a retry.
    for via in before:
        for previous in before.values():
            if via in previous:
                previous.update(before[via])
    earlier = {i: {j for j in previous if i not in before[j]} for i, previous in before.items()}
    has_later = set().union(*earlier.values())
    order = sorted(earlier, key=lambda i: len(earlier[i]))
    return [(groups[i], bool(earlier[i]), i in has_later) for i in order]


def _path_state(path, roots, is_dir):
    try:
        mode = path.stat().st_mode
        return "present" if (stat.S_ISDIR(mode) if is_dir else stat.S_ISREG(mode)) else "missing"
    except (FileNotFoundError, NotADirectoryError):
        location = path.resolve()
        for root, accessible in roots.items():  # Most specific run root first.
            if location.is_relative_to(root):
                return "missing" if accessible else "not_checked"
        if path.parent.is_dir():
            return "missing"
    except PermissionError:
        pass
    return "not_checked"


def _identity(group, cfg_paths, registered):
    """Keep launch hashes and compare wall-clock jobs on the registered fields."""
    expected = registered["config_sha256"]
    wall = freeze._is_wall_clock(registered["train_config"])
    identities = [{"source": r.source, "seed": r.seed, "config_sha256": r.digest} for r in group]
    normalized, referenced = {}, []
    wall_hashes = set()
    records = {p.with_name("run_record.json") for p in cfg_paths}
    for path in sorted(records | cfg_paths | {r.config for r in group if r.config}):
        if not path.is_file():
            continue
        try:
            cfg = read_json(path)
        except (PermissionError, FileNotFoundError, json.JSONDecodeError) as exc:
            identities.append({"source": str(path), "seed": None, "config_sha256": None, "read_error": str(exc)})
            continue
        if path in records:
            identities.append({"source": str(path), "seed": cfg.get("seed"), "config_sha256": cfg.get("config_sha256")})
            continue
        digest = train.config_sha256(cfg)
        normalized[digest] = (train.config_sha256({k: v for k, v in cfg.items() if k != train.WALL_CLOCK_LIMIT})
                              if wall else digest)
        if wall and path in cfg_paths and train.WALL_CLOCK_LIMIT in cfg:
            template = {**registered["train_config"], train.WALL_CLOCK_LIMIT: cfg[train.WALL_CLOCK_LIMIT]}
            wall_hashes.add(train.config_sha256(template))
        # A saved run config belongs to this attempt. A mutable launch config
        # only supplies evidence for a recorded digest that matches its contents.
        item = {"source": str(path), "seed": cfg.get("seed"), "config_sha256": digest}
        if path in cfg_paths:
            identities.append(item)
        else:
            referenced.append(item)
    pinned = {item["config_sha256"] for item in identities}
    identities.extend(item for item in referenced if item["config_sha256"] in pinned)
    unpinned = [item for item in referenced if item["config_sha256"] not in pinned]
    for item in identities:
        digest = item["config_sha256"]
        comparable = normalized.get(digest) if wall and digest != expected else digest
        item["preregistration_config_sha256"] = comparable
        if comparable is not None:
            item["config_check"] = "match" if comparable == expected else "mismatch"
        elif digest is not None and len(wall_hashes) == 1:
            item["config_check"] = "match" if digest in wall_hashes else "mismatch"
        else:
            item["config_check"] = "not_checked"
    return identities, unpinned


def _failure_reason(group, status, logs, work):
    for kind in ("ledger", "queue"):
        evidence = {r.reason: r.source for r in group if r.kind == kind and classify(r.reason) != "unknown"}
        if evidence:
            category = _one(classify(reason) for reason in evidence) or "unknown"
            return "\n".join(evidence), _one(evidence.values()), category
    if status in {"nan", "interrupted"}:
        return status, "status", "other"
    for log in logs:
        if log["check"] == "present":
            reason = _last_exception(work / log["path"])
            if reason:
                return reason, log["path"], classify(reason)
    return "unknown", None, "unknown"


def _describe(group, registered, roots, work, directory, retry, later, issue):
    states = {r.data.get("status") for r in group} - {None}
    status = _one(states - {"running"}) or _one(states) or "unknown"
    if states and states <= FAILURES and status == "unknown":
        status = "failed"
    if not states and any(r.kind == "ledger" or r.data.get("exit_code") not in (None, 0) for r in group):
        status = "failed"
    failure = status in FAILURES
    paths = {}
    cfg_paths = set()
    for key in ("renamed_dir", "log_path"):
        paths[key] = []
        for raw in sorted({r.data[key] for r in group if r.data.get(key)}):
            path = work / raw
            state = _path_state(path, roots, key == "renamed_dir")
            paths[key].append({"path": raw, "check": state})
            if state == "missing":
                issue("missing_" + key, raw)
            if key == "renamed_dir" and state == "present":
                cfg_paths.add(path / "config.json")
    if directory and not paths["renamed_dir"]:
        cfg_paths.add(directory / "config.json")
    identities, referenced = _identity(group, cfg_paths, registered)
    expected_seed = registered["train_config"]["seed"]
    for item in identities:
        seed = item["seed"]
        item["seed_check"] = "not_checked" if seed is None else ("match" if seed == expected_seed else "mismatch")
    checks = {}
    for field, check, expected in (("seed", "seed_check", expected_seed),
                                   ("config_sha256", "config_check", registered["config_sha256"])):
        verdicts = {row[check] for row in identities}
        checks[field] = next(v for v in ("mismatch", "match", "not_checked") if v in verdicts)
        if retry:
            for observed in sorted({row[field] for row in identities if row[check] == "mismatch"}, key=str):
                issue(field + "_mismatch", f"记录值 {observed}，预注册值 {expected}")
    reason = reason_source = category = None
    if failure:
        reason, reason_source, category = _failure_reason(group, status, paths["log_path"], work)
        if later and category != "device":
            issue("retry_after_" + category, reason)
    return {"status": status, "start_utc": next((r.data["start_utc"] for r in group if r.data.get("start_utc")), None),
            "has_earlier_attempt": retry, "has_later_attempt": later, "reason": reason, "reason_source": reason_source,
            "classification": category, "seed": _one(item["seed"] for item in identities),
            "config_sha256": _one(item["config_sha256"] for item in identities), "checks": checks,
            "identities": identities, "unpinned_config_files": referenced, **paths,
            "sources": [{"kind": r.kind, "path": r.source, "index": r.index,
                "status": r.data.get("status"), "start_utc": r.data.get("start_utc"), "reason": r.reason} for r in group]}


def _final_status(queues, history):
    # An empty dispatch has no new attempt yet. Prefer its explicit queue
    # state when all other queues describe only ledger-listed previous attempts.
    empty = {row["status"] for _, row in queues if not row["attempts"]}
    if empty and all(any(r.kind == "ledger" for r in group) for group, _, _ in history):
        return _one(empty) or "unknown"
    current = set()
    for group, _, later in history:
        if not later:
            sources = [r.source for r in group if r.kind == "queue"]
            if not sources:
                return "unknown"
            current.update(sources)
    return _one(row["status"] for path, row in queues if path in current) or "unknown"


def _planned_groups(work):
    path = work / "step3_matrix.json"
    planned = {}
    if path.is_file():
        for group, row in read_json(path)["groups"].items():
            token = {"strong": "_strong", jobs.WALL: "_wall"}.get(group, "")
            for setting, candidate, seed in product(row["settings"], row["rows"], row["seeds"]):
                planned[f"{setting}{token}_{candidate}_s{seed}"] = group
    return planned


def _check_output(out, inputs, directories, roots, names):
    parts = {part for root in roots if out.is_relative_to(root) for part in out.relative_to(root).parts}
    if (any((out / name).resolve() in inputs for name in ("retries.json", "retries.md"))
            or any(out.is_relative_to(directory) for directory in directories)
            or any(part == "_queue" or re.sub(r"\.(crash|failed|interrupted)\d+$", "", part) in names
                   for part in parts)):
        raise ValueError(f"retry products would overwrite audit inputs or enter a run directory: {out}")


def audit(work, preregistration, ledger_paths, out):
    work, prereg = Path(work).resolve(), Path(preregistration).resolve()
    check = freeze.verify_preregistration(prereg)
    reg, digest = freeze.load_preregistration(prereg)
    if not check["ok"] or digest != check["digest"]:
        raise ValueError(f"preregistration verification failed: {check['code_mismatch']}")
    expected = {job["train_config"]["run_name"]: job for job in reg["jobs"]}
    found, queued = _locations(work, reg, prereg.parent, expected)
    ledgers = {p: read_ledger(p) for p in sorted({Path(p).resolve() for p in ledger_paths})}
    planned = _planned_groups(work)
    roots = {work, *(base / p for base in (work, prereg.parent) for p in reg["run_roots"]),
             *(Path(path).parents[2] for rows in queued.values() for path, _ in rows),
             *(p.parent for paths in found.values() for p in paths if p.parent.name in GROUPS)}
    roots = {p: p.is_dir() for p in sorted({p.resolve() for p in roots}, key=lambda p: len(p.parts), reverse=True)}
    queue_files = sorted({path for rows in queued.values() for path, _ in rows})
    config_index = work / "step3_job_configs.json"
    inputs = {prereg, *ledgers, config_index.resolve(), (work / "step3_matrix.json").resolve(),
              *(Path(path).resolve() for path in queue_files)}
    if config_index.is_file():
        inputs.update((work / p).resolve() for p in read_json(config_index))
    directories = {p for paths in found.values() for p in paths}
    issues, results = [], {}
    classes = dict.fromkeys(CLASSES, 0)
    by_group, distribution = {}, Counter()
    for name, job in expected.items():
        records = []
        for path, ledger in ledgers.items():
            if name in ledger:
                records.extend(_records("ledger", str(path), ledger[name], work))
        queues = sorted(queued[name], key=lambda entry: entry[0])
        for path, row in queues:
            records.extend(_records("queue", path, row, work))
        history = _history(records)
        latest = [group for group, _, later in history if not later]
        final_status = _final_status(queues, history)
        group_paths = [*found[name], *(Path(path) for path, _ in queues)]
        for r in records:
            if r.log:
                inputs.add(r.log)
                group_paths.append(r.log)
            if r.config:
                inputs.add(r.config.resolve())
            if r.archive:
                directories.add(r.archive)
                group_paths.append(r.archive)
        observed_group = _one(GROUPS[p] for path in group_paths for p in path.parts if p in GROUPS)
        group_name = planned.get(name) or observed_group or "unknown"
        attempts = []
        for index, (group, earlier, later) in enumerate(history, 1):
            def issue(code, detail):
                issues.append({"run_name": name, "attempt": index, "code": code, "detail": detail})

            current = (len(latest) == 1 and not later and any(r.kind == "queue" for r in group)
                       and final_status in {"running", "completed", "nan", "interrupted"})
            directory = _one(found[name]) if current else None
            attempt = _describe(group, job, roots, work, directory, earlier, later, issue)
            attempts.append({"number": index, **attempt})
            inputs.update(Path(item["source"]).resolve() for item in attempt["identities"])
        failures = sum(row["classification"] is not None for row in attempts)
        retries = max(0, len(attempts) - 1)
        if retries > 2:
            issues.append({"run_name": name, "attempt": None, "code": "retry_limit_exceeded", "detail": f"{retries} > 2"})
        results[name] = {"group": group_name, "registered_seed": job["train_config"]["seed"],
                         "registered_config_sha256": job["config_sha256"], "attempt_count": len(attempts),
                         "failure_count": failures, "retry_count": retries, "final_status": final_status, "attempts": attempts,
                         "queues": {path: row["status"] for path, row in queues}}
        distribution[retries] += 1
        counts = by_group.setdefault(group_name, Counter())
        counts.update(jobs=1, retried_jobs=int(retries > 0), attempts=len(attempts), failures=failures, retries=retries)
        for row in attempts:
            if row["classification"]:
                classes[row["classification"]] += 1
    _check_output(out, inputs, directories, roots, expected)
    return {"kind": "retries", "split": None, "preregistration": str(prereg), "preregistration_digest": digest,
            "frozen_digest": None, "sources": {"retry_ledgers": list(map(str, ledgers)), "queues": queue_files},
            "result": {"jobs": results, "summary": {"by_classification": classes, "by_group": by_group,
                       "retry_distribution": dict(sorted(distribution.items()))}, "issues": issues}}


def markdown(result):
    summary, issues = result["summary"], result["issues"]
    groups = summary["by_group"]
    return "\n\n".join(["# 补跑合规审计", f"预注册作业 {len(result['jobs'])} 个，审计问题 {len(issues)} 项。"
        " [逐作业证据](retries.json)", "## 各组尝试与补跑",
        table(["组", "作业", "有补跑的作业", "尝试", "失败", "补跑"],
              ([g, v["jobs"], v["retried_jobs"], v["attempts"], v["failures"], v["retries"]] for g, v in groups.items())),
        table(["失败分类", "失败尝试数"], summary["by_classification"].items()),
        table(["每作业补跑次数", "作业数"], summary["retry_distribution"].items()), "## Issues",
        table(["作业", "尝试序号", "问题", "详情"], ([i["run_name"], i["attempt"] or "—", i["code"],
              " ".join(i["detail"].splitlines())] for i in issues))])
