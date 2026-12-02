# Fifty-slide editable LeafLab presentation

> For agentic workers: use executing-plans and verification-before-completion. The user approved the storyline and implementation on 30 October 2026.

Goal: deliver 44 main slides and six hidden, editable Q&A backups with short synchronized notes, using the expert's actual template.

Architecture: extend the existing native Artifact Session, retain the two expert masters and eleven layouts, reuse corrected source diagrams and exact evidence, and add ten focused pages. Export a new PowerPoint without overwriting the reviewed 40-slide file.

Tech stack: first-party Artifact Session, native PowerPoint objects, bundled presentation finalizer, read-only package checks, desktop PowerPoint visual inspection.

Constraints: no demo edits or runtime actions; no training/inference; preserve user changes; no new cloud destination; no Git commit/publication. Reuse the existing isolated worktree. Private generated files stay outside Git. Existing 40-slide checks pass (12/12); 128 MiB incoming storage preflight passed.

## Work

- [x] Add and test the 50-page manifest: source mapping, short scripts, exact timing and scientific boundaries.
- [x] Extend the native template deck, add focused method/follow-up pages, replace notes and folios, preserve accurate connector topology.
- [x] Render and review every page; obtain bounded reviews from the existing presentation and CV owners; repair findings.
- [x] Export and validate editable PowerPoint, inspect in PowerPoint, verify unchanged demo fingerprints, deliver scripts/run sheet and honest QA.

Completed: [final artifact and verification](../../TEMPLATE_FIFTY_PRESENTATION_QA_20261030.md). 24 focused tests pass; actual desktop PowerPoint checks completed. No demo changes.

Authority: docs/presentation/LEAFLAB_FINAL_STORYLINE_20261030.md. Timing: 17 minutes narration + 5 minutes demo + 1 minute buffer; members 7:20 / 7:20 / 8:20. Human rehearsal and projector acceptance remain separate.
