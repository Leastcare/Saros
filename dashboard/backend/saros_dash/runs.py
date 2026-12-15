"""Recorded run telemetry for playback (simulator logs of a finished run). Read-only, cached per file mtime."""
from functools import lru_cache

import numpy as np

from .catalog import run_dir
from .parse import J, cmd_row, read_csv, state_row


@lru_cache(maxsize=6)
def _tables(d, mtime):
    st = [state_row(r) for r in read_csv(f"{d}/sim_state.csv")]
    cm = [cmd_row(r) for r in read_csv(f"{d}/sim_cmd.csv")]
    return st, cm


def tables(run_id):
    d = run_dir(run_id)
    return _tables(str(d), (d / "sim_cmd.csv").stat().st_mtime)


def series(run_id, points=600):
    """Down-sampled joint series over the run (every k-th applied command): q after the step, command, target."""
    st, cm = tables(run_id)
    if not cm:
        return dict(n=0)
    k = max(1, len(cm) // points)
    sel = cm[::k]
    tgt = {s["sim_step"]: s["target"] for s in st}
    t = np.array([c["t_cycle_ns"] for c in cm], dtype=np.int64)
    cyc = np.array([c["cycle"] for c in cm])
    per = np.diff(t)[np.diff(cyc) == 1] / 1e6
    return dict(n=len(cm), step=k, joints=J,
                sim_step=[c["sim_step_after"] for c in sel], cycle=[c["cycle"] for c in sel],
                q=[[round(c["q_after"][j], 5) for c in sel] for j in range(6)],
                cmd=[[round(c["cmd"][j], 5) for c in sel] for j in range(6)],
                target=[[round(tgt.get(c["echo_sim_step"], [None] * 6)[j] or 0.0, 5) for c in sel] for j in range(6)],
                period_ms=dict(mean=float(per.mean()), p99=float(np.percentile(per, 99)), max=float(per.max()),
                               over_11=int((per > 11).sum()), n=int(len(per))) if len(per) else None,
                first_cycle=cm[0]["cycle"], last_cycle=cm[-1]["cycle"])


def _r(v, d=6):
    return [round(x, d) for x in v]


@lru_cache(maxsize=6)
def _trajectory(d, mtime):
    st, cm = _tables(d, mtime)
    by = {}
    for s in st:  # one row per sim step; repeated HELLO replies of step 0 carry identical state
        by[s["sim_step"]] = s
    steps = sorted(by)
    applied = {c["sim_step_after"] - 1: c for c in cm}  # command computed for (and applied from) the state of this step
    S = [by[k] for k in steps]
    C = [applied.get(k) for k in steps]
    return dict(
        n=len(steps), joints=J, sim_step=steps, sim_time_ns=[s["sim_time_ns"] for s in S],
        episode_id=[s["episode_id"] for s in S], flags=[s["flags"] for s in S],
        q=[_r([s["q"][j] for s in S]) for j in range(6)], qd=[_r([s["qd"][j] for s in S]) for j in range(6)],
        target=[_r([s["target"][j] for s in S]) for j in range(6)],
        cmd=[[round(c["cmd"][j], 6) if c else None for c in C] for j in range(6)],
        cycle=[c["cycle"] if c else None for c in C], echo_sim_step=[c["echo_sim_step"] if c else None for c in C],
        t_cycle_ns=[c["t_cycle_ns"] if c else None for c in C],
        note="pose = simulator observation q at each sim step (sim_state.csv); cmd = action the controller computed from "
             "the state it echoed and the simulator applied after this step (sim_cmd.csv, sim_step_after = step + 1)",
    )


def trajectory(run_id):
    d = run_dir(run_id)
    return _trajectory(str(d), (d / "sim_cmd.csv").stat().st_mtime)


def frame(run_id, index):
    """One applied command (by index into sim_cmd rows) and the state the simulator had sent at its echo step."""
    st, cm = tables(run_id)
    i = max(0, min(int(index), len(cm) - 1))
    c = cm[i]
    by = {s["sim_step"]: s for s in st}
    s = by.get(c["echo_sim_step"])
    nxt = by.get(c["sim_step_after"])
    return dict(index=i, n=len(cm), cmd=c, state_at_echo=s, state_after=nxt)
