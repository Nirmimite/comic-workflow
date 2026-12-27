# Staging round readout (the author)

Pre-registered in notes/plan-layered-staging.md (R7, S7, T7). Labels: this round's, both arms; 12/12 items with a verdict.

| cell | v1 id | v1 | v2 id | v2 | staging resolved on v2 | canon regressions | result | v2 note |
|---|---|---|---|---|---|---|---|---|
| e07-s7 | s03 | fix | s09 | usable | yes | none | better | one desk across both, laptop on it; Dragon's knees sit a little high above the desk top; lots of empty wall; Dragon looks toward Panda rather than the laptop |
| e09-s7 | s02 | reject | s06 | fix | yes | none | better | Panda on the floor pointing at the monitor, Dragon at the desk, but the screen faces Panda and away from Dragon; Panda beside more than behind; small featureless light on the bezel (no text) |
| e12-s42 | s07 | fix | s05 | reject | yes | none | worse | Chair on the floor; Dragon leans over Panda from behind, chin near his head. Dragon is big, missing its tail; the body is not proportionate. |
| e16-s42 | s12 | fix | s08 | fix | yes | none | equal | back to back and touching, looking to opposite sides; Dragon about Panda's height. Dragon is small. |
| e08-s7 | s10 | fix | s04 | fix | no: Dragon's hand on Panda's shoulder | none | equal | Dragon's hand reaches Panda's forearm/armrest, not his shoulder; Dragon smaller than seated Panda; Panda not slumped |
| e08-s42 | s01 | fix | s11 | fix | no: Dragon's hand on Panda's shoulder | none | equal | Dragon's hand reaches Panda's forearm/armrest, not his shoulder; Dragon smaller than seated Panda; Panda not slumped |

**Better 2, worse 1, equal 3 of 6. Success criterion (better >= 4, worse 0): not met.**
e08 s7 / s42 share their character layers (5 distinct pairs): equal, equal.

| arm | usable | fix | reject | staging checks ticked | matches the scenario |
|---|---|---|---|---|---|
| v1 | 0 | 5 | 1 | 1/10 | 0/6 |
| v2 | 1 | 4 | 1 | 8/10 | 3/6 |

## Disclosures (plan R7, S7)

- Labels: the author's, reviewed starting from Claude's claude-visual labels (review mode since 2026-12-24); not independent. One rater.
- Prior exposure: both raters saw every v1 image in layered-blind (2026-12-27).
- The arm is guessable: v2 has new furniture (desk props), and e08 a new Dragon pose.
- Known, unaddressed defects (S7): e07 framing (both small) and Dragon's eyeline (not looking at the laptop); they do not block "better". e07 notes: v1 "separate chairs, no shared desk in front of them (laptop on Panda's lap); Dragon not looking at the laptop; both small in an empty room", v2 "one desk across both, laptop on it; Dragon's knees sit a little high above the desk top; lots of empty wall; Dragon looks toward Panda rather than the laptop".
- 6 cells = 3 rescues (e08 x2, e12) and 3 controls (e07, e09, e16); e08 s7/s42 share their layers. Not a production rescue rate.

## Diagnostics (runs/layered-staging; not scored)

- e07-s7: {}; props {
  "desk": {
    "alpha_box": [
      79,
      845,
      943,
      1023
    ],
    "meets_laptop": {
      "columns": 291,
      "missing": 0,
      "max_dev_px": 1,
      "ok": true
    }
  }
}
- e09-s7: {}; props {
  "desk": {
    "alpha_box": [
      461,
      634,
      1022,
      1023
    ],
    "top_le": {
      "top": 0.6191,
      "limit": 0.7,
      "ok": true
    },
    "left_le": {
      "left": 0.4502,
      "limit": 0.5,
      "ok": true
    }
  }
}
- e12-s42: {}
- e16-s42: {"height_ratio": {"ratio_before": 0.8471, "ratio_after": 1.0018}, "contact": {"gap_before": 58, "gap_after": -8, "moved": {"panda": 33, "dragon": -33}}}; props {}
- e08-s7: {"contact": {"gap_before": -9, "moved": {"dragon": 0, "panda": 0}}}; props {}
- e08-s42: {"contact": {"gap_before": -9, "moved": {"dragon": 0, "panda": 0}}}; props {}

## Author review and notes (added after scoring)

- Anuj: "I have reviewed". All 12 were reviewed starting from Claude's claude-visual labels (`reviewed_from`); none are independent. He kept 9 verdicts and changed 3, changing no check ticks:
  - s02 (e09 v1): fix → reject; note adds "foating".
  - s05 (e12 v2): usable → reject; note adds "Dragon is big, missing its tail; the body is not proportionate."
  - s08 (e16 v2): usable → fix; note adds "Dragon is small."
- e12 is "worse" by rank. Its v1 and v2 use byte-identical Dragon and Panda layers: the chosen mattes and the placed RGBA files (placed sha256 f4e51cc6…, 6b2b8659…) are identical, at the same scale, position and z. Only the plate differs: the v1 plate has a desk under Panda's chair, the v2 plate has no desk and shows the floor. The Dragon named in the s05 note (no tail, disproportionate body) is therefore also in s07 (v1, rated fix for the chair on the desk); the placed Dragon layer has no visible tail in either. Recorded as given.
- Ticks left as recorded, against the notes: s05 keeps "adult proportions" and "no anatomy errors" ticked, although its note names a missing tail and a disproportionate body, so the canon-regression column shows none for e12 (the cell is worse by rank anyway). s08 keeps "Dragon about Panda's size or larger" ticked, although its note says "Dragon is small", so e16 counts as resolved; it is equal by rank either way.
- Claude's labels alone gave 3 better / 0 worse / 3 equal (`staging-readout-claude.md`); the author's 2 / 1 / 3. Under both, the criterion is not met. Per the plan (S8), `props`, `height_ratio` and `contact` stay experimental; production does not route rejected flats through them yet.
- What worked by both raters' ticks: one shared desk (e07: v2 usable for both), Panda on the floor with Dragon at the desk (e09: all three staging checks ticked on v2), Panda's chair on the floor (e12), back to back and touching (e16). What did not: e08's hand still misses the shoulder (the contact rule only slides layers horizontally), and the e09 monitor faces away from Dragon.
