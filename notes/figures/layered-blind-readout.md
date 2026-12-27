# layered-blind readout (pre-registered table, notes/plan-layered-apache-duo.md step 6e)

Labels: the author's (`notes/figures/layered-blind-anuj.jsonl`), all 20 reviewed starting from Claude's claude-visual
labels (none independent); 19 verdicts kept, 1 changed (l01 usable -> fix). Tally: `layered-blind-results.md`.
Flat verdict = this round's verdict on the flat image (byte-identical to the prod-blind image); the prod-blind verdict
of the same image is given for reference. Defect = the defect named in the prod-blind note of the flat image, as the plan defines it; "gone" = that defect is
not named on the layered image and its checks are ticked. A stricter reading (every check the flat image failed is
ticked on the layered image) is reported alongside: it fails e08 s7/s42, whose flats failed "matches the scenario"
and whose layered images fail it too (for a different reason: the hand stops short of the shoulder).
Rank: usable > fix > reject. All 10 panels were layered (`not_layered` is empty).

## Rescue cells (flat image rejected in prod-blind)

| cell | layered? | flat (prod-blind) | flat (this round) | layered | original defect (prod-blind note) | gone? | rescued? | strict: all failed checks pass? |
|---|---|---|---|---|---|---|---|---|
| e08 s7 | yes (l11) | reject | reject (l03) | fix: hand stops short of Panda's shoulder | Dragon in a hoodie with panda markings; Panda has a dragon tail | yes | yes | no |
| e08 s42 | yes (l20) | reject | reject (l19) | fix: hand stops short of Panda's shoulder | Dragon in a hoodie; Panda has a dragon tail; roles and sides swapped | yes | yes | no |
| e11 s7 | yes (l05) | reject | reject (l14) | usable | both are panda-dragon hybrids | yes | yes | yes |
| e11 s42 | yes (l16) | reject | reject (l13) | usable | both are panda-dragon hybrids | yes | yes | yes |
| e12 s42 | yes (l04) | reject | reject (l06) | fix: Panda's chair stands on top of the desk | wing-like fin behind the Dragon; laptop logo | yes | yes | yes |
| e13 s7 | yes (l18) | reject | reject (l07) | usable | empty speech bubble; Dragon has 4 hands | yes | yes | yes |
| e14 s42 | yes (l12) | reject | reject (l15) | usable | Dragon wears a hoodie | yes | yes | yes |

Rescued 7/7 by the note-based rule (5/7 by the strict reading). Layered verdicts on these cells: usable 4, fix 3,
reject 0. Not independent: e08 s7/s42 share byte-identical chosen character layers, and so do e11 s7/s42, so the 7
cells hold 5 distinct layer pairs (5/5 rescued note-based, 4/5 strict). The cells were chosen because their flats were
rejected, so this is a descriptive result for these cells, not a rescue rate for the route.

## Controls (flat image usable in prod-blind)

| cell | layered? | flat (prod-blind) | flat (this round) | layered | original defect gone? | worse? |
|---|---|---|---|---|---|---|
| e07 s7 | yes (l02) | usable | usable (l08) | fix: separate chairs, no shared desk; Dragon not looking at the laptop; both small | n/a (none noted) | yes |
| e09 s7 | yes (l09) | usable | usable (l10) | fix: Panda stands on top of the desk; not pointing at the monitor; Dragon not at a desk | n/a (none noted) | yes |
| e16 s42 | yes (l17) | usable | fix (l01): side by side rather than back to back | fix: far apart, not back to back; Dragon much smaller | n/a (none noted) | no (equal) against this round; yes against prod-blind |

Controls worse: 2/3 against this round's flat verdicts (3/3 against the prod-blind verdicts). The e16 flat image was
re-rated from usable (prod-blind) to fix in this round, after Claude flagged its own inconsistent l01 label to the
author (journal, 2026-12-27 entry); the author's l01 row still ticks "matches the scenario" although its note says side by side (as recorded).

## Totals

| arm (10 cells) | usable | fix | reject |
|---|---|---|---|
| flat | 2 | 1 | 7 |
| layered | 4 | 6 | 0 |

- Rescue: 7/7 note-based (5/7 strict); 5 distinct layer pairs. Every originally noted defect (hoodie, tail, hybrids,
  wing fin, extra hands, speech bubble, logo) is gone; 3 of the 7 layered images still need a fix, all staging
  (contact, chair placement). Other layered notes: l05 "handover reads; paws and laptop nearly touch"; l16 "handover reads; Panda's paw on the laptop"; l18 "Panda typing, not frantic".
- Controls: layered is worse on 2/3 (equal on e16); all layered failures are staging: desk alignment, standing on the
  desk, distance and relative scale. All 10 layered items pass every recorded canon check except "matches the scenario" (flat 8/10, layered 4/10).
- Caveats: the arm is visually guessable (both raters saw the flats in prod-blind); one rater, reviewed from Claude's
  labels; 10 cells. Claude's own blind labels (`layered-blind-claude-results.md`) differ only on l01 (Claude usable).
