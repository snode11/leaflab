# Main deck and separate Q&A guide implementation plan

> For agentic workers: reuse the registered Presentation owner for the deck. Main owns the guide, verification and integration. Do not create replacement agents.

**Goal:** Deliver the unchanged 44 main slides without Q&A slides, plus a complete, readable Q&A preparation PDF.

**Architecture:** Remove the final six slides from the latest accepted 50-slide deck through the public presentation API. Preserve all main-slide package parts, notes and native objects. Build the separate PDF from a source-backed Markdown guide with short answers and optional detail.

**Tech stack:** Artifact Tool, source-preserving PPTX package checks, ReportLab, pypdf, pdfplumber and Poppler.

## Constraints and acceptance

- Preserve the original 50-slide deck, existing script PDFs and demo.
- Main slides 1-44 retain exact scientific content and editable objects.
- Q&A slides 45-50 are removed, not hidden.
- The guide includes all six backup topics and likely method, evidence and demonstration questions.
- Existing results only. No inference, model loading, training, GPU, service change, commit or push.
- A 128 MiB bounded write admission passed before work. No redundant expanded evidence tree.

## Tasks

- [x] Read the accepted narrative, final-test methods/findings and follow-up reports.
- [x] Assign the deck-only removal to the existing Presentation owner.
- [x] Author `docs/presentation/LEAFLAB_COMPLETE_QA_PREPARATION_20261102.md` with 40 questions, short answers, deeper answers, boundaries and sources.
- [x] Obtain one bounded scientific-meaning review from the existing C owner; close concrete issues.
- [x] Export the guide with embedded Instrument fonts. Verify all source text, page bounds, fonts and every rendered page.
- [x] Verify the new 44-slide package, retained part identity, native objects and final slide order; inspect it in PowerPoint.
- [x] Deliver the new PPTX, PDF and editable guide in Downloads without overwriting previous files.
- [x] Record the final paths, hashes and limits, and remove task-created redundant intermediates.

This follows the explicit user request and existing no-routine-approval direction. No creative redesign or new research scope is proposed.
