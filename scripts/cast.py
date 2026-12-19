"""The cast: everything character-specific, loaded from casts/<name>/ (cast.yaml + checklist.py).

The pipeline scripts take character ids, triggers, judge prompts and canon checks from here, so a different comic
needs a new cast folder, not code changes. Select it with COMIC_CAST (a folder; default casts/dpvd). Relative values
resolve against the repo root. Supported: exactly two characters (two-shots, identity margins and the edit loop assume
a pair); single-character panels use either one.

  from cast import CAST
  CAST.ids                       -> ["panda", "dragon"]
  CAST.trigger("panda")          -> "dvpnda panda"   (class_nouns=False -> "dvpnda")
  CAST.locate_prompt()           -> the judge's locate prompt
  CAST.checklist                 -> module with SYSTEM, SCHEMA, flags_of(answers, char)
"""
import importlib.util
import os
import re
from functools import cached_property
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


class Cast:
    def __init__(self, folder):
        folder = Path(folder).expanduser()
        self.dir = (folder if folder.is_absolute() else ROOT / folder).resolve()
        self.cfg = yaml.safe_load((self.dir / "cast.yaml").read_text())
        self.chars = self.cfg["characters"]
        self.ids = list(self.chars)
        self.style = self.cfg["style"]
        self.negative_tail = self.cfg["negative_tail"]
        if len(self.ids) != 2:  # two-shot prompts, identity margins ("the other one") and the edit loop assume two
            raise ValueError(f"{self.dir}: the pipeline supports casts of exactly two characters, got {self.ids}")
        cov = yaml.safe_load((ROOT / self.cfg["coverage"]).read_text()) if self.cfg.get("coverage") else {}
        self.canon = self.cfg.get("canon") or cov["canon"]   # {<id>: paragraph, style: ..., forbid: ...}
        self.refs = self.cfg.get("refs") or cov["refs"]      # {<id>: [ref names, best first]}
        self.refs_dir = ROOT / self.cfg.get("refs_dir", "data/refs")
        self.lora = (ROOT / self.cfg["lora"]).resolve() if self.cfg.get("lora") else None
        self.eval_prompts = ROOT / self.cfg.get("eval_prompts", "eval/prompts.yaml")

    def trigger(self, cid, class_nouns=True):
        c = self.chars[cid]
        return f"{c['trigger']} {c['class_noun']}" if class_nouns else c["trigger"]

    def name(self, cid):
        return self.chars[cid]["name"]

    def loop_name(self, cid):
        return self.chars[cid]["loop_name"]

    def other(self, cid):
        """The other character of a two-character cast (identity margins compare against it)."""
        return next(c for c in self.ids if c != cid)

    @property
    def pose_refs(self):
        return {(cid, side): ref for cid, c in self.chars.items() for side, ref in c.get("pose_refs", {}).items()}

    @property
    def canon_questions(self):
        return {k: tuple(v) for k, v in self.cfg.get("canon_questions", {}).items()}

    @property
    def canon_gates(self):
        return set(self.cfg.get("canon_gates", []))

    @property
    def character_words(self):
        return tuple(self.cfg.get("character_words", self.ids))

    def anatomy_flags(self, which):
        return tuple(self.cfg.get("anatomy_flags", {}).get(which, []))

    def locate_prompt(self):
        who = " and ".join(f"{self.name(c)} ({self.chars[c]['describe']})" for c in self.ids)
        labels = " or ".join(f'"{c}"' for c in self.ids)
        return (f"Find the cartoon characters in this image: {who}. For each character present, give its whole-body box "
                f"and its head box. "
                f'Answer ONLY with JSON: [{{"label": {labels}, "bbox_2d": [x1, y1, x2, y2], "head_2d": [x1, y1, x2, y2]}}]')

    def mentioned(self, text):
        """Character ids named in `text` as whole words ("the owl's" yes, "catch" for cat no), in cast order."""
        t = str(text).lower()
        return [c for c in self.ids if re.search(rf"(?<![a-z]){re.escape(c)}(?![a-z])", t)]

    def label_of(self, text):
        """Map a judge label ("the panda", "Dragon") to a character id; unknown labels pass through."""
        t = str(text).lower()
        return next(iter(self.mentioned(t)), t)

    def check_scenarios(self, scenarios):
        """Fail before any model loads if an eval/spec scenario names a character this cast does not have."""
        ok = set(self.ids) | {"duo"}
        bad = [s.get("id") for s in scenarios if s.get("char") not in ok
               or any(b.get("id") not in self.ids for b in s.get("bbox") or [])]
        if bad:
            raise SystemExit(f"scenarios {bad[:5]} name characters outside the cast {self.ids} ({self.dir.name})")


    @cached_property
    def checklist(self):
        spec = importlib.util.spec_from_file_location(f"cast_checklist_{self.dir.name}", self.dir / "checklist.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def rel(path):
    """Repo-relative string when inside the repo, else the absolute path (a cast may keep its LoRA elsewhere)."""
    if path is None:
        return None
    p = Path(path).resolve()
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


CAST = Cast(os.environ.get("COMIC_CAST", "casts/dpvd"))
