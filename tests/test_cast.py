#!/usr/bin/env python
"""Equivalence tests for the cast refactor (2026-12-19): the pipeline must behave exactly as before for the Dev Panda &
Vibe Dragon cast, and must not depend on those names for another cast.

  python tests/test_cast.py [--old-ref <git ref>]   (default ref: tag pre-cast-refactor, the last commit before the refactor)

1. Literals: every string the cast generates equals the constants the scripts used before.
2. Old vs new code on recorded inputs: the pre-refactor modules are read from git (`--old-ref`) and run side by side
   with the current ones on: every eval scenario x every prompt-flag combination (gen_batch), every panel of every
   production spec (make_panel), every instruction recorded in any loop log (iterate.parse), judge label normalisation,
   and score summaries / placement on every recorded scores.jsonl.
3. Recorded outputs: the A5 eval prompts and reference lists recorded per image are reproduced exactly.
4. A renamed two-character cast generates its own names everywhere and no Dev Panda / Vibe Dragon string.
CPU only; no model is loaded.
"""
import argparse
import glob
import importlib.util
import itertools
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "eval"))
os.chdir(ROOT)
FAILS = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}{'' if ok else ' :: ' + str(detail)[:300]}")
    if not ok:
        FAILS.append(name)


def old_module(ref, path, name, tmp):
    """Load the pre-refactor version of a module from git, importing its neighbours from the current tree."""
    src = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True, check=True).stdout
    f = Path(tmp) / f"{name}.py"
    f.write_text(src)
    spec = importlib.util.spec_from_file_location(name, f)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ROOT / path)  # ROOT inside the module resolves to this repo
    spec.loader.exec_module(mod)
    return mod


# The pre-refactor inline prompt logic of gen_batch.main(), verbatim except for indentation and the function wrapper.
def old_eval_prompt(sc, canon, refs, a, build_prompt):
    chars = ["panda", "dragon"] if sc["char"] == "duo" else [sc["char"]]
    r = [str(ROOT / "data/refs" / f"{x}.png") for c in chars for x in refs[c][: a.refs_per_char]]
    prompt = build_prompt(sc, canon, a.bbox)
    if a.short_prompt:
        trig = ({"panda": "dvpnda panda", "dragon": "vbdrgn wingless dragon"} if a.class_nouns
                else {"panda": "dvpnda", "dragon": "vbdrgn"})
        prompt = ", ".join([trig[c] for c in chars] + ["dpvdstyle", sc["text"].rstrip(".")]) + ", no text, no speech bubbles, no logos"
    elif a.lora:
        trig = {"panda": "dvpnda", "dragon": "vbdrgn"}
        prompt = ", ".join([trig[c] for c in chars] + ["dpvdstyle"]) + ". " + prompt
    if a.refs_per_char_zero:
        r = []
    return prompt, r


