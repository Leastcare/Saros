"""Live system observation, host side only and read-only.

Sources (all observed from the host, nothing is sent to QNX and the serial console socket is never opened: QEMU's
chardev socket accepts one client and the run scripts need it):
  QEMU guest      /proc/<pid>/cmdline of qemu-system-x86_64 (vm tag from the serial socket path), console log file
                  runs/console_<tag>.log (QEMU's chardev logfile; read-only tail) -> boot state, saros-rec lines
  simulator       /proc/<pid>/cmdline of "saros.sim_server" (+ cwd) -> its --out prefix; /proc/net/udp -> port bound
  live telemetry  tail of <prefix>_state.csv / <prefix>_cmd.csv while sim_server writes them (lockstep: one cmd row per
                  applied action, so fresh rows prove the controller is sending actions)
  host processes  saros.fake_ctrl / saros.py_ctrl / saros.py_rec command lines
LIVE requires a running sim_server whose logs changed within FRESH_S seconds; otherwise nothing is reported as live.
"""
import os
import re
import time
from pathlib import Path

import numpy as np

from .parse import J, cmd_row, read_text, state_row, tail_csv
from .paths import DEMO, REPO, SCRATCH, rel

FRESH_S = 3.0
_events = []
_last = {}


def event(kind, text, level="info"):
    _events.append(dict(t=time.time(), kind=kind, text=text, level=level, source="LIVE"))
    del _events[:-200]


def live_events():
    return list(_events)


def _procs():
    out = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            raw = open("/proc/%s/cmdline" % pid, "rb").read()
        except OSError:
            continue
        if not raw:
            continue
        args = [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]
        try:
            cwd = os.readlink("/proc/%s/cwd" % pid)
        except OSError:
            cwd = None
        out.append((int(pid), args, cwd))
    return out


def _arg(args, name):
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) else None
    for a in args:
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return None


def _udp_bound(port):
    h = ":%04X" % port
    for f in ("/proc/net/udp", "/proc/net/udp6"):
        try:
            for ln in open(f).read().splitlines()[1:]:
                if ln.split()[1].endswith(h):
                    return True
        except OSError:
            pass
    return False


def _proc_cpu(pid):
    try:
        f = open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()
        return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError, ValueError):
        return None


def _console_state(tag):
    p = SCRATCH / ("console_%s.log" % tag)
    txt = read_text(p, limit=400_000)
    if txt is None:
        return dict(console_log=None)
    boots = [m.start() for m in re.finditer(r"Startup complete", txt)]
    last = txt[boots[-1]:] if boots else txt
    rec_ready = [m.group(0) for m in re.finditer(r"saros-rec: ready[^\n]*", last)]
    rec_done = [m.group(0) for m in re.finditer(r"saros-rec summary[^\n]*", last)]
    ctrl_run = [m.group(0) for m in re.finditer(r"saros-ctrl: running[^\n]*", last)]
    return dict(console_log=rel(p), console_mtime=p.stat().st_mtime, boot_complete=bool(boots),
                last_rec_ready=rec_ready[-1] if rec_ready else None, last_rec_summary=rec_done[-1] if rec_done else None,
                last_ctrl_running=ctrl_run[-1] if ctrl_run else None)


def _demo_status(now):
    """Public demo: no live system is attached and the host is never inspected (no /proc, no sockets)."""
    why = "public read-only demo: no live system is attached; all data is packaged, recorded evidence"
    return dict(server_time=now, fresh_window_s=FRESH_S, qemu=dict(running=False), udp_50000_bound=False,
                sim=dict(running=False), host_controller=[], host_recorder=[], mode="OFFLINE",
                controller=dict(state="OFFLINE", kind=None, evidence=why),
                recorder=dict(state="OFFLINE", kind=None, evidence=why), _live=None)


