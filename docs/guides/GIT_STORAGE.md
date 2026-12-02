# Git storage policy and cleanup — 21 October 2026

## Permanent prevention rules

The user's follow-up makes purpose-based, bounded storage the default. Bulk
models/data/raw outputs/download caches stay out of Git and LFS. The current
small source/evidence checkout is intentional, not permission to refill it.

**Installed and verified:** 88 focused tests passed independently by Main;
Member C's single cache-path finding is closed, final ACCEPT C0/I0/M0. The
actual local hook matches the tracked template and current preflight passes.
[Verification receipt](../outputs/maintenance/20261021/storage-guardrails-verification.json).

`tools/storage_guard.py` and `.githooks/pre-commit` implement these limits:

| Gate | Limit |
|---|---|
| Changed staged blob | 5 MiB each |
| Changed staged blobs together | 20 MiB |
| Entire staged tree | 100 MiB |
| Local Git common storage | 1 GiB |
| Free disk reserve before bulk writes | 25 GiB + twice declared incoming bytes |

Changed model/array/archive/cache/private-state files and LFS pointers are
refused even if tiny or force-added. Small PDF/application assets and reviewed
compact output JSON/CSV/source/receipts are allowed within the size limits.
The guard inspects index metadata and only bounded pointer headers; it never
loads models, deletes artifacts, downloads anything or starts background work.

Before any material download, transfer, extraction or packaging:

```sh
python3 tools/storage_guard.py --preflight --incoming-bytes 104857600
```

That example declares 100 MiB of expected incoming material; use the real
estimate, including expanded/temp/cache copies. Unknown-size bulk work is not
admitted. First reuse an existing canonical asset. Keep one useful canonical
copy, not per-package model copies, duplicate caches and expanded archives.
Clean temporary/generated transport artifacts at task completion once canonical
custody and active-consumer checks permit; never automatically delete unique
results or user files. Public pretrained weights without a current concrete
purpose should not be downloaded or retained merely for possible future use.

Before staging/committing:

```sh
python3 tools/storage_guard.py --staged --preflight
```

The checked-in hook is installed locally only after focused tests and review;
an installation result is recorded in the current verification receipt. A fresh
clone must install it too, without overwriting an existing unrelated hook.
The installed hook also applies to linked worktrees. An older checkout without
`tools/storage_guard.py` refuses commits until the guard is included; do not
disable the hook as a workaround.
Do not bypass it with `--no-verify`, a hooksPath override or force-added bulk.
Git hooks are not OS quotas: some app snapshot clients explicitly disable
hooks. Ignore rules and mandatory preflight therefore remain essential. No
claim is made that arbitrary external programs cannot consume disk space.

Automatic Git LFS smudge downloads are also disabled in this repository's
local configuration (`filter.lfs.process = git-lfs filter-process --skip` and
`filter.lfs.smudge = git-lfs smudge --skip -- %f`). Existing clean/required
settings and LFS hooks are preserved. The configuration is shared by the linked
worktrees, not global. A historical checkout may leave small LFS pointer files;
do not interpret those as missing model permission to restore unused weights.
Explicit fetch commands remain possible and require the same purpose/preflight
policy. Existing admitted model files were not modified or downloaded.

The existing LeafLab case-store 2 GiB quota and 15 GiB free-space floor are
unchanged; this new 25 GiB project-write reserve is separate. The instruction
is persistent in [AGENTS.md](../AGENTS.md). No scheduled cleaner or automatic
archive/model deletion is installed.

---

The user requested cleanup of the approximately 257 GB `.git` directory and a
commit of useful project work. Main owns Git mutations; Member C provides the
bounded independent safety review. This is repository housekeeping, not a new
experiment or a change to the qualified final-demo acceptance.

## Cause established before cleanup

- Initial allocated `.git` usage: about 245 GiB (roughly 263 GB); only 28 GiB
  filesystem space remained. Finder's decimal estimate and `du` need not match.
- Git reported 144.92 GiB of garbage, 45.98 GiB of valid packs and 21.00 GiB of
  loose objects. The LFS cache occupied about 33 GiB.
- There were 305 unfinished `tmp_pack_*` files, initially 151,029,456,415 bytes.
  Repeated app-owned `git add --sparse --pathspec-from-file=-` operations were
  observed. Ordinary branch/tag reachable objects occupied only 5,702,725 bytes;
  automatic `refs/codex/turn-diffs/` snapshots accounted for the bulky reachable
  material, including recovery fragments, large traces and duplicate models.
