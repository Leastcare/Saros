"""SAROS v0.4 Linux/Python baseline RECORDER (counterpart of qnx/rec/saros_rec.c; benchmark use).

Same semantics as saros-rec: creates the shared-memory ring (O_CREAT|O_EXCL, same C ring code via py_ring), a
notification endpoint (Unix datagram socket = Linux stand-in for the QNX pulse channel), a periodic wake-up
(select timeout = poll_ms, stand-in for the timer pulse); drains the ring, checks magic/CRC/sequence, writes the SAME
file format (header, 168-byte records, trailer with counters + whole-file CRC-32), fsyncs, prints the SAME summary
keys. Runs at a lower priority than the controller via nice (+10 default): real-time priorities need root on this
WSL2 host (ulimit -r = 0), so SCHED_FIFO is not available to the Linux baseline.
Usage: python -m saros.py_rec --name saros_py_X --sock /tmp/x.sock --out rec.bin [--cap 1024] [--nice 10]
"""
import argparse
import ctypes
import os
import select
import socket
import struct
import time
import zlib

from . import py_ring
from .recfile import HDR, REC_MAGIC, TRL, TRL_FIELDS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--sock", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cap", type=int, default=1024)
    ap.add_argument("--poll-ms", type=int, default=20)
    ap.add_argument("--wait-s", type=float, default=120)
    ap.add_argument("--idle-s", type=float, default=10)
    ap.add_argument("--nice", type=int, default=10)
    a = ap.parse_args()
    if a.nice:
        os.nice(a.nice)
    L = py_ring.lib()
    nbytes = L.saros_ring_bytes(a.cap)
    if nbytes == 0:
        raise SystemExit("capacity must be a power of two")
    f = open(a.out, "xb", buffering=1 << 16)
    shm = py_ring.Shm(a.name, nbytes, create=True)
    if L.saros_ring_init(shm.ptr, nbytes, a.cap) != 0:
        raise SystemExit("ring init failed")
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    s.bind(a.sock)
    s.setblocking(False)
    crc = 0

    def w(b):
        nonlocal crc
        f.write(b)
        crc = zlib.crc32(b, crc)

    t_start = time.monotonic_ns()
    w(HDR.pack(b"SRRF", 1, 168, a.cap, 0, a.poll_ms, t_start, b"\0" * 32))
    L.saros_ring_set_ready(shm.ptr, os.getpid(), -1, a.nice)
    print("py-rec: ready shm=%s bytes=%d capacity=%d pid=%d nice=%d poll_ms=%d out=%s" % (
        shm.path, nbytes, a.cap, os.getpid(), os.nice(0), a.poll_ms, a.out), flush=True)
    rec = py_ring.new_record()
    rp = rec.ctypes.data
    written = bad = gaps = order = expected = 0
    pulses_notify = pulses_timer = max_batch = 0
    last_act = t_start
    last_att = 0
    why = "signal"
    try:
        while True:
            r, _, _ = select.select([s], [], [], a.poll_ms / 1000.0)
            if r:
                while True:
                    try:
                        s.recv(64)
                        pulses_notify += 1
                    except BlockingIOError:
                        break
            else:
                pulses_timer += 1
            done = shm.u32("producer_done")  # read BEFORE draining (same rule as saros-rec)
            batch = 0
            while True:
                rc = L.saros_ring_pop(shm.ptr, rp)
                if rc == py_ring.RING_EMPTY:
                    break
                batch += 1
                if rc == py_ring.RING_BADREC:
                    bad += 1
                    continue
                sq = int(rec["seq"][0])
                if sq < expected:
                    order += 1
                else:
                    gaps += sq - expected
                    expected = sq + 1
                w(rec.tobytes())
                written += 1
            max_batch = max(max_batch, batch)
            t = time.monotonic_ns()
            att = shm.u64("attempts")
            if att != last_att or batch:
                last_att, last_act = att, t
            if done:
                why = "producer_done"
                break
            attached = shm.u32("producer_attached")
            if not attached and t - t_start > a.wait_s * 1e9:
                why = "no_producer"
                break
            if attached and t - last_act > a.idle_s * 1e9:
                why = "producer_idle"
                break
    except KeyboardInterrupt:
        why = "signal"
    attempts = shm.u64("attempts")
    if attempts > expected:
        gaps += attempts - expected
    tr = dict(records_written=written, bad_records=bad, seq_gaps=gaps, order_errors=order, attempts=attempts,
              dropped_full=shm.u64("dropped_full"), notify_ok=shm.u64("notify_ok"), notify_fail=shm.u64("notify_fail"),
              pair_errors=shm.u64("pair_errors"), final_actions=shm.u64("final_actions"), pulses_notify=pulses_notify,
              pulses_timer=pulses_timer, max_batch=max_batch, write_errors=0)
    done = shm.u32("producer_done")
    body = TRL.pack(b"SRRT", 1, *[tr[k] for k in TRL_FIELDS], done, 0)[:-4]
    w(body)
    f.write(struct.pack("<I", crc))
    f.flush()
    os.fsync(f.fileno())
    f.close()
    ok = (bad == 0 and order == 0 and gaps == tr["dropped_full"] and written + tr["dropped_full"] == attempts
          and done == 1 and attempts + tr["pair_errors"] == tr["final_actions"])
    cpu = os.times()
    print("saros-rec summary: stop=%s out=%s (py-rec Linux baseline)" % (why, a.out))
    print("  rec_written=%d rec_bad=%d rec_seq_gaps=%d rec_order_errors=%d rec_attempts=%d rec_dropped_full=%d "
          "rec_pair_errors=%d ctrl_final_actions=%d producer_done=%d" % (written, bad, gaps, order, attempts,
                                                                         tr["dropped_full"], tr["pair_errors"],
                                                                         tr["final_actions"], done))
    print("  notify_ok=%d notify_fail=%d pulses_notify_rx=%d pulses_timer_rx=%d max_batch=%d write_errors=0 fsync_ok=1 "
          "file_crc32=%08x file_bytes=%d" % (tr["notify_ok"], tr["notify_fail"], pulses_notify, pulses_timer, max_batch,
                                             crc, HDR.size + written * 168 + TRL.size))
    print("  rec_cpu: user_s=%.3f sys_s=%.3f wall_s=%.3f nice=%d" % (cpu.user, cpu.system,
                                                                     (time.monotonic_ns() - t_start) / 1e9, os.nice(0)))
    print("  integrity=%s" % ("PASS" if ok else "FAIL"), flush=True)
    s.close()
    os.unlink(a.sock)
    shm.close(unlink=True)
    raise SystemExit(0 if ok else 4)


if __name__ == "__main__":
    main()
