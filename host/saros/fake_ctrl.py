"""SAROS host-only stand-in for saros-ctrl (test I1). NOT the QNX controller; host Python timing is not real-time.

Behaviour mirrors the approved saros-ctrl design:
  - fixed-rate loop (default 100 Hz) on an absolute schedule t0 + k*period (time.monotonic_ns)
  - each cycle: drain all received SRST packets, keep the newest valid one; if none arrived, reuse the
    last one and increment missed_state_total
  - before the first valid state: send HELLO (no action)
  - on the first valid state: initialise the command filter from its q (validated, clamped)
  - action = filter(target from the newest state): the C filter in libsaros_clamp.so via ctypes, i.e. the
    same code saros-ctrl will use (non-finite target -> whole vector rejected, last valid command held)
  - send SRCM: cycle, echo_sim_step (sim_step of the state the action was computed from), t_cycle_ns,
    loop_overrun_us, missed_state_total, cmd
  - after --duration seconds: one final SRCM with SHUTDOWN (no action), then exit
Log: <out>_ctrl.csv (one row per cycle) and <out>_ctrl_summary.json. Files are created exclusively.
Usage: python -m saros.fake_ctrl --port 50000 --rate 100 --duration 60 --out runs/i1/ctrl
"""
import argparse
import csv
import ctypes
import json
import os
import socket
import time

from . import wire
from .limits import REPO

LIB = os.path.join(REPO, "qnx", "build", "host", "libsaros_clamp.so")
F6 = ctypes.c_float * 6
CLAMP_OK, CLAMP_REJECTED = 0, 1


class _Limits(ctypes.Structure):
    _fields_ = [("lo", F6), ("hi", F6)]


class _Filter(ctypes.Structure):
    _fields_ = [("hold", F6), ("rejected_total", ctypes.c_uint32), ("initialised", ctypes.c_uint32)]


def load_filter_lib():
    lib = ctypes.CDLL(LIB)
    lib.saros_so101_limits.restype = ctypes.POINTER(_Limits)
    lib.saros_filter_sizeof.restype = ctypes.c_size_t
    assert lib.saros_filter_sizeof() == ctypes.sizeof(_Filter)
    return lib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50000)
    ap.add_argument("--rate", type=float, default=100.0)
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    lib = load_filter_lib()
    lim = lib.saros_so101_limits()
    filt = _Filter()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setblocking(False)
    dst = (a.host, a.port)
    period_ns = int(round(1e9 / a.rate))
    n_cycles = int(round(a.duration * a.rate))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    f = open(a.out + "_ctrl.csv", "x", newline="")
    w = csv.writer(f)
    w.writerow(["cycle", "t_cycle_ns", "loop_overrun_us", "new_state", "used_sim_step", "missed_state_total",
                "filter_rc", "sent_flags", "bad_rx"])
    cnt = dict(cycles=0, hello_sent=0, actions_sent=0, states_rx=0, bad_rx=0, missed_state_total=0,
               filter_rejected=0, filter_init_cycle=None, max_overrun_us=0, overruns_ge_1ms=0)
    last = None
    t0 = time.monotonic_ns() + period_ns
    for k in range(n_cycles):
        target_t = t0 + k * period_ns
        while True:
            now = time.monotonic_ns()
            dt = target_t - now
            if dt <= 0:
                break
            time.sleep(dt / 1e9 if dt > 200_000 else 0)
        t_cycle = time.monotonic_ns()
        overrun_us = max(0, (t_cycle - target_t) // 1000)
        cnt["max_overrun_us"] = max(cnt["max_overrun_us"], overrun_us)
        cnt["overruns_ge_1ms"] += overrun_us >= 1000
        newest, bad = None, 0
        while True:
            try:
                data, _ = s.recvfrom(2048)
            except BlockingIOError:
                break
            try:
                st = wire.decode_state(data)
            except wire.WireError:
                bad += 1
                continue
            cnt["states_rx"] += 1
            if newest is None or st.sim_step >= newest.sim_step:
                newest = st
        cnt["bad_rx"] += bad
        if newest is not None:
            last = newest
        elif last is not None:
            cnt["missed_state_total"] += 1
        rc = ""
        if last is None:
            flags = wire.CM_HELLO
            cmd = (0.0,) * 6
            echo = 0
        else:
            if not filt.initialised:
                r = lib.saros_filter_init(ctypes.byref(filt), F6(*last.q), lim)
                if r != CLAMP_OK:
                    raise SystemExit("initial state not finite: filter init rc=%d" % r)
                cnt["filter_init_cycle"] = k
            out = F6()
            rc = lib.saros_filter_apply(ctypes.byref(filt), F6(*last.target), lim, out)
            cnt["filter_rejected"] += rc == CLAMP_REJECTED
            cmd = tuple(out)
            flags = 0
            echo = last.sim_step
        pkt = wire.Command(k, echo, t_cycle, min(overrun_us, 2**32 - 1), cnt["missed_state_total"], flags, cmd)
        s.sendto(wire.encode_command(pkt), dst)
        cnt["hello_sent" if flags & wire.CM_HELLO else "actions_sent"] += 1
        cnt["cycles"] += 1
        w.writerow([k, t_cycle, overrun_us, int(newest is not None), echo if not flags else "", cnt["missed_state_total"],
                    rc, flags, bad])
    s.sendto(wire.encode_command(wire.Command(n_cycles, 0, time.monotonic_ns(), 0, cnt["missed_state_total"],
                                              wire.CM_SHUTDOWN, (0.0,) * 6)), dst)
    f.close()
    cnt.update(rate_hz=a.rate, duration_s=a.duration, filter_rejected_c=filt.rejected_total,
               timing_note="host Python on WSL2; not QNX; not real-time")
    with open(a.out + "_ctrl_summary.json", "x") as fj:
        json.dump(cnt, fj, indent=2)
    print("fake_ctrl: done %s" % json.dumps(cnt), flush=True)


if __name__ == "__main__":
    main()
