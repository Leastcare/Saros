"""Catalogue of recorded runs and recordings, discovered from the files that exist (no hard-coded run list).

A RUN is any directory containing the simulator logs sim_cmd.csv + sim_state.csv (written by sim_server --out <dir>/sim).
A RECORDING is any *.bin file starting with the saros-rec magic "SRRF".
Both are discovered under evidence/ (historical), runs/ (scratch) and dashboard/var/ (dashboard-owned).
"""
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from .parse import kv_block, load_json, num, read_text
from .paths import EVIDENCE, SCRATCH, VAR, REPO, rel  # noqa: F401

CONSOLES = ("ctrl_console.log", "guest_ctrl_console.log", "guest_console.log", "fake_ctrl.log")
REC_CONSOLES = ("rec_console.log", "guest_rec_console.log")
_cache = {"t": 0, "runs": None, "recs": None}


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def _phase(relp):
    m = re.match(r"evidence/(v0\.\d)/", relp)
    if m:
        return m.group(1)
    return "scratch" if relp.startswith("runs/") else "dashboard"


def _platform(d: Path, cfg, console_text):
    if cfg and cfg.get("platform"):
        return {"qnx_qemu_tcg": "qnx", "linux_python": "linux_python"}.get(cfg["platform"], cfg["platform"])
    # 1. host-only runs: fake_ctrl writes <dir>/fake_ctrl.log (scripts/run_i1.sh) or ctrl_ctrl.csv without a guest log
    if (d / "fake_ctrl.log").exists() or "step6_i1" in str(d):
        return "host_fake_ctrl"
    # 2. Linux/Python baseline summaries are tagged "(py-ctrl Linux baseline)"
    if console_text and "py-ctrl Linux baseline" in console_text:
        return "linux_python"
    # 3. saros-ctrl summaries captured from the QNX guest console
    if console_text and "saros-ctrl summary" in console_text:
        return "qnx"
    return "unknown"


def describe_run(d: Path):
    relp = rel(d)
    cfg = load_json(d / "config.json")
    console = next((d / c for c in CONSOLES if (d / c).exists()), None)
    ctext = read_text(console) if console else None
    summ = kv_block(ctext, "saros-ctrl summary:") if ctext else None
    simsum = load_json(d / "sim_summary.json") or {}
    vr = load_json(d / "verify_run.json") or load_json(d / "verify_report.json")
    vrec = load_json(d / "rec_verify_rec.json")
    rec_console = next((d / c for c in REC_CONSOLES if (d / c).exists()), None)
    rtext = read_text(rec_console) if rec_console else None
    rsum = kv_block(rtext, "saros-rec summary:") if rtext else None
    recs = sorted(p for p in d.glob("*.bin") if _is_rec(p))
    started = (cfg or {}).get("started")
    mtime = (d / "sim_cmd.csv").stat().st_mtime
    plat = _platform(d, cfg, ctext)
    timing = None
    if ctext:
        m = re.search(r"timing \[([^\]]+)\]: period_ms min=([0-9.]+) mean=([0-9.]+) max=([0-9.]+)", ctext[ctext.rfind("saros-ctrl summary"):] if "saros-ctrl summary" in ctext else ctext)
        if m:
            timing = dict(clock=m.group(1), min_ms=float(m.group(2)), mean_ms=float(m.group(3)), max_ms=float(m.group(4)))
    prio = None
    if summ and "checks_passed" in summ:
        prio = dict(policy="SCHED_FIFO", expected=num(summ.get("expected")), checks_passed=num(summ.get("checks_passed")),
                    current_min=num(summ.get("current_min")), current_max=num(summ.get("current_max")))
    return dict(
        id=relp, dir=relp, phase=_phase(relp), name=d.name, platform=plat, config=cfg,
        started=started or _iso(mtime), files_mtime=_iso(mtime),
        sim_summary={k: simsum.get(k) for k in ("applied", "states_sent", "hello", "stale", "bad_size", "bad_magic",
                                                "foreign_src", "final_sim_step", "episode_steps", "mujoco", "timestep")},
        ctrl_summary={k: num(v) for k, v in (summ or {}).items()} or None,
        ctrl_console=rel(console) if console else None, timing=timing, priority=prio,
        recorder_summary={k: num(v) for k, v in (rsum or {}).items()} or None,
        rec_console=rel(rec_console) if rec_console else None,
        recordings=[rel(p) for p in recs],
        verify_run=dict(PASS=vr.get("PASS"), checks={k: v.get("ok") for k, v in vr.get("checks", {}).items()},
                        label=vr.get("label"), file=rel(d / ("verify_run.json" if (d / "verify_run.json").exists() else "verify_report.json")))
        if vr else None,
        verify_rec=dict(PASS=vrec.get("PASS"), checks={k: v.get("ok") for k, v in vrec.get("checks", {}).items()},
                        file=rel(d / "rec_verify_rec.json")) if vrec else None,
        notes=[rel(p) for p in d.glob("NOTE*.md")],
    )


def _is_rec(p: Path):
    try:
        with open(p, "rb") as f:
            return f.read(4) == b"SRRF"
    except OSError:
        return False


def scan(force=False):
    if not force and _cache["runs"] is not None and time.time() - _cache["t"] < 15:
        return _cache["runs"], _cache["recs"]
    runs, recs = [], []
    for root in (EVIDENCE, SCRATCH, VAR):
        if not root.exists():
            continue
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [x for x in dirnames if x not in ("accepted", "rejected", "data", "meta", "__pycache__")]
            if Path(dirpath) == VAR:  # fault-lab test copies are never listed with real runs / recordings
                dirnames[:] = [x for x in dirnames if not x.startswith("faults")]
            d = Path(dirpath)
            if "sim_cmd.csv" in files and "sim_state.csv" in files:
                try:
                    runs.append(describe_run(d))
                except Exception as e:  # keep the catalogue usable; report the broken run explicitly
                    runs.append(dict(id=rel(d), dir=rel(d), name=d.name, phase=_phase(rel(d)), platform="unknown",
                                     error="could not parse run: %s" % e))
            for f in files:
                if f.endswith(".bin") and _is_rec(d / f):
                    recs.append(rel(d / f))
    runs.sort(key=lambda r: r.get("started") or "", reverse=True)
    _cache.update(t=time.time(), runs=runs, recs=sorted(set(recs)))
    return runs, _cache["recs"]


def find_run(run_id):
    runs, _ = scan()
    for r in runs:
        if r["id"] == run_id:
            return r
    return None


def run_dir(run_id) -> Path:
    r = find_run(run_id)
    if not r:
        raise FileNotFoundError(run_id)
    return REPO / r["dir"]
