# Image Lab proportion correction

User asks for correct proportions, neither oversized nor tiny. This is a scoped
layout repair of the existing continuous demo, not a new design direction.
Standing instruction permits implementation without another approval loop.

## Observed cause and chosen approach

At1294×853, the shared shell leaves a712px-high child viewport. The Image bench
photo starts533px into that child and ends866px, below its596px scroll region.
Scanner's fixed header takes311px, leaving286px for its maps; the maps start
below the visible body. Tile/Reveal/Reel use different independent near-full-
screen dialogs, headings and controls. Footer/detail overflow compounds the
inconsistent proportions.

Do not globally scale or zoom the page: that would make readable text smaller.
Do not replace the tools or their composition. Use one scoped embedded layout
policy: bounded1440px content, consistent32–38px tool titles,16px controls with
44px targets, source-preserving image wells, and compact header/navigation rows.
Sizes depend on the actual child viewport. The Image bench places its photo
before its action rows; long geometry/evidence/history remains scrollable.
The three experiment tools retain fixed native footer controls and scroll only
their content. Portrait photos keep their ratio and a usable interaction width;
they may scroll rather than distort. No `zoom` or whole-interface transform.

## Preserve

Flowers theme, shared shell, Tomato default, all seven tools, labels/data,
source/crop/mask/tile coordinates, all drafts/history/receipts/exports, native
ownership/cap64, prior user tabs/PPT. Only embedded lab sizing changes. Existing
standalone routes are not restyled. No training, inference, GPU, new assets,
model downloads, service restart, commit or push.

## Acceptance

At1294×853,1440×900,1600×1000 and1920×1080: common dialogs are bounded; titles,
controls and scores have consistent readable scale; no horizontal overflow;
principal photos are visible at opening, not under a large header or floating
dock. The two result cards remain readable beside relevant inputs. Native images
and canvases retain their original aspect ratio and pixel/coordinate semantics.
Every long section/control is reachable by keyboard/scroll. Check shorter desktop
height and portrait sources without forcing unreadable fit-to-screen scaling.
Source/selected result/drafts survive CSS refresh and tool changes. Actual state
stays60 complete/4 remaining; zero non-GET requests and no native model runs.

## Verification

RED browser bounds on existing content, then scoped CSS contract tests and actual
before/after browser layouts. Full existing Node/Python checks once stable. Save
only a few small final screenshots and compact measurements, no repeated export
or checkpoint/payload hashing. Human projector validation remains outside scope.
