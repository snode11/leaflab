# Simple speaking scripts implementation plan

> Existing Presentation owner prepares the script/notes revision; Main reviews meaning and readability, verifies native notes and delivers. No replacement team, approval loop or Git commit.

**Goal:** Give all three speakers natural English they can understand, remember and say aloud while preserving the existing research story.

**Architecture:** Keep every visible slide and the demo unchanged. One source of simplified narration generates the three member scripts, an all-slide memory sheet, a short demo cue sheet and updated speaker notes in a new editable deck. Preserve exact evidence, citations, diagram geometry and hidden Q&A status.

**Approach:** Each slide gets one 2–5 word cue, 2–4 short spoken sentences and one pointing action. Explain necessary terms once in plain language. Put optional technical answers in Q&A, not in every sentence. Do not remove qualifications that change the claim. Recalculate speech-only timing at 110 words/minute and distinguish it from planned pauses and the five-minute operated demo.

## Scope and sources

- Source: `LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx`, SHA256 `5e1fa7026216d251b13e5fb532c070cd5f7e502838dbbf5ee196daebe6d1e043`.
- Preserve 44 main slides, six hidden Q&A backups, member1 slides1–18, member2 slides19–36 and member3 slides37–44 plus the demo.
- Keep current Tomato/Flowers models, A/B/C/D meanings, complete-study values, harms, uncertainty, source populations and Run/Load/calculate distinctions.
- Do not rewrite app source, operate models, restart the local service, train, rent, publish or push Git.
- Outputs: new dated simple-script deck and three member scripts, memory cues, demo cue sheet and a small delivery ZIP. Old files remain.

## Checklist

- [x] Read all current scripts, final handoff and accepted deck source.
- [x] Set the short cue / natural Say / one Point format; use the user's request as approval for this bounded rewrite.
- [x] Admit at most128MiB for source-preserving notes export, useful native checks and final delivery; no model/data copies.
- [x] Existing Presentation owner writes all50 scripts and common cues; Main reads every spoken line for clarity and factual meaning before export.
- [x] Check actual word counts and timing; keep the demo inside its five-minute slot, not double-counted narration. Do not pad the script to force old timestamps.
- [x] Update only speaker notes using the public presentation API; preserve native objects and exact citations. Verify source/output layout, chart/workbook and image identity.
- [x] Inspect native PowerPoint notes for representative technical, result and demo pages; visual slides remain unchanged.
- [x] Read back delivered scripts/deck/ZIP and record concise status, contribution, weekly, registry and handoff updates.

## Acceptance

The script should sound like a student explaining the work to a new audience, not reading an audit report. Technical labels still match what the audience sees. Difficult definitions are short and examples concrete. A memory cue should recover the point without memorizing every word. Timing is a calculated plan until the three humans rehearse it.
