#!/usr/bin/env python
"""Cut character crops and two-shot panels from the published comics (Stage 2 decomposition).

Boxes are (left, top, right, bottom) in native pixels, set by eye from the actual artwork.
Off-canon Dragon appearances are excluded on purpose:
  001 baby quadruped, 005/006 robe, drafts/apologise glasses.
Two-shot panels still contain speech bubbles; they are flagged `needs_cleanup` for an edit pass.
Writes data/crops/{panda,dragon,duo}/*.png and data/crops/manifest.jsonl, plus a contact sheet.
"""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
C = Path.home() / "Projects/asadani/tools/dev-panda-and-vibe-dragon/comics"
EP = {
    "001": "2026/04/001-what-is-more-important", "002": "2026/04/002-fairness", "003": "2026/04/003-cheap-agents",
    "004": "2026/05/004-tool-addiction", "005": "2026/05/005-the-em-dash", "006": "2026/05/006-the-calculator",
    "007": "2026/05/007-lgtm", "seamless": "drafts/seamless", "apologise": "drafts/apologise",
}
# (episode, char, name, box, notes)
CROPS = [
    ("001", "panda", "rear-desk", (200, 360, 600, 950), "rear view; lighter watercolour-ish variant of the style"),
    ("002", "panda", "r1-worried-3q", (130, 55, 560, 350), ""),
    ("002", "dragon", "r1-armscrossed-3q", (780, 15, 1170, 350), ""),
    ("002", "panda", "r2-listening-profile", (80, 370, 480, 655), ""),
    ("002", "dragon", "r2-explaining-profile", (650, 360, 1150, 655), ""),
    ("002", "panda", "r3-armscrossed-3q", (90, 680, 470, 960), ""),
    ("002", "dragon", "r3-explaining-profile", (700, 670, 1060, 960), ""),
    ("003", "panda", "p1-pointing-front", (90, 180, 450, 545), "may clip bubble edge"),
    ("003", "panda", "p2-finger-raised", (715, 300, 960, 545), ""),
    ("003", "dragon", "p3-chin-claw-3q", (20, 580, 370, 1045), ""),
    ("003", "dragon", "p4-smirk-3q", (1150, 800, 1390, 1045), "partly cropped by panel edge"),
    ("004", "panda", "p1-excited-3q", (170, 180, 570, 590), ""),
    ("004", "dragon", "p2-sipping-3q", (880, 55, 1240, 590), "may clip bubble edge"),
    ("004", "panda", "p3-sheepish-3q", (160, 720, 520, 1110), ""),
    ("004", "dragon", "p4-pointing-3q", (790, 630, 1120, 1170), "may clip bubble edge"),
    ("005", "panda", "grumpy-front", (340, 250, 800, 900), "Dragon in this episode wears a robe: excluded"),
    ("006", "panda", "r1-explaining-3q", (110, 60, 490, 345), "Dragon robe: excluded"),
    ("006", "panda", "r2-gesturing-3q", (110, 400, 520, 680), ""),
    ("006", "panda", "r3-thinking-3q", (110, 730, 500, 965), ""),
    ("007", "panda", "p1-panicked-front", (150, 140, 460, 470), ""),
    ("007", "dragon", "p2-relaxed-3q", (990, 60, 1410, 470), ""),
    ("007", "panda", "p3-confused-3q", (20, 640, 320, 945), ""),
    ("007", "dragon", "p3-explaining-3q", (380, 560, 600, 945), "small in frame"),
    ("007", "panda", "p4-thumbsup-3q", (790, 580, 1110, 945), ""),
    ("seamless", "panda", "p1-alarmed-3q", (58, 567, 477, 986), ""),
    ("seamless", "dragon", "p1-alert-3q", (615, 450, 1007, 986), ""),
    ("seamless", "panda", "p2-calm-front", (1039, 551, 1431, 986), ""),
    ("seamless", "dragon", "p2-pointing-3q", (1463, 498, 2014, 986), ""),
    ("seamless", "panda", "p3-relieved-3q", (53, 1505, 477, 1969), ""),
    ("seamless", "dragon", "p3-mug-3q", (594, 1410, 1012, 1969), ""),
    ("seamless", "panda", "p4-wry-front", (1134, 1505, 1537, 1969), ""),
    ("seamless", "dragon", "p4-mug-shaking-3q", (1516, 1420, 2019, 1969), ""),
    ("apologise", "panda", "r1-worried-3q", (190, 60, 560, 325), "Dragon wears glasses here: excluded"),
    ("apologise", "panda", "r2-rear-3q", (130, 380, 450, 650), "rear three-quarter"),
    ("apologise", "panda", "r3-worried-front", (190, 690, 560, 965), ""),
    # two-shot panels (contain bubbles -> cleanup pass before training)
    ("002", "duo", "r1", (15, 15, 1525, 350), "needs_cleanup"),
    ("002", "duo", "r2", (15, 362, 1525, 655), "needs_cleanup"),
    ("002", "duo", "r3", (15, 668, 1525, 960), "needs_cleanup"),
    ("007", "duo", "p3", (15, 480, 765, 945), "needs_cleanup"),
    ("seamless", "duo", "p1", (52, 24, 1012, 984), "needs_cleanup"),
    ("seamless", "duo", "p2", (1035, 24, 2020, 984), "needs_cleanup"),
    ("seamless", "duo", "p3", (52, 1008, 1012, 1969), "needs_cleanup"),
    ("seamless", "duo", "p4", (1035, 1008, 2020, 1969), "needs_cleanup"),
]


def main():
    out = ROOT / "data/crops"
    rows = []
    for ep, char, name, box, note in CROPS:
        src = C / EP[ep] / "comic.png"
        im = Image.open(src).convert("RGB").crop(box)
        d = out / char
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{char}-{ep}-{name}.png"
        im.save(f)
        rows.append({"file": str(f.relative_to(ROOT)), "char": char, "episode": ep, "source": str(src.relative_to(C)),
                     "box": box, "size": im.size, "note": note, "needs_cleanup": "needs_cleanup" in note,
                     "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest()[:16], "origin": "published-comic"})
    (out / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    # contact sheet per character for visual check
    for char in ("panda", "dragon", "duo"):
        files = [ROOT / r["file"] for r in rows if r["char"] == char]
        T, cols = (240, 8) if char != "duo" else (360, 4)
        sheet = Image.new("RGB", (T * cols, (T + 16) * ((len(files) + cols - 1) // cols)), "white")
        dr = ImageDraw.Draw(sheet)
        for i, f in enumerate(files):
            t = Image.open(f); t.thumbnail((T, T)); x, y = (i % cols) * T, (i // cols) * (T + 16)
            sheet.paste(t, (x, y + 16)); dr.text((x + 2, y + 2), f.stem.replace(f"{char}-", "")[:34], fill="black")
        sheet.save(out / f"_sheet-{char}.png")
    print({c: sum(r["char"] == c for r in rows) for c in ("panda", "dragon", "duo")})


if __name__ == "__main__":
    main()
