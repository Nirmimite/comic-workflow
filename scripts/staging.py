"""Staging rules for layered compose (notes/plan-layered-staging.md: R4, S3, S5, T3-T5). Pure functions on placed
layers, used by layers_phase1.cmd_compose and make_layered (props); tested in tests/test_staging.py without a model.

A placed layer is (L, scale, x, y): the source RGBA, its scale, and the canvas offset of the resized raster, which is
exactly what compose pastes: L.resize((int(L.width * round(scale, 4)), int(L.height * round(scale, 4))), LANCZOS).
Alpha > 127 counts as the character. Rows and columns are canvas pixels.
"""
import math

import numpy as np
from PIL import Image

ALPHA = 127


def resized(L, scale):
    """The raster compose pastes for this scale (same call and rounding as layers_phase1.cmd_compose)."""
    s = round(scale, 4)
    return L.resize((int(L.width * s), int(L.height * s)), Image.LANCZOS)


def mask(L):
    return np.asarray(L.getchannel("A")) > ALPHA


def anchor_xy(ab, scale, box, align):
    """Anchor rule (layers_phase1 anchor branch): alpha bbox ab (layer px) at this scale, bottom on the box bottom,
    spare width placed by align. box in canvas px [x0, y0, x1, y1]. Returns float (x, y)."""
    slack = (box[2] - box[0]) - (ab[2] - ab[0]) * scale
    frac = {"left": 0.0, "right": 1.0}.get(align, 0.5)
    return box[0] + slack * frac - ab[0] * scale, box[3] - ab[3] * scale


def placed_rows(m, x, y):
    """{canvas row: (leftmost x, rightmost x)} of the alpha of mask m placed at (x, y)."""
    out = {}
    for r in np.nonzero(m.any(axis=1))[0]:
        cols = np.nonzero(m[r])[0]
        out[int(r) + y] = (int(cols[0]) + x, int(cols[-1]) + x)
    return out


def alpha_height(m):
    rows = np.nonzero(m.any(axis=1))[0]
    return int(rows[-1] - rows[0] + 1) if len(rows) else 0


def height_ratio(layers, rule, boxes, align, tol=2):
    """layers: {who: {"L", "scale", "x", "y"}} after the box fit; rule {num, den, min, max}; boxes {who: canvas px
    box}. Shrinks the layer that breaks [min, max] (den if the ratio is low, num if high), refits it by the anchor rule,
    and checks the achieved alpha height within tol px of its target on the composed raster. Returns a log dict;
    on failure the placement is unchanged."""
    num, den, lo, hi = rule["num"], rule["den"], float(rule["min"]), float(rule["max"])
    assert num != den and num in layers and den in layers, rule
    assert 0 < lo <= hi and math.isfinite(hi), rule
    h = {w: alpha_height(mask(resized(layers[w]["L"], layers[w]["scale"]))) for w in (num, den)}
    if not h[num] or not h[den]:
        return {"rule": "height_ratio", "before": dict(h), "changed": None, "failed": "a layer has no alpha"}
    r = h[num] / h[den]
    log = {"rule": "height_ratio", "before": dict(h), "ratio_before": round(r, 4)}
    if lo <= r <= hi:
        return {**log, "changed": None}
    who, target = (den, h[num] / lo) if r < lo else (num, h[den] * hi)
    P = layers[who]
    L = P["L"]
    ab = L.getchannel("A").getbbox()  # the same bbox the anchor fit in compose uses
    sc = P["scale"]
    got = 0
    for _ in range(4):  # the raster height is not exactly linear in scale (int sizes, resampling): refine
        if int(L.width * round(sc, 4)) < 1 or int(L.height * round(sc, 4)) < 1:
            break
        got = alpha_height(mask(resized(L, sc)))
        if not got or abs(got - target) <= tol:
            break
        sc = sc * target / got
    if got and int(L.width * round(sc, 4)) >= 1 and int(L.height * round(sc, 4)) >= 1:
        got = alpha_height(mask(resized(L, sc)))
    if not got or abs(got - target) > tol or sc > P["scale"]:  # zero alpha after resizing fails, placement kept
        return {**log, "changed": who, "failed": f"height {got} vs target {round(target, 1)}"}
    x, y = anchor_xy(ab, round(sc, 4), boxes[who], align.get(who))
    before = P["scale"]
    P.update(scale=round(sc, 4), x=int(round(x)), y=int(round(y)))
    h[who] = got
    return {**log, "changed": who, "scale_before": before, "scale_after": P["scale"], "after": dict(h),
            "ratio_after": round(h[num] / h[den], 4), "target_height": round(target, 1)}


def _band(rows, f0, f1):
    ys = sorted(rows)
    y0, h = ys[0], ys[-1] - ys[0] + 1  # inclusive alpha height
    return set(range(math.floor(y0 + f0 * h), math.ceil(y0 + f1 * h) + 1))


