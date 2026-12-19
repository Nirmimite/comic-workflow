"""Anatomy/canon checklist for the Dev Panda & Vibe Dragon cast (moved verbatim from scripts/vlm_audit.py, 2026-12-19).

The cloud audit (vlm_audit.py) and the local judge (judge.checklist) send SYSTEM + SCHEMA with an image and compute
flags in code with flags_of(answers, char), where char is a character id or "duo". A new cast writes its own version.
"""

SYSTEM = """You audit training images for a comic LoRA. Two characters exist:
- Dev Panda: adult giant panda, round black-and-white head, TWO black ears, black eye patches around both eyes, \
small black nose, complete round-rim spectacles (two lenses + bridge), dark hoodie with white drawstrings, black paws \
(black paws are CORRECT, not a flaw).
- Vibe Dragon: adult Eastern dragon, long snout, swept-back horns, spiky dorsal mane, two long whiskers, scaled body, \
pale ribbed belly, clawed hands with four fingers and pointed claws, EXACTLY ONE tail, no wings, no clothing, no glasses.
Style target: monochrome graphite pencil + black ink on warm paper.
Look carefully and count exactly. Answer ONLY with JSON matching the schema; use null for a character not present."""

SCHEMA = """{
 "n_panda": int, "n_dragon": int, "n_other_characters": int,
 "panda": null | {"ears": int, "eye_patches": "both"|"one"|"none"|"not visible", "spectacles": "complete"|"partial"|"missing"|"not visible",
                  "spectacles_on_face": bool, "hoodie": bool, "arms_visible": int, "face_or_head_deformed": bool},
 "dragon": null | {"tails": int, "arms_visible": int, "hands_humanlike": bool, "wings": bool, "clothing": bool,
                   "horns": bool, "whiskers": bool, "face_or_head_deformed": bool},
 "merged_or_hybrid_character": bool,   // e.g. panda with a dragon snout, two dragons instead of panda+dragon
 "extra_or_missing_limbs": bool, "limb_belongs_to_wrong_character": bool,
 "duplicated_prop": bool,              // e.g. laptop with two screens, two boxes when one is held
 "every_visible_arm_ends_in_a_hand": bool, // false if an arm ends in a stump, mitten blob, or the hand is missing
 "laptop_screens_per_laptop": null | int,  // null if no laptop
 "props": [str],                       // visible objects, short nouns: laptop, mug, desk, chair, book...
 "view": "front"|"three-quarter left"|"three-quarter right"|"profile left"|"profile right"|"rear"|"rear three-quarter",
 "caption_view_matches": bool,         // does the drawn view match the view stated in the caption?
 "caption_action_matches": bool,
 "text_or_symbols": bool, "speech_bubble": bool, "colour_or_non_graphite_style": bool,
 "notes": str                          // one short sentence on the worst problem, or ""
}"""



def _int(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default



def flags_of(a: dict, char: str) -> list[str]:
    f = []
    for k in ("n_panda", "n_dragon", "n_other_characters", "laptop_screens_per_laptop"):
        if a.get(k) is not None:
            a[k] = _int(a[k], a[k])
    for sub in ("panda", "dragon"):
        for k in ("ears", "tails", "arms_visible"):
            if isinstance(a.get(sub), dict) and a[sub].get(k) is not None:
                a[sub][k] = _int(a[sub][k], None)
    want = {"panda": (1, 0), "dragon": (0, 1), "duo": (1, 1)}.get(char)
    if want and (a.get("n_panda"), a.get("n_dragon")) != want:
        f.append(f"characters panda={a.get('n_panda')} dragon={a.get('n_dragon')}")
    if a.get("n_other_characters"):
        f.append("extra character")
    p, d = a.get("panda") or {}, a.get("dragon") or {}
    if p:
        if p.get("ears") is not None and p.get("ears") not in (1, 2):
            f.append(f"panda ears={p.get('ears')}")
        if p.get("eye_patches") in ("one", "none"):
            f.append(f"panda eye patches {p.get('eye_patches')}")
        if p.get("spectacles") in ("partial", "missing") or p.get("spectacles_on_face") is False:
            f.append(f"spectacles {p.get('spectacles')}{'' if p.get('spectacles_on_face', True) else ' off face'}")
        if p.get("hoodie") is False:
            f.append("no hoodie")
        if p.get("arms_visible") == 0:
            f.append("panda no arms visible")
        if p.get("face_or_head_deformed"):
            f.append("panda head deformed")
    if d:
        if (d.get("tails") or 1) > 1:
            f.append(f"dragon tails={d.get('tails')}")
        if d.get("hands_humanlike"):
            f.append("dragon human-like hands")
        if d.get("wings"):
            f.append("dragon wings")
        if d.get("clothing"):
            f.append("dragon clothing")
        if d.get("arms_visible") == 0:
            f.append("dragon no arms visible")
        if d.get("face_or_head_deformed"):
            f.append("dragon head deformed")
    for k, label in (("merged_or_hybrid_character", "hybrid/merged character"), ("extra_or_missing_limbs", "extra/missing limbs"),
                     ("limb_belongs_to_wrong_character", "limb on wrong character"), ("duplicated_prop", "duplicated prop"),
                     ("text_or_symbols", "text/symbols"), ("speech_bubble", "speech bubble"),
                     ("colour_or_non_graphite_style", "style off")):
        if a.get(k):
            f.append(label)
    if a.get("every_visible_arm_ends_in_a_hand") is False:
        f.append("missing hand")
    if _int(a.get("laptop_screens_per_laptop"), 1) > 1:
        f.append(f"laptop with {a.get('laptop_screens_per_laptop')} screens")
    if a.get("caption_view_matches") is False:
        f.append(f"view is {a.get('view')}")
    if a.get("caption_action_matches") is False:
        f.append("action differs from caption")
    return f

