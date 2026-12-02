# Flowers-only presentation and connected demonstration

## Authority and scope

The user reports the teacher permits a Flowers-only presentation, requests 30–35 slides maximum, and asks us to refine the demo and PPT while away. This supersedes the former Tomato-first presentation requirement. Proceed with bounded implementation decisions without asking for another design approval. Preserve Tomato and earlier deliverables, but remove Tomato from the main talk and default demo entry. No training, GPU, new dataset collection, or scientific-result changes.

## Chosen story

**Can more specific teaching improve a small flower recognizer without needing the large teacher during use?**

Use 32 editable slides in the existing expert template. Alternatives considered: merely deleting Tomato pages leaves repeated previews and too many side studies; replacing the deck with a short sales story loses the controlled experiment. Keep the recognizer, A/B change, fair test, gains and harms, mechanism caveat, then demonstrate actual input sensitivity.

Map the current 44-slide source to 32 slides using old positions:
`1,5,6,8,10,11,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,41,42,44`.

Revise cover, contribution, teacher, follow-up, demo, limits and conclusion content where needed. The old adaptive slide becomes a compact summary of validation-only follow-ups (adaptive, Bridge, feature transfer), separate from the official-test comparison. No Tomato in visible slides or spoken scripts. Do not hide removed pages: the delivered deck has exactly 32 visible slides, no Q&A slides. Keep all Q&A in a separate guide.

Members: 1 covers 1–14 (recognizer and A/B), 2 covers 15–28 (controls, evaluation, findings), 3 covers 29–32 and operates a five-minute Flowers demo. Use short Say / Remember / Point scripts and handovers, target 20–23 minutes including demo at 110 words/minute with explicit pointing allowance. Report calculated, not rehearsed, timing. Never pad by making the audience enter text.

## Demonstration

Keep the established ivory/forest/lilac Flowers theme, actual tools, photo library and all completed responses. Main entry `/demo` opens the existing full-page Flowers image workshop, not a new wrapper or iframe. Flowers is the visible presentation identity; Tomato stays accessible from More as a separate previous task. Keep direct historic URLs and source/result restoration valid.

Main path: choose a flower photograph; compare A17 (ordinary global teaching) and B17 (view-matched teaching) on the same pixels; edit a view or paint what remains; explicitly run or load the exact saved input; compare change; open the ten actual inputs and branch outputs; use Response Reel to compare completed trials; return to whole-study evidence. Same source/selection travels wherever supported. Inputs and class scores remain real. A saved result must never become labelled a fresh execution.

The presenter must know: which two student models run, teacher is training-only, same checkpoint and input protocol, whether action loads or runs, running/queued/failed/completed state, and which completed input a result belongs to. No automatic model calls. Opening, navigation, replay and draft editing do not consume allowance. No server restart or private browser-state reset for this UI change.

## Immutable scientific distinctions

- Main study: Oxford Flowers102, 1,020 train / 1,020 validation / 6,149 official test, 102 classes, 20 epochs, seeds 17/29/43, twelve separate fits.
- A already has global teacher guidance; B adds matched views. C adds relative term. D retains matched views and disrupts only relative pairing.
- Mean macro recall A 86.8187%, B 91.2143%, B−A +4.3956 pp; display 86.82%, 91.21%, +4.40 pp independently rounded.
- B versus A: 1,182 corrections and 417 regressions count seed-photo pairs, not unique photographs; 86 classes improve, 11 tie, 5 worsen.
- Conditional intervals hold fitted models and classes fixed, not general seed uncertainty. C−D interval spans zero. Better recipe is supported; intended pairing mechanism remains unresolved.
- Demo A17/B17 alone does not reproduce the three-seed test. Library images are training references; edited-view truth may be unknown; high scores are uncalibrated. Branch reweighting is arithmetic, not a trained model or causal explanation.
- Adaptive, Bridge and feature-transfer outcomes remain exposed-validation follow-ups, never mixed with official-test scores.

## Acceptance

1. 32-slide native editable deck, preserved template masters/fonts/geometry, correct diagrams and slide numbers, synchronized short notes and three script PDFs.
2. Flowers-only story with fair-test conditions, gains AND harms, one concise follow-up summary, honest limitation, conclusion and exact demo route.
3. No source or saved-state deletion. Existing preview launchd owner remains alive. No weights/caches/large output committed.
4. Automated frontend regressions and source checks plus real browser navigation, source selection, changed-view result, ten-view inspection, Response Reel and study return. Record actual inference separately from generated tests; reuse exact completed results where possible.
5. Render and inspect every final slide; inspect script PDFs; check slide count, hidden flags, native tables/chart/workbook, citations, note/text match and source integrity.
6. Deliver final PPTX, PDF preview, scripts and compact team pack. Old editions remain intact but clearly superseded for this presentation.
