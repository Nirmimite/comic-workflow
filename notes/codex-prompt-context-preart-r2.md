Round 2 of your independent review of episode ../dev-panda-and-vibe-dragon/.local/episodes/2026-12-18-context (read-only). Your round-1 output: notes/codex-review-context-preart.json (all same rules as notes/codex-prompt-context-preart.md, read it).
Changes since round 1: art_plan.md gained (a) the measured wrap table for all four lines and (b) a section "How the balloon area is kept clear (and checked)" explaining bg_ref_box. Verify both claims yourself: wrap/fit in ../dev-panda-and-vibe-dragon/framework/scripts/studio.mjs integratedPanel+wrap; bg_ref_box in scripts/layers_phase1.py (bg_ref, BG_REF_BOX) and scripts/make_layered.py; clearance in scripts/export_episode.py (balloon_masks, clearance, needs_review). Nothing else changed (brief.json, research.md, story.md, episode.json, layered-spec.yaml unchanged).
Round 1 used wrong check keys. Use EXACTLY these keys, no others:
- brief: intent, format, references, footer, acceptance
- research: sources, claims, uncertainty, fiction
- story: stakes, causality, reversal, payoff, voices, visual_action
- art_plan: composition, identity, expressions, lettering, reference_match
Output ONLY the JSON object {"brief": STAGE, "research": STAGE, "story": STAGE, "art_plan": STAGE}, STAGE = {"status","checks":{key:{"result","evidence"}},"unresolved":[],"limitations":[]}. Specific evidence per check; status pass only if every check passes and unresolved is empty.
