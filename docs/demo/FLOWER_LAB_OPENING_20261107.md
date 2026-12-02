# Flower Lab opening example — 7 November 2026

Fresh workspaces now prefer the user's Bird of Paradise photograph (`images-4.jpeg`) instead of beginning with a less useful repeated flower comparison. Existing sessions still resume their photograph, draft and selected response. The explicit opening link is <http://127.0.0.1:53800/flower-lab#opening>; it opens once and then returns to ordinary resume behaviour.

## What the audience sees

The actual saved whole-image comparison is:

| Student | Top category | Top-class score |
| --- | --- | ---: |
| A17 · Ordinary teaching | Purple coneflower | 49.38% |
| B17 · View-matched teaching | Bird of paradise | 97.37% |

These are uncalibrated class scores, not accuracy or certainty. This is a selected demonstration photograph, not representative benchmark evidence. The upload's reference label remains unknown. The full study and less favourable examples remain available.

## Useful demonstration path

1. Start with the whole photograph and both saved answers. Say: “Same photograph, same compact architecture, different teaching. Here the two models return different top categories.”
2. Select **Zoom Ladder**, then **Load saved result**. All five existing scales load without rerunning either model. Select each outcome to keep its exact pixels and both answers together.
3. Return to the whole-image outcome and select **Pull apart this answer**. A17's overview favours Bird of Paradise, but its pooled detail branch favours Purple Coneflower; B17's two branches favour Bird of Paradise. Say: “We can inspect the actual input captures and branch outputs. This shows how the recorded answer is assembled; it does not prove what caused the learning difference.”
4. Open **Whole study** for the aggregate research claim rather than generalising from this chosen example.

## Verification

- New selection is bound to the registered source ID and exact SHA256 `4f13a6b5ebf242fd20b25157d95c0cfb0cfe5f923637614c11dbec3753a7d5e7`.
- Whole-image receipt: `8ee02682d62d409d96813537041a7a23`.
- Image bytes and receipt pass the existing native source/receipt checks. If missing or unreadable, initialization uses the previous workspace or safe default; it does not download, register or invent a replacement.
- 569 playground tests pass, including opening/fallback/resume/loading regressions. JavaScript syntax checks pass.
- Browser: fresh opening, five saved zoom outcomes, Pull apart, alternate-photo draft and selected-result restoration, one-time opening link, and unchanged saved data verified.
- Native counts remain 119 Flowers records and 14 Tomato records; 133 used, 27 available. Zero new inference, training, GPU rental or capacity change.
- Presentation files, saved results, original photograph metadata and model checkpoints are unchanged.

Opening screenshot: `/Users/virayatta/Downloads/LeafLab_Live_Check_2026-11-06/06-bird-opening.png`.