def _contact_rows(rows, band, feature, toward_right):
    """(rows, tip row or None)."""
    if feature == "edge":
        return band, None
    assert feature == "tip", feature
    ext = {r: (rows[r][1] if toward_right else -rows[r][0]) for r in band if r in rows}
    if not ext:
        return set(), None
    best = max(ext.values())
    tied = sorted(r for r, v in ext.items() if v >= best - 2)
    tip = tied[len(tied) // 2]  # median; on an even count the lower one in the image (larger row)
    return set(range(tip - 20, tip + 21)), tip


def contact(layers, rule, W, cap=0.25):
    """layers {who: {"L", "scale", "x", "y"}}; rule {left, right, left_rows, right_rows, left_feature, right_feature,
    overlap_px, fixed}. Slides left/right horizontally until the gap over the contact rows R is -overlap_px. Returns a
    log dict; on any failure the placement is unchanged ("failed" says why)."""
    a, b = rule["left"], rule["right"]
    ov = int(rule.get("overlap_px", 8))
    fixed = set(rule.get("fixed", []))
    rows = {w: placed_rows(mask(resized(layers[w]["L"], layers[w]["scale"])), layers[w]["x"], layers[w]["y"])
            for w in (a, b)}
    band_a, band_b = _band(rows[a], *rule["left_rows"]), _band(rows[b], *rule["right_rows"])
    ca, tip_a = _contact_rows(rows[a], band_a, rule.get("left_feature", "edge"), True)
    cb, tip_b = _contact_rows(rows[b], band_b, rule.get("right_feature", "edge"), False)
    R = sorted(ca & cb & set(rows[a]) & set(rows[b]))  # edge: its band; tip: tip row +/- 20 (S3)
    log = {"rule": "contact", "left": a, "right": b, "rows": [R[0], R[-1]] if R else None,
           "tip_rows": {a: tip_a, b: tip_b}, "bands": {a: [min(band_a), max(band_a)], b: [min(band_b), max(band_b)]}}

    def gap():
        return min(rows[b][r][0] - rows[a][r][1] for r in R)
    if not R:
        return {**log, "failed": "no shared contact rows"}
    g = gap()
    s = g + ov
    log.update(gap_before=g)
    if s <= 0:
        return {**log, "moved": {a: 0, b: 0}, "note": "already at or past the target overlap"}
    if a in fixed and b in fixed:
        return {**log, "failed": "both layers fixed"}
    mv = {a: 0 if a in fixed else (s if b in fixed else math.ceil(s / 2)),
          b: 0 if b in fixed else -(s if a in fixed else s // 2)}
    if any(abs(v) > cap * W for v in mv.values()):
        return {**log, "failed": f"move {mv} exceeds {cap} W"}
    for w, v in mv.items():  # no alpha may cross a frame edge it did not cross before
        xs0 = min(c[0] for c in rows[w].values()), max(c[1] for c in rows[w].values())
        xs1 = xs0[0] + v, xs0[1] + v
        if (xs1[0] < 0 and v < 0) or (xs1[1] > W - 1 and v > 0):  # more alpha off an edge (new or already crossed)
            return {**log, "failed": f"{w} would leave the frame"}
    new = {w: {r: (c[0] + mv[w], c[1] + mv[w]) for r, c in rows[w].items()} for w in (a, b)}
    g2 = min(new[b][r][0] - new[a][r][1] for r in R)
    if abs(g2 + ov) > 1:
        return {**log, "failed": f"achieved gap {g2}, wanted {-ov}"}
    for w, v in mv.items():
        layers[w]["x"] += v
    return {**log, "moved": mv, "gap_after": g2}


def visible_rows(L, box, W, H, align=None):
    """Rows of L's alpha bbox that land inside the canvas when L is fitted into box (fractions [x0, y0, x1, y1]) by the
    anchor rule (aspect kept, bottom on the box bottom). 0 = the prop would be invisible."""
    ab = L.getchannel("A").getbbox()  # the same fit as layers_phase1.stage (raw alpha bbox)
    if not ab:
        return 0
    b = [box[0] * W, box[1] * H, box[2] * W, box[3] * H]
    sc = min((b[2] - b[0]) / (ab[2] - ab[0]), (b[3] - b[1]) / (ab[3] - ab[1]))
    x, y = anchor_xy(ab, sc, b, align)
    m = mask(resized(L, sc))  # the raster compose pastes, alpha > 127, clipped to the canvas
    x, y = int(round(x)), int(round(y))
    h, w = m.shape
    m = m[max(0, -y):max(0, min(h, H - y)), max(0, -x):max(0, min(w, W - x))]
    return int(m.any(axis=1).sum()) if m.size else 0


def components_ok(L, lo=0.02, hi=0.90, main=0.90):
    """Prop matte gate (R5): alpha > 127, 8-connected components; the largest holds >= main of the alpha area, and the
    alpha area is lo-hi of the frame. Returns (ok, info)."""
    from scipy import ndimage
    m = mask(L)
    area = int(m.sum())
    if not area:
        return False, {"area": 0}
    lab, n = ndimage.label(m, structure=np.ones((3, 3), int))
    sizes = np.bincount(lab.ravel())[1:]
    af, mf = area / m.size, int(sizes.max()) / area
    info = {"area_frac": round(af, 4), "components": int(n), "main_frac": round(mf, 4)}
    return (lo <= af <= hi and mf >= main), info


def owned_objects(layer_props, prop_specs):
    """{layer id: set of objects it declares}: character props, and each prop layer's required objects."""
    own = {w: set(p) for w, p in layer_props.items()}
    for pid, P in (prop_specs or {}).items():
        own[pid] = set(P.get("require", {}))
    return own


def forbidden_for(who, own, extra=()):
    """Objects layer `who` must count 0 (strict): declared by another layer and not by `who` (T5), plus extra."""
    others = set().union(*[o for w, o in own.items() if w != who]) if len(own) > 1 else set()
    return sorted((others - own.get(who, set())) | set(extra))
