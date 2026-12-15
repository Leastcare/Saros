"""Parsers for existing SAROS outputs (formats read from the implementation, not assumed):
  sim_server  <prefix>_state.csv / _cmd.csv / _summary.json        (host/saros/sim_server.py)
  saros-ctrl / py-ctrl exit summary "saros-ctrl summary:" key=value (qnx/ctrl/saros_ctrl.c, host/saros/py_ctrl.py)
  saros-rec / py-rec exit summary  "saros-rec summary:" key=value   (qnx/rec/saros_rec.c, host/saros/py_rec.py)
"""
import csv
import io
import json
import os
import re

from saros import wire

J = list(wire.JOINT_NAMES)
KV = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s;]+)")


def kv_block(text, marker):
    """key=value pairs of the LAST block starting with marker (first occurrence of each key wins)."""
    if not text or marker not in text:
        return None
    blk = text[text.rindex(marker):]
    end = blk.find("MKRD_", 1)
    if end > 0:
        blk = blk[:end]
    out = {}
    for k, v in KV.findall(blk):
        out.setdefault(k, v)
    return out


def num(v):
    """Numeric text -> int/float; non-finite values (e.g. a summary printing 'inf') stay as their original text."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    if f != f or f in (float("inf"), float("-inf")):
        return str(v)
    return int(f) if f.is_integer() and "." not in str(v) else f


def read_text(p, limit=None):
    try:
        with open(p, "rb") as f:
            if limit:
                f.seek(max(0, os.path.getsize(p) - limit))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return None


def tail_csv(path, max_rows=400, max_bytes=262144):
    """Last rows of a CSV that may still be growing (header from line 1; a partial last line is dropped)."""
    with open(path, "rb") as f:
        header = f.readline().decode().strip().split(",")
        size = os.path.getsize(path)
        start = max(f.tell(), size - max_bytes)
        f.seek(start)
        chunk = f.read().decode("utf-8", "replace")
    lines = chunk.split("\n")
    if start > len(",".join(header)) + 1:
        lines = lines[1:]  # first line may be partial
    if lines and not chunk.endswith("\n"):
        lines = lines[:-1]  # last line may be partial (file being written)
    rows = []
    for ln in lines[-max_rows:]:
        ln = ln.strip()
        if not ln:
            continue
        vals = ln.split(",")
        if len(vals) == len(header):
            rows.append(dict(zip(header, vals)))
    return rows


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def state_row(r):
    return dict(sim_step=int(r["sim_step"]), sim_time_ns=int(r["sim_time_ns"]), episode_id=int(r["episode_id"]),
                flags=int(r["flags"]), reason=r.get("reason"), host_tx_ns=int(r["host_tx_ns"]),
                q=[float(r["q_" + n]) for n in J], qd=[float(r["qd_" + n]) for n in J],
                target=[float(r["target_" + n]) for n in J])


def cmd_row(r):
    return dict(cycle=int(r["cycle"]), echo_sim_step=int(r["echo_sim_step"]), t_cycle_ns=int(r["t_cycle_ns"]),
                loop_overrun_us=int(r["loop_overrun_us"]), missed_state_total=int(r["missed_state_total"]),
                flags=int(r["flags"]), host_rx_ns=int(r["host_rx_ns"]), cmd=[float(r["cmd_" + n]) for n in J],
                sim_step_after=int(r["sim_step_after"]), q_after=[float(r["q_after_" + n]) for n in J])


def load_json(p):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return None
