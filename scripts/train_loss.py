#!/usr/bin/env python
"""mflux-train writes per-step loss only inside checkpoint zips (<step>_loss.json), not to stdout,
so run.py cannot see it. This pulls the latest checkpoint's loss history into runs/<id>/loss.jsonl
and the run's Trackio project (as train/loss), so loss curves are tracked like everything else.

  train_loss.py runs/<id> <checkpoint_dir> [--project dpvd-lora] [--follow]   (--follow polls every 30 s while training runs)
"""
import argparse, json, subprocess, time, zipfile
from pathlib import Path


def latest_losses(ckdir: Path):
    zs = sorted(ckdir.rglob("*_checkpoint.zip"), key=lambda p: p.name)
    if not zs:
        return []
    for z_path in reversed(zs):  # newest first; a checkpoint still being written is skipped
        try:
            with zipfile.ZipFile(z_path) as z:
                name = next(n for n in z.namelist() if n.endswith("_loss.json"))
                return json.loads(z.read(name))["step_loss"]
        except (zipfile.BadZipFile, StopIteration, KeyError, ValueError, OSError):
            continue
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run"); ap.add_argument("ckdir")
    ap.add_argument("--project", default="dpvd-lora"); ap.add_argument("--follow", action="store_true")
    a = ap.parse_args()
    run, ckdir = Path(a.run).resolve(), Path(a.ckdir).resolve()
    import trackio
    tr = trackio.init(project=a.project, name=run.name + "-loss", config={"source_run": run.name, "ckdir": str(ckdir)})
    seen = 0
    while True:
        rows = latest_losses(ckdir)
        new = [r for r in rows if r["step"] > seen]
        with open(run / "loss.jsonl", "a") as f:
            for r in new:
                f.write(json.dumps(r) + "\n"); tr.log({"train/loss": r["loss"]}, step=r["step"])
        seen = max([seen] + [r["step"] for r in new])
        if not a.follow or subprocess.run(["pgrep", "-f", "mflux-train"], capture_output=True).returncode != 0:
            if a.follow:  # one last pass after training exits
                a.follow = False; continue
            break
        time.sleep(30)
    trackio.finish(); print(f"logged {seen} steps of loss")


if __name__ == "__main__":
    main()
