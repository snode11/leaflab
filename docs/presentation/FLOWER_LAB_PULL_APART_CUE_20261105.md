# Flower Lab: presenter cue for Pull apart

Use this in the existing slide 30 demo slot (14:00–18:00). The deck, scripts and offline fallback are unchanged.

1. Begin with the saved Passion Flower whole-image result `3b25ac03`. Open `7657a5ec` (Hide window) in **Response Reel → All records**. Use **Compare pixels** to move between the full saved inputs. The same-class score for Passion Flower drops in both students: A17 44.73% → 21.16%, B17 46.07% → 12.36%.
2. Choose **Pull apart this answer**. On **Overview**, point to the count: this edit changed all ten captured views. Select **Detail 3** to show the exact outlined region and its saved before/after crops. If time permits, **Detail 5** is almost entirely covered, a clear contrast without another model run.
3. Say: “These crops overlap. This one covered region changed all ten inputs here. When I pick a detail, I’m showing the pixels both students saw, not asking either model to make a new prediction.” Return via **Back to image**, then **Whole study** for the measured research result. If behind at 17:10, go straight to Whole study.

Checked the full saved route at 1280 × 720. Both Detail 3 captures matched their native receipts, the selected bounds were `[333, 0, 667, 250]`, and the displayed model scores stayed unchanged when switching crops. The browser made no inference submissions; all 132 recorded identities and 28 available paired inputs were unchanged. All 549 frontend tests passed.
