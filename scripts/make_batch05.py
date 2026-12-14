#!/usr/bin/env python
"""Batch-05 OpenRouter pack (budget raised to $5 total by Anuj, 2026-12-13).

12 themed 2x2 sheets per character (24 sheets) -> sent to Nano Banana 3 AND Hunyuan 3.5 (best quality vs cheapest),
plus 12 two-shots (single 4:3 images) -> Nano Banana 3 only.
Targets A2's remaining gaps: yawning, pouring, pure profiles, hands, expressions, two-shots with fixed left/right.
Avoids every eval combo: no tea pouring, server racks, whiteboards, phones, surprised front close-ups, front yawn+mug,
and none of the e07-e16 two-shot layouts.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
b03 = [json.loads(l) for l in open(ROOT / "data/prompts/openrouter/batch-03.jsonl")]


def line(prefix, char):
    p = next(j["prompt"] for j in b03 if j["char"] == char and j["kind"] == "sheet")
    return next(l for l in p.splitlines() if l.startswith(prefix))


CHAR = {c: line("Character:", c).removeprefix("Character: ") for c in ("dragon", "panda")}
HEAD = next(l for l in b03[0]["prompt"].splitlines() if l.startswith("Using the attached"))
STYLE, STRICT = line("Style:", "dragon"), line("Strict:", "dragon")
ANAT = ("Anatomy: exactly two arms and two hands per character, every hand clearly drawn; the dragon has exactly one "
        "tail; each prop appears once (one laptop with one screen, one mug). Dev Panda always wears his spectacles.")
REFS = {"dragon": ["dragon-004-p2-sipping-profile", "dragon-004-p4-pointing-3q", "dragon-002-r1-armscrossed-3q"],
        "panda": ["panda-004-p1-excited-3q", "panda-002-r1-worried-3q", "panda-002-r2-listening-profile"]}

THEMES = {
    "yawn": ["front view, medium shot, standing, yawning widely with eyes squeezed shut, one hand over the mouth",
             "three-quarter view facing left, seated, yawning and stretching both arms overhead",
             "pure right-facing profile, standing, yawning, head tilted back",
             "three-quarter view facing right, seated at a desk, drowsy, head propped on one hand, eyes half closed"],
    "pour": ["pure left-facing profile, standing, pouring water from a plain jug into a glass held in the other hand",
             "front view, standing at a counter, pouring coffee from a plain carafe into a blank mug",
             "three-quarter view facing left, standing, pouring cereal from a plain box into a bowl",
             "pure right-facing profile, seated, pouring water from a plain bottle into a glass on a table"],
    "profile-left": ["pure left-facing profile, standing, arms crossed, skeptical",
                     "pure left-facing profile, seated at a desk typing on a blank laptop",
                     "pure left-facing profile, walking, carrying a plain box in both arms",
                     "pure left-facing profile, head and shoulders close-up, smiling"],
    "profile-right": ["pure right-facing profile, standing, reading a blank open book",
                      "pure right-facing profile, seated, drinking from a blank mug",
                      "pure right-facing profile, walking, relaxed stride",
                      "pure right-facing profile, head and shoulders close-up, thoughtful, eyes half closed"],
    "rear": ["full rear view from behind, standing, looking out a tall window, hands at his sides",
             "rear three-quarter view, seated at a desk typing on a blank laptop",
             "full rear view, walking away down a plain corridor",
             "rear three-quarter view, standing, looking back over his shoulder at the viewer, smiling"],
    "hands": ["front view, waving hello with one raised hand, friendly",
              "three-quarter view facing right, giving a thumbs up with one hand, pleased",
              "front view, both hands raised palms out, calming gesture",
              "three-quarter view facing left, holding a plain cardboard box with both hands"],
    "expr-front": ["front view, medium close-up, laughing with eyes squeezed shut",
                   "front view, medium close-up, sad, eyes downcast",
                   "front view, medium close-up, angry, frowning, teeth clenched",
                   "front view, medium close-up, confused, head tilted to one side"],
    "expr-3q": ["three-quarter view facing left, medium close-up, embarrassed, scratching the back of his head",
                "three-quarter view facing right, medium close-up, determined, slight frown",
                "three-quarter view facing left, medium close-up, bored, chin resting on one hand",
                "three-quarter view facing right, medium close-up, excited, both fists raised"],
    "fullbody": ["full body, front view, standing, hands at his sides, neutral",
                 "full body, three-quarter view facing left, sitting on a plain stool",
                 "full body, pure right-facing profile, running",
                 "full body, three-quarter view facing right, sitting cross-legged on the floor with a blank laptop"],
    "desk": ["three-quarter view facing right, seated at a desk, typing with both hands on a blank keyboard, focused",
             "front view, seated at a desk, head in both hands, stressed",
             "three-quarter view facing left, leaning back in an office chair, hands behind his head, relaxed",
             "pure left-facing profile, seated at a desk, writing in a blank notebook"],
    "objects": ["three-quarter view facing left, holding a blank mug in both hands near the chest, content",
                "front view, standing, holding a closed laptop under one arm",
                "three-quarter view facing right, standing, holding a plain closed umbrella",
                "three-quarter view facing left, holding a blank tablet and pointing at it with the other hand"],
    "sitting": ["three-quarter view facing right, sitting on a sofa, reading a blank sheet of paper",
                "front view, seated at a table, eating noodles from a plain bowl with chopsticks",
                "three-quarter view facing left, sitting on stairs, chin on hands, pensive",
                "rear three-quarter view, sitting on a bench, looking up at the sky"],
}

DUOS = [
    ("talk", "Dev Panda on the LEFT and Vibe Dragon on the RIGHT standing face to face, Panda gesturing while talking, Dragon listening calmly",
     "dvpnda on the left gesturing while talking, vbdrgn on the right listening calmly, both standing face to face"),
    ("dragon-typing", "Vibe Dragon on the LEFT seated at a desk typing on a blank laptop; Dev Panda on the RIGHT standing, holding a blank mug, watching over the desk",
     "vbdrgn on the left seated typing on a blank laptop, dvpnda on the right standing holding a blank mug, watching"),
    ("floor-laptop", "Dev Panda on the LEFT sitting on the floor with a blank laptop on his lap; Vibe Dragon on the RIGHT standing, looking down at him, amused",
     "dvpnda on the left sitting on the floor with a blank laptop, vbdrgn on the right standing looking down, amused"),
    ("walk-away", "Vibe Dragon on the LEFT and Dev Panda on the RIGHT walking away from the viewer side by side, both seen from behind; Dragon's single tail visible",
     "full rear view, vbdrgn on the left and dvpnda on the right walking away side by side"),
    ("sofa-laugh", "Dev Panda on the LEFT laughing and Vibe Dragon on the RIGHT smirking, both seated on one sofa",
     "dvpnda on the left laughing and vbdrgn on the right smirking, both seated on a sofa"),
    ("chess", "Vibe Dragon on the LEFT and Dev Panda on the RIGHT seated across a small table playing chess, both seen in profile; Dragon calm, Panda concentrating",
     "vbdrgn on the left and dvpnda on the right in profile, seated across a table playing chess"),
    ("blanket", "Dev Panda on the LEFT asleep on a sofa; Vibe Dragon on the RIGHT gently laying a plain blanket over him",
     "dvpnda on the left asleep on a sofa, vbdrgn on the right laying a blanket over him"),
    ("high-five", "Vibe Dragon on the LEFT and Dev Panda on the RIGHT, both standing in three-quarter view, giving each other a high five; both happy",
     "vbdrgn on the left and dvpnda on the right standing, high five, both happy"),
    ("desk-profile", "Dev Panda on the LEFT in profile facing right and Vibe Dragon on the RIGHT in profile facing left, talking across one desk",
     "dvpnda on the left in profile facing right, vbdrgn on the right in profile facing left, talking across a desk"),
    ("door", "Dev Panda on the LEFT carrying a plain cardboard box in both arms; Vibe Dragon on the RIGHT holding a door open for him, kind",
     "dvpnda on the left carrying a cardboard box, vbdrgn on the right holding a door open"),
    ("night-yawn", "At night, Dev Panda on the LEFT and Vibe Dragon on the RIGHT seated at neighbouring desks, both yawning",
     "night, dvpnda on the left and vbdrgn on the right seated at neighbouring desks, both yawning"),
    ("panda-shoulder", "Dev Panda on the LEFT standing and resting one paw on the shoulder of Vibe Dragon on the RIGHT, who is seated and tired; Panda encouraging",
     "dvpnda on the left standing with a paw on the shoulder of vbdrgn on the right, who is seated and tired"),
]


def main():
    jobs = []
    for char in ("dragon", "panda"):
        for theme, cells in THEMES.items():
            prompt = "\n".join([HEAD, f"Character: {CHAR[char]}",
                                "Cells, left-to-right, top-to-bottom: " + " ".join(f"({i}) {c}." for i, c in enumerate(cells, 1)),
                                STYLE, STRICT, ANAT])
            jobs.append({"id": f"b05-{char}-{theme}", "char": char, "kind": "sheet", "grid": [2, 2], "resolution": "2K",
                         "aspect_ratio": "1:1", "refs": REFS[char], "cells": cells, "prompt": prompt})
    duos = []
    for k, scene, cap in DUOS:
        prompt = "\n".join([
            "Using the attached reference images only for character identity and art style, draw ONE new single-panel "
            "illustration with exactly two characters (not a copy of any reference).",
            f"Characters: Dev Panda: {CHAR['panda'].split(': ', 1)[1]} Vibe Dragon: {CHAR['dragon'].split(': ', 1)[1]}",
            f"Scene: Medium shot. {scene}.",
            "Setting: simple warm-paper background with only a light hint of a modern office; keep it uncluttered.",
            STYLE, STRICT, ANAT, "Landscape 4:3 image."])
        duos.append({"id": f"b05-duo-{k}", "char": "duo", "kind": "single", "resolution": "1K", "aspect_ratio": "4:3",
                     "refs": REFS["panda"][:2] + REFS["dragon"][:2], "cells": [cap], "prompt": prompt})
    d = ROOT / "data/prompts/openrouter"
    for name, js in (("batch-05-sheets.jsonl", jobs), ("batch-05-duos.jsonl", duos)):
        with open(d / name, "w") as f:
            for j in js:
                f.write(json.dumps(j) + "\n")
    print(f"sheets={len(jobs)} duos={len(duos)}")


if __name__ == "__main__":
    main()
