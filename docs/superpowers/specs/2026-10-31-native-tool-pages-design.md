# Native tool pages, no wrapped applications

The user explicitly rejected the popup-inside-embedded-app structure. This
supersedes the previous iframe-based implementation, not the Flowers identity,
tools or evidence. Main implements inline without another approval loop under
the standing direction; existing review only, no new team.

## Actual cause and decision

The current `/demo` mounts three full applications in iframes, fixes the outer
body to the viewport, and opens principal image tools with `showModal()`. The
result has two scrolling/focus/layout boundaries and a popup Close control on
what should be a workspace. Removing border radii alone does not fix it.

Use real top-level pages with one shared header. `/demo` opens the Tomato saved
page at `/demo-presenter/#tomato`. Flowers' workshop is `/workshop`, and the saved
branch calculator is `/demo-mixer.html`. Shared navigation retains two tasks and
optional views but navigates actual pages, not framed apps. Use existing static
routes/modules so the useful native service need not restart.

The four principal workshop roots become ordinary `section` elements inside
`main`: Pixel Reveal, shared Keep/Remove/Scanner/Zoom, Tile Lab and Response Reel.
Only one is active. A small compatibility surface preserves their existing
open/close lifecycle without opening a modal, top layer, focus trap or backdrop.
One common seven-tool strip controls them. There is no main-tool Close button or
duplicate internal navigation. Normal document scrolling exposes full content.
Small optional source/input/score inspectors may remain dialogs; they do not wrap
an entire application. Whole-study/Tomato-evidence primary destinations are
displayed inline in the saved engine, not inside another application frame.

## State and safety

Use bounded same-tab session navigation state for last task/view, exact source
hash/tool and read-only handoff. The existing workshop snapshot already retains
regions, masks, tile order, Reel selection, measured experiments and accepted ID.
Flush before leaving, pause Reel, block departure while loading/busy/pending, and
perform the workshop's lightweight fresh ownership check. Do not reset or copy
the native journal. Unsupported images cannot borrow saved branch outputs; an
explicit saved-example choice remains required. Confirm source/hash after arrival.
Navigation and view operations never submit model work. Failed/unconfirmed arrival
must be explicit and may not expose a falsely ready native input.

## Acceptance

No primary iframe, no principal-tool modal/top layer/backdrop, one visible header
and tool strip, no popup Close on main tools, normal page scrolling at desktop
sizes. Actual pointer/keyboard paint/tile controls, undo, exact source/draft/tool
return, saved study/regression, pending/recovery guards and exports remain.
Keep all60 completed trial IDs, cap64/remaining4, no new inference/training/GPU,
teacher work, data/model download, service restart, PPT change or publication.
Do actual browser verification in new task5 only; old user tabs stay untouched.
Software/internal AI review is not human projector/rehearsal acceptance.
