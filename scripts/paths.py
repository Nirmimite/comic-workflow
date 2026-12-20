"""Machine-specific locations, in one place. Override with environment variables on another machine:
  DPVD_PYTHON      interpreter used for subprocesses (default: the interpreter running this script, i.e. your venv)
  DPVD_COMIC_REPO  the comic repo with framework/ and comics/; relative values and ~ are resolved to an absolute path.
                   If unset: the path on the first line of `paths.local` in the repo root (git-ignored, for one
                   machine's layout), else a sibling folder dev-panda-and-vibe-dragon.
Scripts import this as `from paths import ...`, so run them directly (`python scripts/<name>.py`), which puts
scripts/ on sys.path; importing them as a package from the repo root is not supported.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = os.environ.get("DPVD_PYTHON", sys.executable)
_LOCAL = ROOT / "paths.local"
_DEFAULT = (_LOCAL.read_text().splitlines() or [""])[0].strip() if _LOCAL.is_file() else ""
COMIC_REPO = Path(os.environ.get("DPVD_COMIC_REPO") or _DEFAULT or ROOT.parent / "dev-panda-and-vibe-dragon").expanduser().resolve()
