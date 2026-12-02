# Review-package QA — 28 October 2026

This verifies a private handoff, not an improved application or a new experiment.
The user's A-090 demo, protected browser workspaces and scientific results were
not changed. All browser actions used a separate task-owned review workspace.

## Executed

- Three review-server unit tests: normalized request keys; file-path containment;
  retained teaching-record pagination/seed filtering without changing counts.
- All85 captured GET routes read back through the independent portable server.
  Non-derived responses matched original status/body SHA-256. Teaching export
  JSON matched the captured records semantically after formatting.
- Boundary checks: mutation rejected405; uncaptured inference/API unavailable503;
  path-traversal request rejected404.
- Browser smoke flow on the portable copy: default Tomato; saved crop reveal;
  teaching B's ten targets; Continue opens B−A and86.82/91.21%; all102 classes;
  class2 losses; class20 zero net with correction and regression; unresolved C−D;
  native notebook dialog opening and closing.
- Portable research detours rendered: adaptive study,38-record atlas, all-ten
  public-photo diagnostic and twelve-photo background sensitivity.
- Actual screenshots were taken from the unchanged A-090 local preview and its
  portable copy. Four earlier A-090 final-layout screenshots are also included
  and identified in the gallery. They are not a proposed new design.
- Frozen canonical Flowers analysis and scoring-label bytes match the source
  SHA-256 pins required by the current frontend.

## Test corrections, not hidden app fixes

The first unit-test expectation compared the macOS /var temporary alias against
its resolved /private/var path. The expectation was normalized and all tests
passed. A browser assertion initially searched only an explicit role="dialog";
the app correctly uses a native dialog. Its actual dialog[open] state was then
verified. No production app changes were made for either check.

## Known limits

- /api/demo/cases was already503 in the current preview and remains unavailable.
  Exact official-test case photographs and measured teacher/per-view outputs for
  the illustrative flower are not supplied. No substitutes were fabricated.
- No fresh inference, training, GPU action, checkpoint deserialization, scientific
  re-evaluation, public publication or source-control push occurred.
- No claim of cross-browser, screen-reader, physical-projector or human
  comprehension testing is made for this package.
- The full original application's948-test/build record is historical A-090 QA,
  included for context. It was not rerun as a packaging test.
- Historical reports retain source-path links to omitted large archives. The
  handoff's own index/gallery links are checked; it is not a training environment.
- Python3.9+ is required for the optional standard-library review server.

The final archive/member/hash/image/JSON checks are recorded in
PACKAGE_VERIFICATION.json and the adjacent ZIP verification receipt. Run
VERIFY_PACKAGE.py after extraction to recheck the delivered payload yourself.
