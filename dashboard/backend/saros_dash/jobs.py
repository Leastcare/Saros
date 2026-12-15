"""Operations that call the EXISTING SAROS command-line tools (no re-implementation). Outputs go ONLY to
dashboard/var/ (never evidence/). One job at a time.

  quality       ~/saros-venv  python -m saros.quality --rec R --out var/jobs/<id>/quality
  export        ~/lerobot-venv python -m saros.export_lerobot --rec R --out var/jobs/<id>/export
                then python -m saros.validate_lerobot --export ... --which accepted|rejected --out .../validate_<w>.json
  host_run      ~/saros-venv  python -m saros.sim_server --out var/live/<id>/sim  +  python -m saros.fake_ctrl
                (the v0.1 host-only test I1 pair: MuJoCo + Python stand-in controller; NOT the QNX controller)
"""
import os
import signal
import subprocess
import threading
import time
from datetime import datetime, timezone

from .paths import HOST, LEROBOT_PY, READ_ONLY, REPO, SAROS_PY, rel, safe_path, var_dir
from .live import event, _udp_bound

_jobs = {}
_lock = threading.Lock()


def _id(kind):
    return "%s_%s" % (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), kind)


def _env():
    return dict(os.environ, PYTHONPATH=str(HOST))


def _run_steps(job, steps):
    job["state"] = "running"
    log = open(job["dir"] / "job.log", "a")
    try:
        for name, cmd in steps:
            job["step"] = name
            if name.startswith("validate_") and not (job["dir"] / "export" / name.split("_", 1)[1]).exists():
                job.setdefault("steps", []).append(dict(name=name, rc=None, skipped="no %s dataset in this export" % name.split("_", 1)[1]))
                continue
            log.write("$ %s\n" % " ".join(map(str, cmd)))
            log.flush()
            p = subprocess.run(cmd, cwd=str(HOST), env=_env(), stdout=log, stderr=subprocess.STDOUT)
            job.setdefault("steps", []).append(dict(name=name, rc=p.returncode))
            if p.returncode not in (0, 2) or (p.returncode == 2 and name != "export"):
                job["state"] = "failed"
                event("job", "%s %s failed at %s (rc %d)" % (job["kind"], job["id"], name, p.returncode), "error")
                return
            if name == "export" and p.returncode == 2:  # recording rejected by the file gate: no dataset to validate
                break
        job["state"] = "done"
        event("job", "%s %s finished" % (job["kind"], job["id"]))
    finally:
        job["finished"] = time.time()
        log.close()


def start(kind, recording=None, duration=30):
    if READ_ONLY:  # second line of defence; the API already refuses every write in the public demo
        raise PermissionError("read-only public demo: jobs and processes are disabled")
    with _lock:
        if any(j["state"] in ("queued", "running") for j in _jobs.values()):
            raise RuntimeError("another dashboard job is running")
        jid = _id(kind)
        if kind in ("quality", "export"):
            rec = safe_path(recording)
            d = var_dir("jobs", jid)
            job = dict(id=jid, kind=kind, recording=recording, dir=d, state="queued", started=time.time())
            if kind == "quality":
                steps = [("quality", [SAROS_PY, "-m", "saros.quality", "--rec", rec, "--out", d / "quality"])]
            else:
                ex = d / "export"
                steps = [("export", [LEROBOT_PY, "-m", "saros.export_lerobot", "--rec", rec, "--out", ex]),
                         ("validate_accepted", [LEROBOT_PY, "-m", "saros.validate_lerobot", "--export", ex,
                                                "--which", "accepted", "--out", ex / "validate_accepted.json"]),
                         ("validate_rejected", [LEROBOT_PY, "-m", "saros.validate_lerobot", "--export", ex,
                                                "--which", "rejected", "--out", ex / "validate_rejected.json"])]
            _jobs[jid] = job
            threading.Thread(target=_run_export_guarded if kind == "export" else _run_steps,
                             args=(job, steps), daemon=True).start()
            event("job", "%s started on %s" % (kind, recording))
            return public(job)
        if kind == "host_run":
            if _udp_bound(50000):
                raise RuntimeError("UDP 127.0.0.1:50000 is in use (another simulator is running)")
            lib = REPO / "qnx" / "build" / "host" / "libsaros_clamp.so"
            if not lib.exists():
                raise RuntimeError("qnx/build/host/libsaros_clamp.so missing: run `make -C qnx host-test` first")
            duration = int(max(5, min(int(duration), 120)))
            d = var_dir("live", jid)
            log = open(d / "processes.log", "a")
            sim = subprocess.Popen([SAROS_PY, "-m", "saros.sim_server", "--port", "50000", "--duration", str(duration + 15),
                                    "--idle-timeout", "8", "--out", str(d / "sim")], cwd=str(HOST), env=_env(),
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            for _ in range(100):
                if _udp_bound(50000):
                    break
                time.sleep(0.1)
            ctrl = subprocess.Popen([SAROS_PY, "-m", "saros.fake_ctrl", "--port", "50000", "--rate", "100", "--duration",
                                     str(duration), "--out", str(d / "ctrl")], cwd=str(HOST), env=_env(),
                                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            job = dict(id=jid, kind=kind, dir=d, state="running", started=time.time(), duration=duration,
                       pids=[sim.pid, ctrl.pid], procs=[sim, ctrl])
            _jobs[jid] = job
            threading.Thread(target=_watch_host_run, args=(job,), daemon=True).start()
            event("host_run", "host-only run started (MuJoCo + fake_ctrl, %d s) -> %s" % (duration, rel(d)))
            return public(job)
        raise ValueError("unknown job kind %s" % kind)


def _run_export_guarded(job, steps):
    _run_steps(job, steps)


def _watch_host_run(job):
    for p in job["procs"]:
        p.wait()
    job["state"] = "stopped" if job.get("stop_requested") else "done"
    job["finished"] = time.time()
    job["rcs"] = [p.returncode for p in job["procs"]]
    event("host_run", "host-only run %s ended (%s)" % (job["id"], job["state"]))


def stop_host_run():
    """Stops ONLY processes the dashboard itself started (by PID)."""
    if READ_ONLY:
        raise PermissionError("read-only public demo: jobs and processes are disabled")
    for j in _jobs.values():
        if j["kind"] == "host_run" and j["state"] == "running":
            j["stop_requested"] = True
            for p in reversed(j["procs"]):
                if p.poll() is None:
                    p.send_signal(signal.SIGTERM)
            return public(j)
    raise RuntimeError("no dashboard-started host run is running")


def public(j):
    return {k: (rel(v) if k == "dir" else v) for k, v in j.items() if k not in ("procs",)}


def list_jobs():
    return [public(j) for j in sorted(_jobs.values(), key=lambda j: j["started"], reverse=True)]
