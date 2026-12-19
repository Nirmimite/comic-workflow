**PASS WITH NITS.** The round-5 training-path, audit-reuse, and note-link findings are resolved. The A6 score tables reproduce. The main edit is to narrow what the guide concludes from the comparison.

- **The Dragon decline is real on this eval set, and its generality is uncertain.** Dragon’s paired single-character margin fell in both arms. Its two-shot median fell from 0.303 to 0.233 with refs and from 0.303 to 0.225 without refs, while placement stayed at 1.00. “Neither helped nor clearly hurt” is fair as an overall judgment if it preserves that directional result. “Within seed noise” goes further than two seeds can establish. The experiment also leaves the cause of A5’s gain over A4 unresolved, so drop the sentence attributing it to class nouns and recaptioning while ruling out the mis-mapped drops. `docs/GUIDE.md:180` · `docs/GUIDE.md:477` · `notes/findings.md:56` · `notes/journal.md:1094`
- **Clarify training and timing.** A5 and A6 used the same training settings and were evaluated at step 1,320. The full runs finished at 1,388 and 1,400 steps, respectively. A6 generation took 20.1 minutes text-only and 14.0 minutes with refs. The training log reports variable step times with a median of about 3.47 seconds, so “3.4 s/step throughout” is too literal. `docs/GUIDE.md:177` · `docs/GUIDE.md:392` · `notes/journal.md:1080`
- **Correct the resume note.** The installed mflux resolves checkpoint data from `run.json`, trying the recorded root and then a path relative to the checkpoint. A fresh run resolves `data` relative to the config, and the A6 path lands on the directory with 350 PNGs. `docs/GUIDE.md:463`

All four runs had the same 32 scenario–seed pairs, with 12 singles and 20 two-shots each. The aggregate and per-character medians reproduce, as do the journal’s paired median deltas. The guide’s “within 0.01” for Panda should say “about 0.01” because the refs delta is −0.01135. I also confirmed the seed-42 wings difference in the refs outputs. `docs/GUIDE.md:159` · `docs/GUIDE.md:178` · `notes/findings.md:47` · `notes/journal.md:1085`

| Single-character margin, A6 − A5 | Text-only | With refs |
|---|---:|---:|
| Panda | −0.003, 2/6 improved | −0.011, 1/6 improved |
| Dragon | −0.034, 1/6 improved | −0.031, 2/6 improved |

Review was read-only.