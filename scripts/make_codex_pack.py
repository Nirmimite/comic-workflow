#!/usr/bin/env python
"""Write the Codex batch-04 prompt pack: data/prompts/codex/batch-04.jsonl (job meta, read by intake_cells.py)
and data/prompts/codex/batch-04.md (copy-paste instructions for Anuj).

Targets A1's shared failures (rear views, pure profiles, yawning, pouring), the anatomy errors seen in Hunyuan cells
(hands, single tail, single-screen props) and two-shots with explicit left/right, while avoiding every eval combo
(e01-e16 in eval/prompts.yaml).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/prompts/codex"

# Character blocks and boilerplate are copied verbatim from the batch-03 prompts, so teachers see identical text.
b03 = [json.loads(l) for l in open(ROOT / "data/prompts/openrouter/batch-03.jsonl")]
def line(prefix, char):
    p = next(j["prompt"] for j in b03 if j["char"] == char and j["kind"] == "sheet")
    return next(l for l in p.splitlines() if l.startswith(prefix))
DRAGON = line("Character:", "dragon").removeprefix("Character: ")
PANDA = line("Character:", "panda").removeprefix("Character: ")
SHEET_HEAD = next(l for l in b03[0]["prompt"].splitlines() if l.startswith("Using the attached"))
STYLE = line("Style:", "dragon")
STRICT = line("Strict:", "dragon")
ANAT = ("Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one "
        "tail; each prop appears once (one laptop with one screen, one mug).")

REFS = {"dragon": ["dragon-004-p2-sipping-profile", "dragon-004-p4-pointing-3q", "dragon-002-r1-armscrossed-3q",
                   "dragon-007-p2-relaxed-3q"],
        "panda": ["panda-004-p1-excited-3q", "panda-002-r1-worried-3q", "panda-002-r2-listening-profile",
                  "panda-007-p1-panicked-front"]}

SHEETS = [
    ("c04-dragon-rear", "dragon", [
        "full rear view from behind, seated at a desk typing on a blank laptop, head facing away, dorsal mane and one tail visible",
        "rear three-quarter view, standing at a tall window looking out, hands clasped behind his back",
        "full rear view, walking away, relaxed stride, exactly one tail trailing behind",
        "rear three-quarter view, seated on a stool reading a blank sheet of paper held in both hands"]),
    ("c04-dragon-profiles-pour", "dragon", [
        "pure right-facing profile, standing, pouring water from a plain jug into a blank mug held in the other hand",
        "pure left-facing profile, seated, sipping from a blank mug held in both hands, eyes closed, content",
        "pure left-facing profile, standing, pointing forward with one clawed finger, explaining, calm",
        "front view, standing, pouring coffee from a plain carafe into a blank mug on a desk, focused"]),
    ("c04-dragon-yawn-hands", "dragon", [
        "front view, medium close-up, yawning widely, eyes squeezed shut, one clawed hand raised near the mouth",
        "three-quarter view facing left, stretching both arms overhead, sleepy, eyes half closed",
        "front view, typing with both hands on a blank keyboard, all four fingers of each claw visible, focused",
        "three-quarter view facing right, counting on the fingers of one raised claw, thoughtful"]),
    ("c04-panda-profiles", "panda", [
        "pure left-facing profile, seated at a desk typing on a blank laptop, focused; spectacles visible in profile",
        "pure left-facing profile, walking, carrying a closed laptop under one arm, hurried",
        "pure right-facing profile, standing, drinking from a blank mug, eyes closed, relieved",
        "pure left-facing profile, standing with arms crossed, sulking; spectacles visible in profile"]),
    ("c04-panda-yawn-sleepy", "panda", [
        "three-quarter view facing right, standing, yawning widely with both arms stretched overhead, spectacles on",
        "pure right-facing profile, seated, yawning, covering the mouth with one paw",
        "front view, seated, very sleepy, half-closed eyes, chin propped on one paw, spectacles slipping down the nose",
        "three-quarter view facing left, standing, rubbing one eye under the spectacles with a paw, just woke up"]),
    ("c04-panda-rear", "panda", [
        "full rear view from behind, seated at a desk facing a blank monitor, hood visible, head facing away",
        "rear three-quarter view, standing at a bookshelf reaching for a plain book",
        "full rear view, walking away carrying a plain backpack on both shoulders",
        "rear three-quarter view, seated, glancing back over his right shoulder at the viewer, surprised; spectacles visible"]),
]

DUOS = [
    ("c04-duo-panda-left-hands-mug",
     "Medium shot. Dev Panda standing on the LEFT handing a blank mug to Vibe Dragon standing on the RIGHT, who takes it "
     "with one clawed hand; Panda proud, Dragon pleasantly surprised.",
     "dvpnda on the left handing a blank mug to vbdrgn on the right, both standing, medium shot"),
    ("c04-duo-dragon-left-flipchart",
     "Medium wide shot. Vibe Dragon standing on the LEFT explaining at a blank flipchart; Dev Panda seated on the RIGHT "
     "taking notes on a blank notepad; Dragon patient, Panda attentive.",
     "vbdrgn on the left standing at a blank flipchart explaining, dvpnda on the right seated taking notes, medium wide shot"),
    ("c04-duo-rear-screen",
     "Medium wide shot from behind. Dev Panda on the LEFT and Vibe Dragon on the RIGHT, both seen from the rear, standing "
     "side by side looking up at one large blank wall screen; Dragon's single tail visible.",
     "full rear view, dvpnda on the left and vbdrgn on the right standing side by side looking at a large blank wall screen"),
    ("c04-duo-fist-bump",
     "Medium shot. Dev Panda on the LEFT and Vibe Dragon on the RIGHT facing each other in profile, bumping fists in the "
     "middle of the frame; both smiling, Panda excited, Dragon warm.",
     "dvpnda on the left and vbdrgn on the right facing each other in profile, fist bump, both smiling, medium shot"),
]


def main():
    jobs = []
    for jid, char, cells in SHEETS:
        name = "Vibe Dragon" if char == "dragon" else "Dev Panda"
        prompt = "\n".join([
            SHEET_HEAD,
            f"Character: {DRAGON if char == 'dragon' else PANDA}",
            "Cells, left-to-right, top-to-bottom: " + " ".join(f"({i}) {c}." for i, c in enumerate(cells, 1)),
            STYLE, STRICT, ANAT])
        jobs.append({"id": jid, "char": char, "kind": "sheet", "grid": [2, 2], "resolution": "2K", "aspect_ratio": "1:1",
                     "refs": REFS[char][:3], "cells": cells, "prompt": prompt, "subject": name})
    for jid, scene, cap in DUOS:
        prompt = "\n".join([
            "Using the attached reference images only for character identity and art style, draw ONE new single-panel "
            "illustration with exactly two characters (not a copy of any reference).",
            f"Characters: Dev Panda: {PANDA.split(': ', 1)[1]} Vibe Dragon: {DRAGON.split(': ', 1)[1]}",
            f"Scene: {scene}",
            "Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.",
            STYLE, STRICT, ANAT, "Landscape 4:3 image."])
        jobs.append({"id": jid, "char": "duo", "kind": "single", "resolution": "1K", "aspect_ratio": "4:3",
                     "refs": REFS["panda"][:2] + REFS["dragon"][:2], "cells": [cap], "prompt": prompt})
    with open(OUT / "batch-04.jsonl", "w") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")

    md = ["# Batch-04: Codex (GPT-image) prompts, 6 sheets + 4 two-shots", "",
          "Targets what run A1 gets wrong (rear views, pure profiles, yawning, pouring), the anatomy errors seen in the",
          "Hunyuan cells (hands, one tail, one-screen props) and two-shots with fixed left/right. None repeats an eval scene.", "",
          "For each job: start a fresh image request, attach the listed reference images from `data/refs/`, paste the prompt",
          "exactly, generate ONE image and save it under the given name in `data/incoming/codex/`. Sheets: square, as large",
          "as Codex allows (2048 ideal). Two-shots: landscape 4:3. Then tell Claude; `scripts/intake_cells.py` cuts and queues them.", ""]
    for j in jobs:
        kind = "sheet, 2x2, square" if j["kind"] == "sheet" else "two-shot, landscape 4:3"
        md += [f"## {j['id']}  ({kind})", "",
               "Attach: " + ", ".join(f"`data/refs/{r}.png`" for r in j["refs"]), "",
               f"Save as: `data/incoming/codex/{j['id']}.png`", "", "```", j["prompt"], "```", ""]
    (OUT / "batch-04.md").write_text("\n".join(md))
    print(f"wrote {len(jobs)} jobs -> {OUT.relative_to(ROOT)}/batch-04.{{jsonl,md}}")


if __name__ == "__main__":
    main()