def main():
    ap = argparse.ArgumentParser()
    # the last commit before the refactor, by tag: a commit id changes when history is rewritten, the tag moves with it
    ap.add_argument("--old-ref", default="pre-cast-refactor")
    a = ap.parse_args()
    if subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{a.old_ref}^{{commit}}"], cwd=ROOT,
                      capture_output=True).returncode != 0:
        raise SystemExit(f"git ref {a.old_ref!r} not found: run `git fetch --tags` (a shallow clone lacks it), "
                         "or pass --old-ref <commit before the cast refactor>")
    import yaml
    from cast import CAST, Cast
    tmp = tempfile.mkdtemp()

    # ---- 1. literals
    j_old = old_module(a.old_ref, "scripts/judge.py", "judge_old", tmp)
    import judge
    check("judge.LOCATE", judge.LOCATE == j_old.LOCATE, judge.LOCATE)
    check("judge.ANATOMY", judge.ANATOMY == j_old.ANATOMY)
    for fn in ("SYSTEM", "SCHEMA"):
        va = old_module(a.old_ref, "scripts/vlm_audit.py", "vlm_audit_old", tmp)
        check(f"checklist.{fn}", getattr(CAST.checklist, fn) == getattr(va, fn))
    ml_src = subprocess.run(["git", "show", f"{a.old_ref}:scripts/make_layered.py"], capture_output=True, text=True).stdout
    ns = {}
    exec("\n".join(l for l in ml_src.splitlines() if l.startswith(("CANON_Q = ", "           \"", "CANON_GATES ="))), ns)
    import make_layered
    check("make_layered.CANON_Q", make_layered.CANON_Q == ns["CANON_Q"], make_layered.CANON_Q)
    check("make_layered.CANON_GATES", make_layered.CANON_GATES == ns["CANON_GATES"])
    it_old = old_module(a.old_ref, "scripts/iterate.py", "iterate_old", tmp)
    import iterate
    for k in ("POSE_REFS", "NAME", "ANATOMY"):
        check(f"iterate.{k}", getattr(iterate, k) == getattr(it_old, k))
    # the cast's LoRA was retired on 2026-12-25 (licence gate); the old value was the A5 adapter
    check("iterate.LORA retired (None; was A5)", iterate.LORA is None and str(it_old.LORA).endswith("A5-step0001320.safetensors"))
    mp_old = old_module(a.old_ref, "scripts/make_panel.py", "make_panel_old", tmp)
    import make_panel
    check("make_panel.LORA retired (None; was A5)", make_panel.LORA is None and str(mp_old.LORA).endswith("A5-step0001320.safetensors"))
    cov = yaml.safe_load((ROOT / "data/coverage.yaml").read_text())
    check("cast canon/refs = coverage.yaml", CAST.canon == cov["canon"] and CAST.refs == cov["refs"])
    check("iterate --chars choices", CAST.ids == ["panda", "dragon"])

    # ---- 2. old vs new code on recorded inputs
    import gen_batch
    gb_old = old_module(a.old_ref, "scripts/gen_batch.py", "gen_batch_old", tmp)
    ev = yaml.safe_load((ROOT / "eval/prompts.yaml").read_text())
    n = bad = 0
    for sc in ev["scenarios"]:
        for bbox, short, nouns, lora, rpc, zero in itertools.product([0, 1], [0, 1], [0, 1], [None, "x"], [0, 2, 4], [0, 1]):
            ns_ = types.SimpleNamespace(bbox=bool(bbox), short_prompt=bool(short), class_nouns=bool(nouns), lora=lora,
                                        refs_per_char=rpc, refs_per_char_zero=bool(zero))
            n += 1
            if gen_batch.eval_prompt(sc, CAST.canon, CAST.refs, ns_) != old_eval_prompt(sc, cov["canon"], cov["refs"], ns_, gb_old.build_prompt):
                bad += 1
    check(f"gen_batch eval prompts ({n} scenario x flag cases)", bad == 0, f"{bad} differ")
    n = bad = bad_nolora = 0
    for spec in sorted(glob.glob("production/*.yaml")):
        for p in (yaml.safe_load(open(spec)) or {}).get("panels", []):
            if "chars" not in p or "text" not in p:
                continue
            for route in ("single", "duo"):
                if route == "single" and len(p["chars"]) != 1:
                    continue
                n += 1
                make_panel.LORA = mp_old.LORA  # with a LoRA configured: singles unchanged; two-shots drop the boxes
                want = mp_old.prompt_of(p, cov["canon"], route) if route == "single" else \
                    gb_old.build_prompt({"char": "duo", "text": p["text"]}, cov["canon"], False)
                if make_panel.prompt_of(p, CAST.canon, route) != want:
                    bad += 1
                make_panel.LORA = None  # this cast now: the long canon prompt, no bbox
                sc = {"char": p["chars"][0] if route == "single" else "duo", "text": p["text"]}
                if make_panel.prompt_of(p, CAST.canon, route) != gb_old.build_prompt(sc, cov["canon"], False):
                    bad_nolora += 1
    check(f"make_panel prompts with a LoRA: singles as before, two-shots without boxes ({n})", n > 0 and bad == 0, f"{bad} differ")
    check(f"make_panel prompts without a LoRA = long canon prompt, no bbox ({n})", n > 0 and bad_nolora == 0, f"{bad_nolora} differ")
    instr = set()
    for f in glob.glob("runs/**/loop.jsonl", recursive=True):
        for line in open(f):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            for k in ("instruction", "instruct"):
                if isinstance(r.get(k), str):
                    instr.add(r[k])
    for f in glob.glob("notes/figures/*.txt"):
        instr |= {l.strip() for l in open(f) if l.strip() and not l.startswith("#")}
    bad = [(t, c) for t in sorted(instr) for c in (["panda"], ["dragon"], ["panda", "dragon"])
           if iterate.parse(t, c) != it_old.parse(t, c)]
    check(f"iterate.parse ({len(instr)} recorded instructions x 3 casts of chars)", len(instr) > 10 and not bad, bad[:3])
    labels = ["panda", "Panda", "the panda", "Dev Panda", "dragon", "Vibe Dragon", "a dragon", "person", "cat", ""]
    old_lab = lambda lab: "panda" if "panda" in lab else "dragon" if "dragon" in lab else lab  # noqa: E731 (judge.py, old)
    check("judge label normalisation", all(CAST.label_of(l.lower()) == old_lab(l.lower()) for l in labels))
    import score
    sc_old = old_module(a.old_ref, "eval/score.py", "score_old", tmp)
    n = bad = 0
    for f in sorted(glob.glob("runs/*/scores.jsonl")):
        rows = [json.loads(l) for l in open(f) if l.strip()]
        if not rows or "model" not in rows[0]:
            continue
        n += 1
        def outcome(f, rows=rows):
            try:
                return json.dumps(f(rows))
            except Exception as e:  # noqa: BLE001  (some old score files lack fields; both versions must agree)
                return type(e).__name__
        same = outcome(score.summarize) == outcome(sc_old.summarize)
        bad += not same
        for r in rows:
            if r.get("char") == "duo" and "placement_ok" in r:
                new_ok = int(all(r.get(f"{c}_id_margin", -1) > 0 for c in CAST.ids))
                bad += new_ok != r["placement_ok"]
    if n == 0:
        print("SKIP score summaries (no local runs/; clean checkout)")
    else:
        check(f"score summaries + placement ({n} recorded score files)", n > 5 and bad == 0, f"{bad} differ")

    # ---- 2b. per-image scenario resolution: a run mixing default and --eval sidecars scores each against its own file
    run = Path(tmp) / "mixrun"
    (run / "out").mkdir(parents=True)
    alt_eval = Path(tmp) / "alt_eval.yaml"
    alt_eval.write_text(yaml.safe_dump({"scenarios": [{"id": "S1", "prompt": "OVERRIDE"}]}))
    (run / "out" / "a.json").write_text(json.dumps({"scenario": "S1"}))
    (run / "out" / "b.json").write_text(json.dumps({"scenario": "S1", "eval_file": str(alt_eval)}))
    for x in ("a", "b", "orphan"):
        (run / "out" / f"{x}.png").write_bytes(b"")
    saved = score.score_image, score.summarize, score.ROOT
    score.ROOT = Path(tmp) / "fakeroot"
    (score.ROOT / "eval").mkdir(parents=True)
    score.score_image = lambda p, s: {"image": p.name, "prompt": s["prompt"]}
    score.summarize = lambda rows: {}
    try:
        score.score_run(run, {"S1": {"id": "S1", "prompt": "DEFAULT"}}, False)
        got = [json.loads(x) for x in open(run / "scores.jsonl")]
        empty = score.score_run(Path(tmp) / "nothing", {}, False) if (Path(tmp) / "nothing" / "out").mkdir(parents=True) is None else None
    finally:
        score.score_image, score.summarize, score.ROOT = saved
    check("scorer resolves each image's own scenario file; empty run returns False",
          got == [{"image": "a.png", "prompt": "DEFAULT"}, {"image": "b.png", "prompt": "OVERRIDE"}] and empty is False, got)

    # ---- 3. recorded A5 eval prompts and refs
    n = bad = 0
    for d in glob.glob("runs/*A5-step0001320-flux2-4b-q8-short3-*/out"):
        for j in glob.glob(f"{d}/*.json"):
            m = json.loads(open(j).read())
            sc = next(s for s in ev["scenarios"] if s["id"] == m["scenario"])
            ns_ = types.SimpleNamespace(bbox=m["bbox"], short_prompt=m["short_prompt"], class_nouns=m["class_nouns"],
                                        lora=m["lora"], refs_per_char=2, refs_per_char_zero=not m["refs"])
            p, r = gen_batch.eval_prompt(sc, CAST.canon, CAST.refs, ns_)
            n += 1
            bad += (p != m["prompt"]) or ([Path(x).name for x in r] != m["refs"])
    if n == 0:
        print("SKIP recorded A5 eval prompts (no local runs/; clean checkout)")
    else:
        check(f"recorded A5 eval prompts/refs ({n} images)", n == 64 and bad == 0, f"{bad} differ")

    # ---- 4. a renamed cast
    alt = Path(tmp) / "alt"
    alt.mkdir()
    y = (ROOT / "casts/dpvd/cast.yaml").read_text()
    for o, nw in (("panda:", "cat:"), ("dragon:", "owl:"), ("Dev Panda", "Mo Cat"), ("Vibe Dragon", "Ollie Owl"),
                  ("dvpnda", "mocat"), ("vbdrgn", "olowl"), ("dpvdstyle", "mostyle"), ("wingless dragon", "owl"),
                  ("class_noun: panda", "class_noun: cat"), ("[panda,", "[cat,"), ("[dragon,", "[owl,"),
                  ("the panda", "the cat"), ("the dragon", "the owl"), ("panda-002-r2-listening-profile", "c1"),
                  ("dragon-004-p2-sipping-profile", "o1"),
                  ("a giant panda in a hoodie and spectacles", "a tabby cat"), ("an Eastern dragon with horns", "a barn owl"),
                  ("coverage: data/coverage.yaml", "canon: {cat: A cat., owl: An owl., style: Ink., forbid: No text.}\n"
                   "refs: {cat: [c1], owl: [o1]}")):
        y = y.replace(o, nw)
    (alt / "cast.yaml").write_text(y)
    (alt / "checklist.py").write_text("SYSTEM = SCHEMA = ''\n\ndef _int(v, d):\n    return d\n\ndef flags_of(a, c):\n    return []\n")
    C = Cast(alt)
    txt = " ".join([C.locate_prompt(), C.trigger("cat"), C.trigger("owl", False), C.style,
                    str(C.pose_refs), str(C.canon_questions), C.name("owl"), C.loop_name("cat")])
    check("renamed cast ids", C.ids == ["cat", "owl"] and C.other("cat") == "owl" and C.label_of("The Owl") == "owl", C.ids)
    check("renamed cast has no dpvd strings", not any(w in txt.lower() for w in ("panda", "dragon", "dvpnda", "vbdrgn", "dpvdstyle")), txt)
    try:
        bad3 = Path(tmp) / "three"
        bad3.mkdir()
        (bad3 / "cast.yaml").write_text(y.replace("characters:\n", "characters:\n  fox: {name: Fox, loop_name: Fox, describe: a fox, trigger: fx, class_noun: fox}\n"))
        Cast(bad3)
        check("three-character cast rejected", False)
    except ValueError:
        check("three-character cast rejected", True)

    # ---- 5. entry points and guards (in-process or with temp paths; no model loads, no real data touched)
    os.environ["COMIC_CAST"] = str(alt)
    probe = ("import sys, yaml; sys.path.insert(0, 'scripts'); import iterate, cast, make_panel\n"
             "print(iterate.parse('move the owl left so it can catch the ball', ['cat', 'owl'])['who'],"
             " cast.CAST.label_of('a barn owl'), cast.CAST.label_of('catcher'))\n"
             "for f, arg in ((cast.CAST.check_scenarios, yaml.safe_load(open('eval/prompts.yaml'))['scenarios']),"
             " (make_panel.check_panels, [{'id': 'x', 'chars': ['panda']}])):\n"
             "    try:\n        f(arg); print('accepted')\n"
             "    except SystemExit as e:\n        print('refused' if 'outside the cast' in str(e) else 'other')\n")
    alt_run = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, cwd=ROOT)
    out = alt_run.stdout.split()
    check("alt cast: whole-word character match ('catch' is not cat)", out[:3] == ["owl", "owl", "catcher"],
          alt_run.stdout + alt_run.stderr[-300:])
    check("alt cast: eval scenarios and panel specs with other casts' characters are refused (before model load)",
          out[3:] == ["refused", "refused"], out)
    del os.environ["COMIC_CAST"]
    import build_data_A5
    t = Path(tmp)
    check("build_data_A5.overlaps guards the source", build_data_A5.overlaps(t / "a", t / "a")
          and build_data_A5.overlaps(t, t / "a") and build_data_A5.overlaps(t / "a" / "b", t / "a")
          and not build_data_A5.overlaps(t / "a6", t / "a4"))
    import export_episode
    pd = Path(tmp) / "pX"
    (pd / "green" / "mattes").mkdir(parents=True)
    (pd / "target").mkdir()
    (pd / "target" / "pX__s1.json").write_text(json.dumps({"model": "flux3", "q": 8, "lora": None}))
    (pd / "green" / "pX-panda-green__s1.json").write_text(json.dumps({"model": "flux2-4b", "q": 8, "lora": "loras/USED.safetensors"}))
    (pd / "green" / "pX-panda-green__s2.json").write_text(json.dumps({"model": "flux2-4b", "q": 8, "lora": "loras/STALE.safetensors"}))
    man = {"layers": [{"id": "panda", "layer": str(pd / "green/mattes/pX-panda-green__s1__layer.png")}],
           "plate": "x/plate-flux3__s1.png"}
    gl = export_episode.generation(pd, "pX", {"target_seed": 1}, man, pd / "pX__layers.json")
    gf = export_episode.generation(pd, "pX", {"target_seed": 1}, None, None)
    # an expression edit (layer source replaced) credits its loop's LoRA; a later placement-only step adds nothing;
    # a mirrored pick resolves to its green record
    (pd / "green" / "pX-dragon-green__s3.json").write_text(json.dumps({"model": "flux2-4b", "q": 8, "lora": "loras/USED.safetensors"}))
    base = {"layers": [{"id": "dragon", "layer": str(pd / "green/mattes/pX-dragon-green__s3__layer__mirror.png")}],
            "plate": "x/plate-flux3__s1.png"}
    (pd / "pX__layers.json").write_text(json.dumps(base))
    (pd / "edit").mkdir()
    (pd / "edit" / "loop.jsonl").write_text(json.dumps({"event": "start", "lora": "loras/EDIT.safetensors"}) + "\n")
    e1 = {**base, "parent": str(pd / "pX__layers.json"), "layers": [{"id": "dragon", "layer": str(pd / "edit/smile.png")}]}
    (pd / "edit" / "c1__layers.json").write_text(json.dumps(e1))
    (pd / "move").mkdir()
    (pd / "move" / "loop.jsonl").write_text(json.dumps({"event": "start", "lora": "loras/MOVE.safetensors"}) + "\n")
    e2 = {**e1, "parent": str(pd / "edit" / "c1__layers.json")}
    (pd / "move" / "c2__layers.json").write_text(json.dumps(e2))
    ge = export_episode.generation(pd, "pX", {"target_seed": 1}, e2, pd / "move" / "c2__layers.json")
    lay = ge["layer_dragon"]
    check("export provenance: mirrored source, edit credited, placement-only step not",
          lay["record"].endswith("pX-dragon-green__s3.json") and not lay.get("missing")
          and [x["lora"] for x in lay["edits"]] == ["loras/EDIT.safetensors"]
          and ge["lora"] == ["loras/EDIT.safetensors", "loras/USED.safetensors"], ge)
    check("export provenance follows the picked layer, not stale sidecars",
          gl["lora"] == "loras/USED.safetensors" and gf["lora"] is None, (gl["lora"], gf["lora"]))

    print(f"\n{'ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
