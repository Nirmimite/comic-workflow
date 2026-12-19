## Concrete bugs, ranked

1. **High — harmonize removes the contact shadows the prompt asks for.** In [`layers_phase1.py`](../scripts/layers_phase1.py#L175), the band mask is built from each layer’s alpha edge. At lines 178–180, the wide mask is a rectangle around the layer’s nontransparent pixels. Both masks are then used to restore the editor result at lines 203–205. Those regions exclude the area under the characters where new contact shadows would appear. The prompt requests shadows at lines 162–165, but the restore discards them. The comparison therefore cannot test the planned shadow benefit.

2. **High — props are not checked on generated plates.** The plate prompt excludes chairs (lines 40–42), and the manifest records chairs and a laptop as layer props (line 137), but there is no plate inventory or duplicate check. The adopted plan requires that check at [plan lines 107–109](../notes/plan-layered-panels.md#L107). If a plate generates a chair or laptop anyway, the blind comparison may include duplicates.

3. **Medium — alpha is applied twice when positioning layers.** At [`layers_phase1.py:150`](../scripts/layers_phase1.py#L150), `paste(L, ..., L)` uses the layer’s alpha both as a paste mask and as the pasted alpha channel. This squares partially transparent edge alpha before compositing. It can alter the matte feather and produce a halo or harder edge, which affects the pasted-look judgment.

4. **Medium — the “wide” mask does not match the registered bbox margin.** The plan specifies each layer’s bbox plus `0.05` at [plan line 126](../notes/plan-layered-panels.md#L126). The implementation uses `int(0.05 * W)` as the margin on both axes (lines 178–180), so the vertical margin is 57.6 px rather than 38.4 px on a 1152×768 panel. This makes the wide arm edit a larger area than specified.

5. **Low — manifest placement fields differ from the reviewed layer schema.** The compose manifest records top-left `x` and `y` plus scale (lines 136–137), but the adopted schema calls for a bottom-centre pixel anchor at [plan lines 101–105](../notes/plan-layered-panels.md#L101). This does not appear to break Phase 1 rendering, but it leaves the output inconsistent with the planned handoff format.

## Checks that passed

- The queue uses **FLUX 3 q8, 16 steps** for control generations, matching the supplied P3 metadata. The supplied JSON confirms `flux3`, `q: 8`, `steps: 16`, and `seed: 1`; the Phase 1 control call reuses its prompt and refs and runs seeds 2 and 3 ([`layers_phase1.py:83–86`](../scripts/layers_phase1.py#L83)).
- The finishing controls replay two bottom-anchored outpaints at 0.78 and 0.82 with the A5 LoRA, then tone-match, as queued at [`queue_layers_phase1.sh:11–15`](../scripts/queue_layers_phase1.sh#L11). The existing outpaint JSON confirms the 4-step A5 configuration.
- **4B q8 + A5, 4 steps** is configured for plate generation and harmonization ([`layers_phase1.py:89–95`](../scripts/layers_phase1.py#L89), [`:186–195`](../scripts/layers_phase1.py#L186)).
- The code uses `LOOP_JUDGE`, assigns explicit z values, tone-matches plates and layers, and creates a shuffled sheet with a separate key file.
- The revised plan calls for two seeds per plate model; the code does that.

**Verdict: FIX FIRST** — fix the harmonize masks so contact-shadow edits can survive restoration, and add the planned plate prop check before running the comparison.