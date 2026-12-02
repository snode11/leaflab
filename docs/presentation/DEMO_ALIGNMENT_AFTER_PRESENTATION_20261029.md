# Demo alignment after the presentation

**30October — user has now authorized this alignment.** The final fifty-slide
deck and slide41 run sheet govern the current
[additive implementation](../superpowers/specs/2026-10-30-presentation-demo-alignment-design.md).
The earlier task boundary below remains history: the presentation-only turn
did not edit the app. This new task adds saved presentation mode while retaining
the old preview, tools, scientific evidence and finished PPT unchanged.

This is a handoff for the user's next demo-refinement stage. It is not permission
to change the app, run models, collect data, train or rent compute in the current
presentation-only task.

## Presentation contract

Use the same Flowers editorial identity: warm ivory, forest green, lilac for the
teaching comparison, restrained terracotta for changed input and limitations,
large serif headings and authentic photographs. Keep an image-operated workspace,
not thirty-four slides turned into thirty-four app pages. A different slide
typeface need not force a new web-font dependency or an app theme replacement.

The presenter should be able to explain each action in one sentence:

| Stage | Presenter action | What the audience learns |
|---|---|---|
| Tomato original | Show one photo and its actual three-category result | The practical task and the current supported classes |
| Changed view | Submit one explicit crop, or explicitly replay its recorded output | Input changes can change a prediction, without proving improvement |
| Flowers comparison | Give A17 and B17 the same flower photograph | Same student architecture, different earlier training guidance |
| Pull apart | Move Whole / Nine details / Together | Actual input captures and measured branch outputs differ |
| Counterexample | Select the retained regression | A higher average does not help every photograph |
| Complete study | Open the full A/B result, then return | The measured gain comes from the complete evaluation, not selected cases |

The five-minute route has six segments and only 323 spoken words. It leaves
operation/observation time instead of padding with menus. Finish early rather
than add arbitrary clicks. The audience watches the presenter; it need not learn
an evidence-management system. Every visible choice must have a visible effect
or be removed from the primary path.

## Facts that must remain separate

- Flowers official-test A/B evidence: 6,149 photographs, 102 classes, three
  fitted seeds. Mean macro recall 86.8187% / 91.2143%, +4.3956 pp. A17/B17 examples
  are individual fitted models, not the three-seed means or a seed ensemble.
- The full C recipe and disrupted D control stay available in research detail.
  C-B is a smaller supported gain; C-D explanation is unresolved. Do not silently
  replace the A17/B17 demo with another checkpoint or assign B vectors to C.
- Tomato is a three-category classifier, not a lesion detector or validated
  healthy/background/unknown screen. Cropping changes input geometry. A source
  label for the whole photo does not become a verified crop label.
- Saved replay and native inference remain explicit modes. A previous completed
  crop keeps its own pixels, scores and request binding; a new draft is unscored.
- Whole/detail/together are three discrete measured vectors with fixed equal
  fusion, not adjustable weights or independent scores for each detail tile.
- Negative adaptive, Bridge and feature-transfer findings remain accessible,
  without pretending they repair one another or the Tomato application.

## Genuine research work remains optional and separate

Reliable Tomato input rejection needs representative healthy, background and
unsupported examples, a frozen evaluation plan and validation. Training may be
needed, but no training or model capability is promised by visual polish.
Do not invent a confidence threshold or mark visually green pixels healthy.
The user's background-crop observation is a real reason for this next task,
not a reason to hide the result or manufacture a successful crop demonstration.

## Existing state to preserve

Keep the current connected demo, all user browser spaces, native results and
same-request recovery, the original app entries and useful local services.
Do not reset command allowances, replace unsaved work or repeat completed
native QA merely to align copy. Start the later stage from the current verified
app and the user's current session, using a new owned browser test workspace if
testing is needed. This presentation turn makes no app change.
