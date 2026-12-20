# Draft: public comic-repo docs change for Stage 4 (applied as comic repo commit c8454ce; Anuj cleared the push 2026-12-20: "Yes, push both")

Repo: dev-panda-and-vibe-dragon (public). Docs only, no code. Commit with the repo's public noreply identity and no
co-author trailers (docs/security.md). Push only on Anuj's OK. No model names, paths or private-repo details.

## 1. framework/skills/comic-production/SKILL.md, step 5 (Artwork): append one sentence
Current: "5. **Artwork:** read available image-generation skill; only Producer calls built-in tool. Record prompts/
references; Visual reviewer inspects actual art. At most two corrective attempts per failed panel/composite."

Add after it:
> Alternative route: art made by a local layered-panel tool outside Codex. Producer lists each panel's
> `art/<id>.provenance.json` and `art/<id>.pick-sheet.png` as artwork-stage artifacts; Visual reviewer inspects the
> pick sheet (layer vs target: gesture, head turn, cut-off torso, logos/text) and gives evidence for every
> `needs_review` item in the provenance. An item without evidence blocks the artwork pass.

## 2. framework/skills/comic-production/references/pipeline-gates.md, "Execution boundaries": add one bullet
> - Local layered artwork: the tool writes the panel art plus `art/<id>.provenance.json` (route, seeds, picks,
>   balloon clearance, `needs_review`) and `art/<id>.pick-sheet.png`. Declare both as artwork artifacts so a
>   re-export after an edit stales the artwork receipt. Its clearance numbers are measured against the episode's
>   bubble geometry at export time; re-export after changing dialogue geometry. They do not replace inspecting the
>   rendered page and the 390px preview.

## 3. framework/docs/production-pipeline.md, "Implemented checks": add one paragraph
> Artwork may come from a local layered-panel tool instead of the built-in image tool. Each panel then carries a
> provenance file and a pick sheet, declared as artwork artifacts; the Visual reviewer must cover the pick sheet and
> every listed review item. Edits re-export the art and stale the artwork receipt through the existing hash check.

Open for Anuj: who signs the pick sheet in production (Anuj, or the Codex Visual reviewer)? The wording above says
"Visual reviewer"; if it should be Anuj, item 1 says "Anuj inspects the pick sheet" instead.
