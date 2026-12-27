# Staging round readout (Claude (claude-visual, an AI rater; not a human label))

Pre-registered in notes/plan-layered-staging.md (R7, S7, T7). Labels: this round's, both arms; 12/12 items with a verdict.

| cell | v1 id | v1 | v2 id | v2 | staging resolved on v2 | canon regressions | result | v2 note |
|---|---|---|---|---|---|---|---|---|
| e07-s7 | s03 | fix | s09 | usable | yes | none | better | one desk across both, laptop on it; Dragon's knees sit a little high above the desk top; lots of empty wall; Dragon looks toward Panda rather than the laptop |
| e09-s7 | s02 | fix | s06 | fix | yes | none | equal | Panda on the floor pointing at the monitor, Dragon at the desk, but the screen faces Panda and away from Dragon; Panda beside more than behind; small featureless light on the bezel (no text) |
| e12-s42 | s07 | fix | s05 | usable | yes | none | better | chair on the floor; Dragon leans over Panda from behind, chin near his head |
| e16-s42 | s12 | fix | s08 | usable | yes | none | better | back to back and touching, looking to opposite sides; Dragon about Panda's height |
| e08-s7 | s10 | fix | s04 | fix | no: Dragon's hand on Panda's shoulder | none | equal | Dragon's hand reaches Panda's forearm/armrest, not his shoulder; Dragon smaller than seated Panda; Panda not slumped |
| e08-s42 | s01 | fix | s11 | fix | no: Dragon's hand on Panda's shoulder | none | equal | Dragon's hand reaches Panda's forearm/armrest, not his shoulder; Dragon smaller than seated Panda; Panda not slumped |

**Better 3, worse 0, equal 3 of 6. Success criterion (better >= 4, worse 0): not met.**
e08 s7 / s42 share their character layers (5 distinct pairs): equal, equal.

| arm | usable | fix | reject | staging checks ticked | matches the scenario |
|---|---|---|---|---|---|
| v1 | 0 | 6 | 0 | 1/10 | 0/6 |
| v2 | 3 | 3 | 0 | 8/10 | 3/6 |

## Disclosures (plan R7, S7)

- Labels: Claude's own (claude-visual), an AI rater. One rater.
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