def status():
    now = time.time()
    if DEMO:
        return _demo_status(now)
    P = _procs()
    qemu = next(((p, a) for p, a, c in P if a and a[0].endswith("qemu-system-x86_64")), None)
    sims = [(p, a, c) for p, a, c in P if "saros.sim_server" in a]
    host_ctrl = [(p, a) for p, a, c in P if "saros.fake_ctrl" in a or "saros.py_ctrl" in a]
    host_rec = [(p, a) for p, a, c in P if "saros.py_rec" in a]
    S = dict(server_time=now, fresh_window_s=FRESH_S)
    if qemu:
        pid, a = qemu
        sock = next((x for x in a if "serial_" in x and ".sock" in x), "")
        m = re.search(r"serial_([A-Za-z0-9_.-]+)\.sock", sock)
        tag = m.group(1) if m else None
        S["qemu"] = dict(running=True, pid=pid, tag=tag, accel="TCG (no KVM)" if "kvm" not in " ".join(a) else "KVM",
                         cpu=_arg(a, "--cpu") or _arg(a, "-cpu"), smp=_arg(a, "-smp"), mem=_arg(a, "-m"),
                         host_cpu_s=_proc_cpu(pid), **(_console_state(tag) if tag else {}))
    else:
        S["qemu"] = dict(running=False)
    S["udp_50000_bound"] = _udp_bound(50000)
    live = None
    if sims:
        pid, a, cwd = sims[0]
        out = _arg(a, "--out")
        prefix = (Path(cwd) / out).resolve() if out and cwd else None
        st, cm = (Path(str(prefix) + "_state.csv"), Path(str(prefix) + "_cmd.csv")) if prefix else (None, None)
        mt = max((f.stat().st_mtime for f in (st, cm) if f and f.exists()), default=None)
        fresh = mt is not None and now - mt <= FRESH_S
        try:
            prel = rel(prefix) if prefix else None
        except ValueError:
            prel = str(prefix)
        S["sim"] = dict(running=True, pid=pid, out_prefix=prel, logs_age_s=None if mt is None else now - mt, fresh=fresh,
                        duration_arg=_arg(a, "--duration"))
        if fresh:
            live = dict(prefix=prefix, prel=prel)
    else:
        S["sim"] = dict(running=False)
    S["host_controller"] = [dict(pid=p, kind="fake_ctrl" if "saros.fake_ctrl" in a else "py_ctrl") for p, a in host_ctrl]
    S["host_recorder"] = [dict(pid=p, kind="py_rec") for p, a in host_rec]
    if live:
        S["mode"] = "LIVE"
        if S["host_controller"]:
            S["controller"] = dict(state="LIVE", kind=S["host_controller"][0]["kind"],
                                   evidence="host process + fresh SRCM rows in %s_cmd.csv" % live["prel"])
        elif S["qemu"]["running"]:
            S["controller"] = dict(state="LIVE", kind="saros-ctrl (QNX guest)",
                                   evidence="no host controller process; fresh SRCM rows arriving from the guest (10.0.2.2 -> 127.0.0.1:50000)")
        else:
            S["controller"] = dict(state="LIVE", kind="unknown", evidence="fresh SRCM rows; sender not identified")
    else:
        S["mode"] = "OFFLINE"
        S["controller"] = dict(state="OFFLINE", kind=None, evidence="no running simulator with fresh logs")
    if S["host_recorder"]:
        S["recorder"] = dict(state="LIVE", kind="py_rec (host)", evidence="host process")
    elif S["qemu"].get("last_rec_ready") and not S["qemu"].get("last_rec_summary") and live:
        S["recorder"] = dict(state="LIVE", kind="saros-rec (QNX guest)", line=S["qemu"]["last_rec_ready"],
                             evidence="'saros-rec: ready' in the QEMU console log after the last boot, no summary yet")
    else:
        S["recorder"] = dict(state="OFFLINE", kind=None, evidence="no recorder observed")
    # transitions -> events
    for key, val in (("mode", S["mode"]), ("qemu", S["qemu"]["running"]), ("sim", S["sim"]["running"]),
                     ("rec", S["recorder"]["state"])):
        if key in _last and _last[key] != val:
            event(key, "%s: %s -> %s" % (key, _last[key], val), "info")
        _last[key] = val
    S["_live"] = live
    return S


def joints(S):
    """Minimal live sample for the 3D twin (polled ~10 Hz): last state row + last command row, read from the last 8 kB
    of the files the running simulator writes, with the file age so the UI can show freshness. None if not LIVE."""
    live = S.get("_live")
    if not live:
        return None
    p = live["prefix"]
    st = tail_csv(str(p) + "_state.csv", max_rows=2, max_bytes=8192)
    cm = tail_csv(str(p) + "_cmd.csv", max_rows=2, max_bytes=8192)
    now = time.time()
    age = min((now - os.path.getmtime(str(p) + f) for f in ("_state.csv", "_cmd.csv") if os.path.exists(str(p) + f)), default=None)
    return dict(source="LIVE", prefix=live["prel"], read_at=now, logs_age_s=age,
                state=state_row(st[-1]) if st else None, cmd=cmd_row(cm[-1]) if cm else None)


def telemetry(S, rows=400):
    """Live telemetry from the files the running simulator is writing. Raises if not LIVE."""
    live = S.get("_live")
    if not live:
        return None
    p = live["prefix"]
    st = tail_csv(str(p) + "_state.csv", max_rows=rows)
    cm = tail_csv(str(p) + "_cmd.csv", max_rows=rows)
    out = dict(source="LIVE", prefix=live["prel"], read_at=time.time(), state=None, cmd=None, recent=None)
    if st:
        out["state"] = state_row(st[-1])
    if cm:
        c = [cmd_row(r) for r in cm]
        out["cmd"] = c[-1]
        t = np.array([x["t_cycle_ns"] for x in c], dtype=np.int64)
        cyc = np.array([x["cycle"] for x in c])
        per = np.diff(t)[np.diff(cyc) == 1] / 1e6
        if len(per):
            out["recent"] = dict(n=int(len(per)), mean_ms=float(per.mean()), max_ms=float(per.max()),
                                 p99_ms=float(np.percentile(per, 99)), hz=float(1000.0 / per.mean()),
                                 over_11ms=int((per > 11).sum()), clock="controller CLOCK_MONOTONIC (from SRCM t_cycle_ns)",
                                 series=[round(float(x), 4) for x in per[-200:]])
        out["applied_rows"] = None
    try:
        with open(str(p) + "_cmd.csv", "rb") as f:
            out["applied_rows"] = max(0, sum(1 for _ in f) - 1)
    except OSError:
        pass
    return out
