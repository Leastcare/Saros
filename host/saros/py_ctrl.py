"""SAROS v0.4 Linux/Python BASELINE controller (benchmark counterpart of qnx/ctrl/saros_ctrl.c).

Same per-cycle behaviour as saros-ctrl: drain <= 64 pending UDP datagrams (non-blocking), accept SRST only from the
configured host:port, keep the newest by sim_step; no new state -> missed_state_total++; HELLO until the filter is
initialised from the first finite state; action = the SAME C command filter/clamp (libsaros_clamp.so via ctypes);
send SRCM {cycle, echo_sim_step, t_cycle_ns, loop_overrun_us, missed_state_total, cmd}; optional recorder publishing
with the SAME C SPSC ring (libsaros_ring.so) + a non-blocking notification; SHUTDOWN at the end; same summary keys.

Timing: absolute schedule t0 + k*period on CLOCK_MONOTONIC (time.monotonic_ns): sleep until 200 us before the
deadline, then spin (same strategy as the v0.1 host stand-in fake_ctrl). If late, the next cycle runs immediately
(catch-up), unlike the QNX periodic timer whose late pulses are compressed. No file I/O in the loop: per-cycle data
is kept in preallocated arrays and written after the loop. Scheduling: SCHED_OTHER, nice as started (real-time
priority needs root here; ulimit -r = 0).
Usage: python -m saros.py_ctrl --duration 60 [--rec-name N --rec-sock P] --cycles-out PREFIX
"""
import argparse
import ctypes
import os
import socket
import time

import numpy as np

from . import py_ring, wire
from .fake_ctrl import CLAMP_OK, CLAMP_REJECTED, F6, _Filter, load_filter_lib

