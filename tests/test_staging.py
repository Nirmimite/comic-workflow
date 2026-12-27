#!/usr/bin/env python
"""Staging rule tests (scripts/staging.py; notes/plan-layered-staging.md R4, S3, S5, T3-T5) on synthetic layers.

  python tests/test_staging.py
CPU only, no model, writes nothing.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import staging as st  # noqa: E402

W = H = 1024
fails = 0


def expect(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("PASS" if ok else "FAIL"), name, "" if ok else f"got {got!r} want {want!r}")


def layer(rects, size=(400, 600)):
    L = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    for r in rects:
        d.rectangle(r, fill=(80, 80, 80, 255))
    return L


def placed(L, scale, x, y):
    return {"L": L, "scale": scale, "x": x, "y": y}


# ---- height_ratio
body = layer([(100, 50, 300, 549)])  # alpha height 500 px at scale 1
lay = {"panda": placed(body, 1.0, 50, 400), "dragon": placed(body, 0.8, 600, 500)}
boxes = {"panda": [0, 300, 500, 950], "dragon": [500, 300, 1000, 950]}
before = dict(lay["panda"])
log = st.height_ratio(lay, {"num": "dragon", "den": "panda", "min": 1.0, "max": 1.3}, boxes, {})
hp = st.alpha_height(st.mask(st.resized(body, lay["panda"]["scale"])))
hd = st.alpha_height(st.mask(st.resized(body, lay["dragon"]["scale"])))
expect("ratio below min: den (panda) shrinks", log["changed"], "panda")
expect("achieved panda height within 2 px of dragon/min", abs(hp - hd / 1.0) <= 2, True)
expect("shrunk layer keeps its box bottom", lay["panda"]["y"] + round(549 * lay["panda"]["scale"]) <= 951, True)
expect("shrink only", lay["panda"]["scale"] < before["scale"], True)

lay = {"panda": placed(body, 0.6, 50, 400), "dragon": placed(body, 1.0, 600, 400)}
log = st.height_ratio(lay, {"num": "dragon", "den": "panda", "min": 1.0, "max": 1.3}, boxes, {})
hd = st.alpha_height(st.mask(st.resized(body, lay["dragon"]["scale"])))
expect("ratio above max: num (dragon) shrinks", log["changed"], "dragon")
expect("achieved dragon height within 2 px of panda*max", abs(hd - 1.3 * st.alpha_height(st.mask(st.resized(body, 0.6)))) <= 2, True)

lay = {"panda": placed(body, 0.8, 50, 400), "dragon": placed(body, 0.9, 600, 400)}
log = st.height_ratio(lay, {"num": "dragon", "den": "panda", "min": 1.0, "max": 1.3}, boxes, {})
expect("ratio in range: unchanged", (log["changed"], lay["panda"]["scale"], lay["dragon"]["scale"]), (None, 0.8, 0.9))
try:
    st.height_ratio(lay, {"num": "dragon", "den": "dragon", "min": 1.0, "max": 1.3}, boxes, {})
    expect("num == den refused", "passed", "refused")
except AssertionError:
    expect("num == den refused", "refused", "refused")
try:
    st.height_ratio(lay, {"num": "dragon", "den": "panda", "min": 1.4, "max": 1.3}, boxes, {})
    expect("min > max refused", "passed", "refused")
except AssertionError:
    expect("min > max refused", "refused", "refused")

# ---- contact: edge to edge
left = layer([(0, 0, 199, 599)], (200, 600))
right = layer([(0, 0, 199, 599)], (200, 600))
rule = {"left": "a", "right": "b", "left_rows": [0.3, 0.6], "right_rows": [0.3, 0.6], "overlap_px": 8, "fixed": []}
lay = {"a": placed(left, 1.0, 100, 300), "b": placed(right, 1.0, 500, 300)}  # gap 500 - 299 = 201
log = st.contact(lay, dict(rule), W)
expect("edge contact reaches -8 px", log.get("gap_after"), -8)
expect("both move, half each", (lay["a"]["x"], lay["b"]["x"]), (100 + 105, 500 - 104))

lay = {"a": placed(left, 1.0, 100, 300), "b": placed(right, 1.0, 500, 300)}
log = st.contact(lay, {**rule, "fixed": ["b"]}, W)
expect("fixed right layer: left moves all", (lay["a"]["x"], lay["b"]["x"], log.get("gap_after")), (309, 500, -8))

lay = {"a": placed(left, 1.0, 100, 300), "b": placed(right, 1.0, 280, 300)}  # already overlapping by 20
log = st.contact(lay, dict(rule), W)
expect("already past the target overlap: no move", (log.get("moved"), lay["a"]["x"], lay["b"]["x"]),
       ({"a": 0, "b": 0}, 100, 280))

lay = {"a": placed(left, 1.0, 0, 300), "b": placed(right, 1.0, 800, 300)}  # gap 601 > 2 * 0.25 W
log = st.contact(lay, dict(rule), W)
expect("cap exceeded: fails and rolls back", ("failed" in log, lay["a"]["x"], lay["b"]["x"]), (True, 0, 800))

lay = {"a": placed(left, 1.0, 100, 0), "b": placed(right, 1.0, 500, 700)}  # bands never share a row
log = st.contact(lay, dict(rule), W)
expect("no shared rows: fails", log.get("failed"), "no shared contact rows")

tailed = layer([(300, 0, 499, 599), (0, 500, 299, 560)], (500, 600))  # body + a tail to the left below the band
lay = {"a": placed(left, 1.0, -150, 300), "b": placed(tailed, 1.0, 60, 300)}  # b's tail would pass x 0
log = st.contact(lay, {**rule, "fixed": ["a"]}, W, cap=0.5)
expect("frame exit refused (a tail outside the band would cross x 0)", (log.get("failed"), lay["b"]["x"]),
       ("b would leave the frame", 60))
lay = {"a": placed(left, 1.0, 700, 300), "b": placed(right, 1.0, 1000, 300)}  # b partly off frame already
log = st.contact(lay, {**rule, "fixed": ["b"]}, W)
expect("a layer already over an edge may stay over it", "failed" in log, False)

lay = {"a": placed(left, 1.0, -100, 300), "b": placed(right, 1.0, 300, 300)}  # a clipped on the left, b moves left
log = st.contact(lay, {**rule, "fixed": ["a"]}, W)
expect("moving toward the partner never pushes alpha further off an edge (b stays in frame)", "failed" in log, False)
far = layer([(300, 0, 499, 599), (0, 500, 299, 560)], (500, 600))
lay = {"a": placed(left, 1.0, -150, 300), "b": placed(far, 1.0, -20, 300)}  # b's tail already over x 0; b moves left
log = st.contact(lay, {**rule, "fixed": ["a"]}, W, cap=0.5)
expect("a layer already over the left edge may not move further left", log.get("failed"), "b would leave the frame")
empty = layer([], (200, 600))
lay = {"panda": placed(body, 1.0, 50, 400), "dragon": placed(empty, 1.0, 600, 400)}
log = st.height_ratio(lay, {"num": "dragon", "den": "panda", "min": 1.0, "max": 1.3}, boxes, {})
expect("a layer with no alpha: failure logged, fit kept", ("failed" in log, lay["panda"]["scale"]), (True, 1.0))
expect("component area just under 2% fails", st.components_ok(layer([(0, 0, 141, 141)], (1024, 1024)))[0], False)

# a tail touching first, below the band, does not count
tail_left = layer([(0, 0, 199, 599), (199, 500, 399, 560)], (400, 600))  # body + a tail reaching right at rows 500-560
lay = {"a": placed(tail_left, 1.0, 100, 300), "b": placed(right, 1.0, 520, 300)}
log = st.contact(lay, dict(rule), W)
expect("tail below the band ignored: torso gap measured", log.get("gap_before"), 520 - 299)

# tip: a raised arm that is the furthest point in the band
arm = layer([(0, 0, 199, 599), (199, 290, 300, 310)], (400, 600))  # arm at rows 290-310 (band 0.35-0.70: 210-420)
shoulder = layer([(0, 0, 199, 599)], (200, 600))
r2 = {"left": "a", "right": "b", "left_rows": [0.35, 0.70], "right_rows": [0.35, 0.55], "left_feature": "tip",
      "right_feature": "edge", "overlap_px": 8, "fixed": ["b"]}
lay = {"a": placed(arm, 1.0, 100, 300), "b": placed(shoulder, 1.0, 600, 300)}
log = st.contact(lay, dict(r2), W)
expect("tip row is the median arm row (600); contact rows 580-620", (log.get("tip_rows", {}).get("a"), log.get("rows")),
       (600, [580, 620]))
expect("tip contact reaches -8 px from the arm", log.get("gap_after"), -8)
expect("tip: gap measured from the arm tip", log.get("gap_before"), 600 - (100 + 300))

# ---- prop components
one = layer([(100, 100, 500, 400)], (1024, 512))
expect("one solid prop passes", st.components_ok(one)[0], True)
two = layer([(100, 100, 300, 300), (600, 100, 800, 300)], (1024, 512))
expect("two detached blobs fail", st.components_ok(two)[0], False)
tiny = layer([(10, 10, 20, 20)], (1024, 512))
expect("tiny prop fails", st.components_ok(tiny)[0], False)

strip = layer([(0, 700, 1023, 767)], (1024, 768))  # a flat strip fitted in the e09 box lands below the frame
expect("prop that would be invisible in its box: 0 visible rows", st.visible_rows(strip, [0.45, 0.56, 1.0, 1.12], W, H), 0)
faint = layer([(0, 700, 1023, 767)], (1024, 768))
faint.putpixel((0, 0), (0, 0, 0, 1))  # one faint pixel stretches the raw bbox but is not visible alpha
expect("a faint pixel does not make an off-frame strip count as visible", st.visible_rows(faint, [0.45, 0.56, 1.0, 1.12], W, H), 0)
deskish = layer([(50, 100, 950, 700)], (1024, 768))
expect("desk-like prop is visible in the e09 box", st.visible_rows(deskish, [0.45, 0.56, 1.0, 1.12], W, H) > 50, True)

# ---- ownership (T5)
own = st.owned_objects({"panda": ["chair", "laptop"], "dragon": ["chair"]}, {"desk": {"require": {"desk": 1}}})
expect("e07: two declared chairs are allowed on both", ("chair" in st.forbidden_for("panda", own),
                                                        "chair" in st.forbidden_for("dragon", own)), (False, False))
expect("e07: dragon must not draw the laptop or the desk", st.forbidden_for("dragon", own), ["desk", "laptop"])
own9 = st.owned_objects({"panda": [], "dragon": ["chair"]}, {"desk": {"require": {"desk": 1, "monitor": 1}}})
expect("e09: a character matte with a monitor is refused (monitor forbidden)", "monitor" in st.forbidden_for("dragon", own9),
       True)
expect("e09: the desk prop may not draw a chair", "chair" in st.forbidden_for("desk", own9), True)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
