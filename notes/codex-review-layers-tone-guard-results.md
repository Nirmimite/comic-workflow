CORRECTIONS

1. The **six plate rows** in the table check out against the compose manifests and blind keys: all old/new gamma values, guard results, coherent verdicts, and max pixel differences match. The per-plate outcomes are 4/6 coherent with background tone versus 3/6 with whole-image tone.

2. The **controls claim** checks out: all six controls were labelled coherent, three per scene. The blind keys identify them as P3 `#2`, `#4`, `#7` and S2 `#1`, `#3`, `#4`.

3. The **guard summary** checks out against the pre-registered 0.80–1.25 bounds: it fails three plates, including two labelled coherent, and passes the photographic P3 4b s1 plate. The evidence supports not adopting it as a drop rule and not retuning it from these six plates.

4. The **`bg_dL` example** is accurate: S2 flux3 s2 changes from 1.61 to 3.13 while its verdict changes from incoherent to coherent. That supports the claim that this median gap did not track the coherence improvement.

5. **Placement and pixel differences** match `tone-guard-checks.log`: placement is the same on all six plates, and the listed maximum differences are 9, 18, 12, 12, 0, and 16 pixels.

6. The **judge-model check** passes: the relevant locate and plate-props events in both `phase1.jsonl` files use `mlx-community/Qwen3-VL-8B-Instruct-4bit`, matching `judge.LOOP_JUDGE`.

7. The **conclusions follow the plan’s gates**: background tone is at least as coherent as whole-image tone, and S2 flux3 s2 becomes coherent. The six-plate sample and partial blinding are appropriately disclosed. I found no correction needed to the results section’s numbers or claims.