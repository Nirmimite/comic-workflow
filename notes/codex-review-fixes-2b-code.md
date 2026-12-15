- **Wrong variable reuse — PASS.** `b2` is the candidate image used for the compare; `b` in the remove branch is the selected target box. I don’t see an accidental overwrite affecting these paths.

- **Head-crop compare — PASS, with a coverage caveat.** `src_boxes` comes from `T.boxes(cur)`, whose character records include `head`; the check reuses the start-image head box to crop both start and candidate. A changed face position could move partly outside that crop, so candidate coverage remains a limitation.

- **Remove regex — PASS for the three examples.** It captures `mug`, `coffee mug`, and `monitor` respectively, with “from the desk” removed from the target phrase. If `object_box` finds a box, that box becomes the restore region and is saved under the candidate path.

- **`target_box` / IoU exemption — PASS mechanically; behavior is approximate.** The candidate key matches the lookup in lost-object checking, and IoU is computed correctly. The `> 0.3` exemption can still excuse a different overlapping object; the two-monitor case is especially worth checking. Also, when inventory already matches a noun, the fallback target box is not used, so multiple matching inventory boxes still select only the first restore region.

- **`already_satisfied` — FAIL as a precise status.** It reports true whenever the start precheck was yes and the step eventually gave up. It does not verify that every candidate lacked a visible change, as the comment implies; candidates could show a change but fail the satisfaction check. Treat this as “start judged satisfied,” or track candidate visible-change results before labeling the step.

- **`Judge()` call sites — PASS.** The changed call sites and other `scripts/` callers pass a model explicitly. `judge.py` CLI commands also pass `a.model`. Its CLI default remains 4B, while the loop default uses `LOOP_JUDGE` (8B); that distinction is explicit, though ad hoc CLI runs can still use a different model.