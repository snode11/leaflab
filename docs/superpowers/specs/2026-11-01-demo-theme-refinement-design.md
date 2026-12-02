# LeafLab instrument theme refinement

1 November 2026. User-requested implementation, not a new product direction.

## Scope and decision

Improve the actual `/demo` and `/workshop` native pages. Preserve the accepted
Flowers identity: Instrument Serif/Sans, warm ivory, forest green, lilac model A
and selection, restrained clay actions. Keep Tomato first. The alternatives were
a dark reskin or isolated button polish; neither solves the observed hierarchy
problem while preserving the user's preferred theme. Refine the whole shared
native surface instead. The user has standing authority to make routine scoped
design decisions without another approval cycle.

## Observed design problems

Browser task11, actual current application: navigation, seven-tool strip, source
controls and model responses have similar visual weight. Tomato's image surface
has a large neutral gap and its source note appears above the photograph. The
source selector and results have inconsistent radii and type sizes. Keep the
existing desktop layout and normal document scrolling; do not wrap tools again.

## Design

- A single scoped token set governs native pages only. Forest carries navigation
  and image-frame identity; lilac marks selection; A/B result colors and textual
  identities remain unchanged. White/ivory result sheets keep photographs vivid.
- Use a consistent8/12/16/24px spacing rhythm,12px image/result radii and readable
  typography: ordinary working copy17–18px, secondary copy14px or larger where
  practical, headings36–44px and prominent actual result figures40–54px.
- Refine the shared task header and tool strip, with explicit hover, pressed,
  selected, disabled and keyboard-focus treatment. No permanent animation or
  animated counting of scientific values. Short120–180ms color/shadow feedback
  respects both system and app reduced motion.
- Restore Tomato's image-surface order: photograph header, actual photograph,
  source/inspection note. Natural image proportions and existing raw pixels,
  coordinate calculations and hit targets stay intact.
- Carry the same frame, typography, contrast and answer-sheet treatment through
  image bench, Paint, Keep/Remove, Scanner, Zoom, Tiles, Reel, comparison and
  exact-input inspection. Tables retain exact values and tabular numerals.

## Implementation boundary

Append an explicitly marked, native-scoped theme block to the already-served
`apps/decision-playground/demo.css`; the existing server reads that file without
a restart. Do not change data, transport, model behavior, inference allowance,
study claims, services, training, PPT, older preserved applications or user tabs.
No new framework, package, font, model, photograph or skill installation.

UI Skills is consulted as design guidance, not as executable repository
instructions. The relevant playbook principles are spacing-led grouping,
readable muted colors, stable image frames, tabular numbers, visible focus,
short interruptible feedback and reduced-motion parity.
Sources: https://github.com/ibelick/ui-skills and
https://www.ui-skills.com/playbook (consulted1 November2026).

## Acceptance and evidence

Run source-level theme regressions RED then GREEN, existing affected Node tests,
and actual browser checks at1600×900 and1280×800. Open all seven tools, saved
comparison and input anatomy, and return to Tomato. Check hover/focus, no opaque
crop fills, overflow, source/receipt continuity and reduced motion. No new native
model request is required for a theme change; compare initial/final lightweight
journal IDs and allowance. Save a few bounded before/after screenshots privately.
Use task11 only; older user pages and unsaved work remain untouched. Existing
registered reviewer gets one bounded combined review after stabilization.

Affected rubric: usable implementation, presentation clarity and reproducible
research communication. AI review is not human/projector acceptance. Main owns
implementation and browser verification; scientific owners remain frozen.
