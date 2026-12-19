"""Machine-specific locations, in one place. Override with environment variables on another machine:
  DPVD_PYTHON      interpreter used for subprocesses (default: the interpreter running this script, i.e. your venv)
  DPVD_COMIC_REPO  the comic repo with framework/ and comics/ (default: a sibling folder dev-panda-and-vibe-dragon);
                   relative values and ~ are resolved to an absolute path.
Scripts import this as `from paths import ...`, so run them directly (`python scripts/<name>.py`), which puts
scripts/ on sys.path; importing them as a package from the repo root is not supported.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = os.environ.get("DPVD_PYTHON", sys.executable)
COMIC_REPO = Path(os.environ.get("DPVD_COMIC_REPO", ROOT.parent / "dev-panda-and-vibe-dragon")).expanduser().resolve()