MAX_DRAIN = 64


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50000)
    ap.add_argument("--rate", type=int, default=100)
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--rec-name")
    ap.add_argument("--rec-sock")
    ap.add_argument("--cycles-out", required=True, help="prefix; writes <prefix>_cycles.csv after the loop")
    a = ap.parse_args()
    lib = load_filter_lib()
    lim = lib.saros_so101_limits()
    filt = _Filter()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setblocking(False)
    dst = (a.host, a.port)
    ring = shm = nsock = None
    if a.rec_name:
        L = py_ring.lib()
        shm = py_ring.Shm(a.rec_name)
        if L.saros_ring_check(shm.ptr, shm.nbytes) != 0:
            raise SystemExit("py-ctrl: recorder ring header invalid or not ready")
        for off in range(0, shm.nbytes, 4096):  # pre-touch pages (as saros-ctrl)
            _ = shm.buf[off]
        nsock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        nsock.setblocking(False)
        shm.u32("producer_attached", 1)
        ring = L
    rec = py_ring.new_record()
    rp = rec.ctypes.data
    period = 1_000_000_000 // a.rate
    n = a.duration * a.rate
    T = np.zeros(n, np.int64)
    OV = np.zeros(n, np.int64)
    NEW = np.zeros(n, np.int8)
    ECHO = np.full(n, -1, np.int64)
    PUB = np.full(n, -1, np.int64)
    c = dict(cycles=0, hello_sent=0, actions_sent=0, shutdown_sent=0, states_rx=0, bad_size=0, bad_magic=0,
             foreign_rx=0, recv_errors=0, drain_limited=0, missed_state_total=0, nonfinite_blocked=0, send_errors=0,
             init_cycle=-1, rec_pushed=0, rec_dropped_full=0, rec_pair_errors=0, notify_ok=0, notify_fail=0)
    last = None
    first_notify_errno = 0
    cpu0 = os.times()
    t0 = time.monotonic_ns() + period
    for k in range(n):
        target = t0 + k * period
        while True:
            dt = target - time.monotonic_ns()
            if dt <= 0:
                break
            time.sleep(dt / 1e9 if dt > 200_000 else 0)
        t = time.monotonic_ns()
        ov = max(0, (t - target) // 1000)
        T[k], OV[k] = t, ov
        got = False
        for i in range(MAX_DRAIN):
            try:
                data, src = s.recvfrom(2048)
            except BlockingIOError:
                break
            except OSError:
                c["recv_errors"] += 1
                break
            if i == MAX_DRAIN - 1:
                c["drain_limited"] += 1
            if src != dst:
                c["foreign_rx"] += 1
                continue
            if len(data) != wire.STATE_SIZE:
                c["bad_size"] += 1
                continue
            try:
                st = wire.decode_state(data)
            except wire.WireError:
                c["bad_magic"] += 1
                continue
            c["states_rx"] += 1
            if last is None or st.sim_step >= last.sim_step:
                last, got = st, True
        if not got and last is not None:
            c["missed_state_total"] += 1
        NEW[k] = got
        if got and not filt.initialised:
            if lib.saros_filter_init(ctypes.byref(filt), F6(*last.q), lim) == CLAMP_OK:
                c["init_cycle"] = k
        mst = c["missed_state_total"]
        if not filt.initialised:
            s.sendto(wire.encode_command(wire.Command(k, 0, t, min(ov, 2**32 - 1), mst, wire.CM_HELLO, (0.0,) * 6)), dst)
            c["hello_sent"] += 1
        else:
            out = F6()
            arc = lib.saros_filter_apply(ctypes.byref(filt), F6(*last.target), lim, out)
            if arc not in (CLAMP_OK, CLAMP_REJECTED):
                raise SystemExit("py-ctrl: filter error %d" % arc)
            cmd = tuple(out)
            try:
                s.sendto(wire.encode_command(wire.Command(k, last.sim_step, t, min(ov, 2**32 - 1), mst, 0, cmd)), dst)
            except OSError:
                c["send_errors"] += 1
            c["actions_sent"] += 1
            ECHO[k] = last.sim_step
            if ring is not None:  # publish: fill + push + notify, never waits
                p0 = time.monotonic_ns()
                r = rec[0]
                r["magic"], r["version"] = 0x43455253, 1
                r["cycle"], r["echo_sim_step"], r["t_cycle_ns"] = k, last.sim_step, t
                r["obs_sim_time_ns"] = last.sim_time_ns
                r["obs_q"], r["obs_qd"], r["obs_target"] = last.q, last.qd, last.target
                r["obs_episode_id"], r["obs_flags"] = last.episode_id, last.flags
                r["action"] = out
                r["loop_overrun_us"], r["missed_state_total"] = min(ov, 2**32 - 1), mst
                r["filter_rc"] = 1 if arc == CLAMP_REJECTED else 0
                if r["echo_sim_step"] != last.sim_step:  # pairing guard (as saros_rec_fill)
                    c["rec_pair_errors"] += 1
                    shm.u64("pair_errors", c["rec_pair_errors"])
                elif ring.saros_ring_push(shm.ptr, rp) == py_ring.RING_OK:
                    c["rec_pushed"] += 1
                    try:
                        nsock.sendto(b"\x02", a.rec_sock)
                        c["notify_ok"] += 1
                        shm.u64("notify_ok", c["notify_ok"])
                    except OSError as e:
                        if not c["notify_fail"]:
                            first_notify_errno = e.errno or -1
                        c["notify_fail"] += 1
                        shm.u64("notify_fail", c["notify_fail"])
                else:
                    c["rec_dropped_full"] += 1
                PUB[k] = time.monotonic_ns() - p0
        c["cycles"] += 1
    cpu1 = os.times()
    wall = (time.monotonic_ns() - t0) / 1e9
    s.sendto(wire.encode_command(wire.Command(n, 0, time.monotonic_ns(), 0, c["missed_state_total"], wire.CM_SHUTDOWN,
                                              (0.0,) * 6)), dst)
    c["shutdown_sent"] = 1
    if ring is not None:
        shm.u64("final_actions", c["actions_sent"])
        shm.u32("producer_done", 1)
        try:
            nsock.sendto(b"\x01", a.rec_sock)
        except OSError:
            pass
    # after the loop: per-cycle data to CSV
    with open(a.cycles_out + "_cycles.csv", "x") as f:
        f.write("cycle,t_cycle_ns,loop_overrun_us,new_state,echo_sim_step,publish_ns\n")
        for k in range(n):
            f.write("%d,%d,%d,%d,%d,%d\n" % (k, T[k], OV[k], NEW[k], ECHO[k], PUB[k]))
    d = np.diff(T) / 1e6
    pub = PUB[PUB >= 0]
    print("saros-ctrl summary: stop=duration host=%s port=%d rate_hz=%d duration_s=%d prio=nice%d (py-ctrl Linux baseline)"
          % (a.host, a.port, a.rate, a.duration, os.nice(0)))
    print("  cycles=%d actions_sent=%d hello_sent=%d shutdown_sent=1 init_cycle=%d init_rejected=0" % (
        c["cycles"], c["actions_sent"], c["hello_sent"], c["init_cycle"]))
    print("  states_rx=%d bad_size=%d bad_magic=%d foreign_rx=%d recv_errors=%d drain_limited=%d missed_state_total=%d" % (
        c["states_rx"], c["bad_size"], c["bad_magic"], c["foreign_rx"], c["recv_errors"], c["drain_limited"],
        c["missed_state_total"]))
    print("  filter_rejected=%d nonfinite_blocked=0 send_errors=%d wrong_pulse=0" % (filt.rejected_total, c["send_errors"]))
    print("  timing [host CLOCK_MONOTONIC, Linux/Python on WSL2]: period_ms min=%.3f mean=%.4f max=%.3f; "
          "overrun_max_us=%d" % (d.min(), d.mean(), d.max(), OV.max()))
    print("  cpu: user_s=%.3f sys_s=%.3f wall_s=%.3f" % (cpu1.user - cpu0.user, cpu1.system - cpu0.system, wall))
    if ring is not None:
        print("  recorder: shm=%s rec_pushed=%d rec_dropped_full=%d rec_pair_errors=%d notify_ok=%d notify_fail=%d "
              "first_notify_errno=%d" % (a.rec_name, c["rec_pushed"], c["rec_dropped_full"], c["rec_pair_errors"],
                                         c["notify_ok"], c["notify_fail"], first_notify_errno))
        print("  publish cost [host CLOCK_MONOTONIC; fill+push+notify]: n=%d mean_us=%.2f max_us=%.2f" % (
            len(pub), pub.mean() / 1e3, pub.max() / 1e3))
        shm.close()
    print("saros-ctrl exit=0", flush=True)


if __name__ == "__main__":
    main()