- Existing ignore rules missed `.part`, `.partial`, nonstandard archive names,
  generic `.bin` weights and very large JSON/JSONL output. This let working
  research storage be captured repeatedly as Git objects. The specific reason
  every historical add was interrupted is not established.

## Retention and commit boundary

Git retains application/research source, tests, plans, reports, authored document
sources, project records and deliberately selected compact evidence. The
`outputs/` working store is ignored by default. Promote an exact reviewed compact
file with `git add -f <exact-path>`; tracked evidence remains tracked thereafter.
Do not use a forced whole-output-directory add. Review staged sizes and secrets
before committing. Machine-private state and bulk transfer/model formats are
also ignored independently of location.

Necessary demo weights, initializer, dataset photographs, raw scientific results
and canonical preservation archives remain on disk; excluding them from Git is
not deleting them. The source checkout is not a self-contained model/data bundle.
There is no configured Git remote, so a local commit is **not an off-machine
backup**. Existing custody inventories still govern the unique research archive.

## Bounded cleanup plan and safeguards

1. Inventory abandoned temporary packs; check open handles and preserve active
   files. Remove only validated temporary garbage, not valid packs by filename.
2. Correct ignores and commit the explicit useful source/evidence selection.
3. Remove only enumerated disposable `refs/codex/turn-diffs/` undo snapshots once
   current useful work is committed. This discards assistant turn-level undo,
   not ordinary branch/commit history. Preserve all normal refs, reflogs,
   stashes, worktree indexes and all current working files.
4. With Git writers quiescent, use normal Git garbage collection, never an
   aggressive repack or a blanket `.git` removal. Disable reflog expiration
   and linked-worktree pruning for that invocation. Remove only eight exact LFS
   weight-cache files matched to the previous verified public/duplicate-shard
   cleanup ledger; preserve both tokenizers and the admitted Gemma store. Do not
   use broad LFS pruning or infer any remote-storage guarantee.
5. Verify repository connectivity, refs, working status, actual disk usage and
   necessary demo asset presence. Record measured final results below.

Local automatic GC/maintenance remains disabled to avoid unreviewed
space-hungry concurrent repacking. This does not itself disable app undo snapshots;
the output exclusions address their bulk input. No global app setting is changed.

## Verification, limitations and handoff

Initial bounded temp cleanup reduced `.git` to about 102 GiB and increased free
space from 28 to 167 GiB. The executed cleanup then reduced `.git` to **about
67 MiB** (66 MiB at the first post-GC check), with about **269 GiB free**.
The useful source/evidence milestone is committed as `a372e46b` (3,283 changed
files); this final cleanup record is integrated separately at closeout.

Main SHA-256 verified and removed eight exact LFS cache files totaling
35,010,336,736 bytes, matched to the prior public/duplicate-shard ledger. Both
tokenizers and the admitted Gemma originals remain. Exactly eight listed
assistant turn-diff refs were deleted with expected-OID guards after the useful
work commit. Normal GC completed with normal reflog expiration and worktree
pruning disabled. `git fsck --full --no-dangling` returned 0; Git reported zero
loose objects/garbage and one 28.14 MiB pack. All 12 normal refs were unchanged
after the source commit, 28 protected index/reflog files matched exactly and
all 13 linked worktrees remained. Twenty-four required demo asset/source SHA
checks passed; all four saved-case photographs remain present. No new inference
or training was run to perform these checks.

The obsolete assistant undo snapshots and unreferenced objects were permanently
discarded; no 257 GB backup copy was created. Ordinary committed history,
working research archives and needed models/data were not removed. Public Qwen
cache shards can be reobtained if ever needed; the gated Gemma store originals
were retained. No remote download or off-machine backup verification occurred.
See the exact [inventory](../outputs/maintenance/20261021/git-cleanup-inventory.json)
and [result](../outputs/maintenance/20261021/git-cleanup-result.json).

Rubric impact: reproducibility and prototype preservation, not scientific gain.
Evidence: actual `du`/`df`, `git count-objects`, refs/reachability, `lsof`, LFS
dry-run and current staging inspection. Assumptions: no competing Git writer at
the destructive step; canonical assets remain at their admitted paths. Files
changed for this policy: `.gitignore`, `.gitattributes` and this document, plus the compact final
record integration. Self-review: current work and needed assets must be retained;
old demo D11/D21/D24 exceptions remain unchanged. Next handoff: ordinary project
use under the storage policy, without replaying completed cleanup or research.
