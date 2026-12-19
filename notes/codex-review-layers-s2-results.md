**CORRECTIONS**

- [notes/figures/layers.md](../notes/figures/layers.md#L128) says S2 Phase 2 v2 had “4 pixel-identical to v1.” The exactness log shows only step 6 was pixel-identical; steps 1, 3, and 4 differed by up to 2 levels. The four earlier *labels* carried over from v1, but they were not all pixel-identical.
- The claim that the S2 v1 exactness failures affected “steps 2 and 5” is correct, but their exact counts are **8,884** and **8,794** pixels, respectively; “8.8k” is a rounded description.

The other reviewed counts and claims match the source labels, keys, loop records, and exactness results: S2 v1 is 4/6 good; v2 is 6/6 with two non-blind relabels; blend is 0/24 good with 13 judge passes; v2 exactness is max difference 0 for all six S2 candidates and all three P3 candidates. The target and plates use FLUX 3 q8 at 16 steps. Blend logs show the A5 LoRA and four-step generations; the logs identify the judge as Qwen3-VL-8B-Instruct-4bit.

I reran `check_layer_exact.py` read-only for the S2 and P3 v2 results; all nine candidates returned max difference 0.