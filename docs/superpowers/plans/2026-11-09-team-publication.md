# Current Flower Lab team publication implementation plan

> **For agentic workers:** Execute inline with superpowers:executing-plans. No replacement team, live service restart, new model execution or new training is needed.

**Goal:** Publish the existing completed Flower Lab source and current editable presentation material to the existing private oba00/leaflab repository so teammates can update their copies.

**Architecture:** Keep source, tests and compact authored records in the current team branch. Share the already-produced PPTX/PDF and Member 3 packet as private Release assets, not Git blobs. Preserve every existing demo journal, model and user tab.

**Tech Stack:** Git, GitHub CLI, existing Python/Node test environments and the project storage guard.

## Constraints

- Existing branch codex/team-demo-2026-10-26; no force push or main-branch merge.
- Git storage policy: 5 MiB changed blob, 20 MiB aggregate changes, 100 MiB tree, 1 GiB Git storage. No model, data archive, journal, cache or generated scratch tree in Git.
- No new training, inference, model downloads, service restart or replacement of the presentation files.
- Preserve the 32-slide source deck unchanged. The current Member 3 guide overrides its older rehearsal passage; it does not silently change speaker notes.
- Private repository/team distribution only, not public publication or a claim of fresh-machine native readiness.

## Tasks

- [x] Inventory candidate source and existing artifacts; run storage preflight. Exclude output/ and node_modules before exact-path staging. Scan candidate text for credentials without printing possible secrets.
- [x] Run the complete presenter/workshop frontend suite, focused backend/startup/storage checks and feature-transfer unit tests. Check the generated presenter entry, Python syntax and whitespace. Resolve actual failures before committing.
- [x] Update README and a current teammate guide: branch update, exact existing evidence release/hash, separate native asset boundary, tests, presentation release and Member 3 replacement instructions.
- [x] Stage the explicit reviewed source/test/document list. Run the mandatory staged storage/size gate; inspect staged names and diff. Commit and normal-push the existing branch, then compare remote and local commit IDs.
- [x] Create one private repository Release targeting that pushed commit. Upload existing PPTX/PDF, Member 1/2 scripts, team/Q&A material, font/license files and the latest Member 3 ZIP without modifying or repacking them. Read back asset byte counts/digests before publishing the draft.
- [x] Record the verified commit/release URLs and remaining human rehearsal/native-provisioning boundaries in status, next actions, contribution and weekly handoff records.

Source commit 7dbf9cf and tag were read back from GitHub. Published Release 438891786 has 21 assets / 18,463,569 bytes with matching stored SHA256 digests. Final publication-record commit/push synchronization is checked in the closing operation, rather than embedding that commit's own hash into itself.

Source changes in this task are publication documentation and generated-output exclusions, not a product redesign. No new product test is required for prose; existing source behavior is covered by the fresh suites above.
