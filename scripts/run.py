#!/usr/bin/env python
"""Telemetry wrapper: run any command (mflux generate/train, benchmarks) and record everything.

Usage:
  run.py --project dpvd-baselines --name flux2-4b-q8-ref --tag model=flux2-klein-4b --tag q=8 \
         [--watch-dir runs/<id>/out] [--interval 2] -- mflux-generate-flux2-edit ...

Writes runs/<ts>-<name>/{config.json, stdout.log, metrics.jsonl, system.jsonl, summary.json}
and streams the same data to a Trackio project (view live with: trackio show).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
from paths import COMIC_REPO  # noqa: E402
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
GB = 1024**3

# Patterns for progress lines (mflux / tqdm / generic trainers). Kept loose on purpose;
# raw stdout is always saved so new formats can be re-parsed later.
PATTERNS = {
    "step": re.compile(r"\b(?:step|iter(?:ation)?)\s*[:=#]?\s*(\d+)(?:\s*/\s*(\d+))?", re.I),
    "epoch": re.compile(r"\bepoch\s*[:=#]?\s*(\d+)", re.I),
    "loss": re.compile(r"\bloss\s*[:=]\s*([-+]?\d*\.?\d+(?:e[-+]?\d+)?)", re.I),
    "lr": re.compile(r"\b(?:lr|learning[_ ]rate)\s*[:=]\s*([-+]?\d*\.?\d+(?:e[-+]?\d+)?)", re.I),
    "s_per_it": re.compile(r"(\d+\.?\d*)\s*s/it"),
    "it_per_s": re.compile(r"(\d+\.?\d*)\s*it/s"),
    "tqdm": re.compile(r"(\d+)/(\d+)\s*\["),
    # scripts/gen_batch.py lines
    "gen_image": re.compile(r"\[gen\] image (\d+)/(\d+)"),
    "gen_num": re.compile(r"\b(image_s|load_s|mlx_peak_gb):\s*([\d.]+)"),
}


def sh(cmd: list[str], cwd: Path | None = None) -> str:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def pkg_versions() -> dict:
    from importlib.metadata import PackageNotFoundError, version

    out = {}
    for p in ("mflux", "mlx", "trackio", "torch", "diffusers"):
        try:
            out[p] = version(p)
        except PackageNotFoundError:
            pass
    return out


def machine_info() -> dict:
    return {
        "chip": sh(["sysctl", "-n", "machdep.cpu.brand_string"]),
        "mem_gb": round(psutil.virtual_memory().total / GB, 1),
        "macos": platform.mac_ver()[0],
        "python": platform.python_version(),
        "gpu_wired_limit_mb": sh(["sysctl", "-n", "iogpu.wired_limit_mb"]),
    }


def proc_tree_rss(p: psutil.Process) -> int:
    total = 0
    try:
        procs = [p] + p.children(recursive=True)
    except psutil.Error:
        return 0
    for q in procs:
        try:
            total += q.memory_info().rss
        except psutil.Error:
            pass
    return total


class Recorder:
    def __init__(self, run_dir: Path, trackio_run):
        self.dir = run_dir
        self.tr = trackio_run
        self.lock = threading.Lock()
        self.metrics_f = open(run_dir / "metrics.jsonl", "a")
        self.system_f = open(run_dir / "system.jsonl", "a")
        self.peaks = {"rss_gb": 0.0, "mem_used_gb": 0.0, "swap_used_gb": 0.0, "mem_wired_gb": 0.0}
        self.last_step = 0
        self.t0 = time.time()

    def log(self, kind: str, data: dict):
        data = {"t": round(time.time() - self.t0, 2), **data}
        f = self.metrics_f if kind == "metrics" else self.system_f
        with self.lock:
            f.write(json.dumps(data) + "\n")
            f.flush()
            if self.tr is not None:
                try:
                    payload = {(("train_step" if k == "step" else k) if kind == "metrics" else f"sys/{k}"): v
                               for k, v in data.items() if isinstance(v, (int, float))}
                    self.tr.log(payload, step=self.last_step if kind == "metrics" else None)
                except Exception as e:  # never let telemetry kill a run
                    print(f"[run.py] trackio log failed: {e}", file=sys.stderr)

    def close(self):
        self.metrics_f.close()
        self.system_f.close()


def sampler(rec: Recorder, proc: psutil.Process, interval: float, stop: threading.Event):
    try:
        from trackio.apple_gpu import collect_apple_metrics
    except Exception:
        collect_apple_metrics = None
    while not stop.is_set():
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        row = {
            "rss_gb": round(proc_tree_rss(proc) / GB, 3),
            "mem_used_gb": round(vm.used / GB, 3),
            "mem_avail_gb": round(vm.available / GB, 3),
            "mem_wired_gb": round(getattr(vm, "wired", 0) / GB, 3),
            "swap_used_gb": round(sw.used / GB, 3),
            "swap_out_gb_total": round(sw.sout / GB, 3),
            "cpu_pct": psutil.cpu_percent(),
        }
        if collect_apple_metrics:
            try:
                g = collect_apple_metrics(include_cpu_metrics=False)
                row.update({k.replace("/", "_"): v for k, v in g.items()
                            if k.startswith("gpu") and isinstance(v, (int, float))})
            except Exception:
                pass
        for k in rec.peaks:
            rec.peaks[k] = max(rec.peaks[k], row.get(k, 0.0))
        rec.log("system", row)
        stop.wait(interval)


def scan_images(rec: Recorder, watch: list[Path], seen: set[Path]):
    for d in watch:
        if not d.exists():
            continue
        for p in sorted(d.rglob("*")):
            if p.suffix.lower() in IMG_EXT and p not in seen:
                seen.add(p)
                rec.log("metrics", {"event": "image", "path": str(p)})
                if rec.tr is not None:
                    try:
                        import trackio
                        rec.tr.log({"samples": trackio.Image(str(p), caption=p.name)}, step=rec.last_step)
                    except Exception as e:
                        print(f"[run.py] image log failed: {e}", file=sys.stderr)


def watcher(rec: Recorder, watch: list[Path], stop: threading.Event, seen: set[Path]):
    while not stop.wait(5):
        scan_images(rec, watch, seen)


NOISE = re.compile(r"Fetching \d+ files|Downloading|\.safetensors|it/s\]$.*files", re.I)


def parse_line(rec: Recorder, line: str):
    if NOISE.search(line):  # download/progress bars are not training steps
        return
    m = {}
    if (g := PATTERNS["gen_image"].search(line)) or line.startswith("[gen]"):
        if g:
            m["image_idx"], m["images_total"] = int(g.group(1)), int(g.group(2))
            rec.last_step = m["image_idx"]
        m.update({k: float(v) for k, v in PATTERNS["gen_num"].findall(line)})
        if len(m) > 2 or "load_s" in m:
            rec.log("metrics", m)
        return
    if (s := PATTERNS["step"].search(line)):
        m["step"] = int(s.group(1))
        if s.group(2):
            m["total_steps"] = int(s.group(2))
    elif (s := PATTERNS["tqdm"].search(line)):
        m["step"], m["total_steps"] = int(s.group(1)), int(s.group(2))
    for key in ("epoch", "loss", "lr"):
        if (s := PATTERNS[key].search(line)):
            m[key] = float(s.group(1))
    if (s := PATTERNS["s_per_it"].search(line)):
        m["s_per_it"] = float(s.group(1))
    elif (s := PATTERNS["it_per_s"].search(line)) and float(s.group(1)) > 0:
        m["s_per_it"] = round(1 / float(s.group(1)), 4)
    # Only record lines that carry a measurement, not bare step echoes.
    if any(k in m for k in ("loss", "s_per_it", "lr")):
        rec.last_step = m.get("step", rec.last_step)
        rec.log("metrics", m)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--group", help="Trackio group, e.g. stage1 / lora-A")
    ap.add_argument("--tag", action="append", default=[], help="key=value, repeatable")
    ap.add_argument("--note", default="", help="why this run exists (goes into config + index)")
    ap.add_argument("--watch-dir", action="append", default=[], help="log new images from here as samples")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--no-trackio", action="store_true")
    ap.add_argument("--stall-timeout", type=float, default=300,
                    help="seconds without any output before raising a stall alert (0 = off)")
    ap.add_argument("--no-xet", action="store_true", help="set HF_HUB_DISABLE_XET=1 for the child (Xet is on by default)")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        ap.error("missing command after --")

    if any(Path(c).name == "mflux-train" for c in cmd):  # licence gate before any run record or training starts
        sys.path.insert(0, str(ROOT / "scripts"))
        from licence_gate import train_preflight
        cfgs = [c.split("=", 1)[1] for c in cmd if c.startswith("--config=")]
        cfgs += [cmd[i + 1] for i, c in enumerate(cmd[:-1]) if c == "--config"]
        bare = sum(c == "--config" for c in cmd)  # a trailing bare --config also counts
        if len(cfgs) != 1 or bare + sum(c.startswith("--config=") for c in cmd) != 1 or any(
                c.startswith("--con") and c != "--config" and not c.startswith("--config=") for c in cmd):
            raise SystemExit("licence gate: mflux-train needs exactly one --config (no abbreviations); refusing")
        train_preflight(cfgs[0])
    run_id = f"{dt.datetime.now():%Y%m%d-%H%M%S}-{a.name}"
    run_dir = ROOT / "runs" / run_id
    run_dir.mkdir(parents=True)
    tags = dict(t.split("=", 1) for t in a.tag)
    watch = [Path(w.replace("{run_dir}", str(run_dir))) for w in a.watch_dir]
    watch = [w if w.is_absolute() else ROOT / w for w in watch]
    cmd = [c.replace("{run_dir}", str(run_dir)) for c in cmd]

    config = {
        "run_id": run_id, "project": a.project, "group": a.group, "note": a.note, "tags": tags,
        "cmd": shlex.join(cmd), "cwd": os.getcwd(), "started": dt.datetime.now().isoformat(timespec="seconds"),
        "machine": machine_info(), "packages": pkg_versions(),
        "git": {"comic_repo": sh(["git", "rev-parse", "HEAD"], COMIC_REPO) if COMIC_REPO.exists() else ""},
        "env": {"HF_HUB_DISABLE_XET": "1" if a.no_xet else "0"},
        "mem_at_start": {"used_gb": round(psutil.virtual_memory().used / GB, 2),
                         "avail_gb": round(psutil.virtual_memory().available / GB, 2)},
    }
    (run_dir / "config.json").write_text(json.dumps(config, indent=2))
    # Exact environment for reproducibility (cheap; one file per run).
    (run_dir / "pip-freeze.txt").write_text(sh([sys.executable, "-m", "pip", "freeze"]) + "\n")

    tr = None
    if not a.no_trackio:
        try:
            import trackio
            tr = trackio.init(project=a.project, name=run_id, group=a.group,
                              config={**config, **{f"tag_{k}": v for k, v in tags.items()}},
                              auto_log_gpu=False, auto_log_cpu=False)
        except Exception as e:
            print(f"[run.py] trackio disabled: {e}", file=sys.stderr)

    rec = Recorder(run_dir, tr)
    print(f"[run.py] {run_id}\n[run.py] $ {shlex.join(cmd)}", flush=True)
    t0 = time.time()
    log_f = open(run_dir / "stdout.log", "wb")
    env = os.environ.copy()
    if a.no_xet:
        env["HF_HUB_DISABLE_XET"] = "1"
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, env=env)
    last_out = [time.time()]
    stalled = [False]

    def stall_watch():
        while not stop.wait(15):
            idle = time.time() - last_out[0]
            if a.stall_timeout and idle > a.stall_timeout and not stalled[0]:
                stalled[0] = True
                msg = f"no output for {int(idle)}s"
                print(f"[run.py] STALL: {msg}", file=sys.stderr, flush=True)
                rec.log("metrics", {"event": "stall", "idle_s": int(idle)})
                if tr is not None:
                    try:
                        import trackio
                        trackio.alert(title="Run stalled", text=f"{run_id}: {msg}", level=trackio.AlertLevel.WARN)
                    except Exception:
                        pass
            elif idle < a.stall_timeout:
                stalled[0] = False
    ps = psutil.Process(proc.pid)
    stop = threading.Event()
    threads = [threading.Thread(target=sampler, args=(rec, ps, a.interval, stop), daemon=True),
               threading.Thread(target=stall_watch, daemon=True)]
    seen: set[Path] = {p for d in watch if d.exists() for p in d.rglob("*") if p.suffix.lower() in IMG_EXT}
    if watch:
        threads.append(threading.Thread(target=watcher, args=(rec, watch, stop, seen), daemon=True))
    for t in threads:
        t.start()

    def forward(sig, _):
        proc.send_signal(sig)
    signal.signal(signal.SIGINT, forward)
    signal.signal(signal.SIGTERM, forward)

    buf = b""
    while True:
        chunk = proc.stdout.read(4096)
        if not chunk:
            break
        last_out[0] = time.time()
        log_f.write(chunk)
        log_f.flush()
        sys.stdout.buffer.write(chunk)
        sys.stdout.flush()
        buf += chunk
        parts = re.split(rb"[\r\n]", buf)
        buf = parts.pop()
        for p in parts:
            if p.strip():
                parse_line(rec, p.decode("utf-8", "replace"))
    if buf.strip():
        parse_line(rec, buf.decode("utf-8", "replace"))
    code = proc.wait()
    stop.set()
    for t in threads:
        t.join(timeout=10)
    scan_images(rec, watch, seen)  # pick up images written in the final seconds

    summary = {
        "run_id": run_id, "exit_code": code, "wall_s": round(time.time() - t0, 1),
        "peaks": {k: round(v, 2) for k, v in rec.peaks.items()},
        "last_step": rec.last_step,
        "stalled": stalled[0],
        "finished": dt.datetime.now().isoformat(timespec="seconds"),
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    with open(ROOT / "runs" / "index.jsonl", "a") as f:
        f.write(json.dumps({**summary, "project": a.project, "group": a.group, "tags": tags,
                            "note": a.note, "cmd": config["cmd"]}) + "\n")
    if tr is not None:
        try:
            tr.log({f"summary/{k}": v for k, v in {"wall_s": summary["wall_s"], "exit_code": code,
                                                    **{f"peak_{k}": v for k, v in summary["peaks"].items()}}.items()})
            import trackio
            trackio.finish()
        except Exception as e:
            print(f"[run.py] trackio finish failed: {e}", file=sys.stderr)
    rec.close()
    log_f.close()
    print(f"[run.py] done exit={code} wall={summary['wall_s']}s peaks={summary['peaks']} -> {run_dir}", flush=True)
    sys.exit(code)


if __name__ == "__main__":
    main()
