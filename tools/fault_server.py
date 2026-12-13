#!/usr/bin/env python3
"""SAROS fault-injection server for saros-ctrl error-path tests (I7). Host-only test tool.

Binds 127.0.0.1:<port> only. Replies to every SRCM with a deliberately faulty state:
  --mode badmagic   every reply has wrong magic ("XRST"); every 3rd reply also has the wrong size (99 bytes)
  --mode nonfinite  valid SRST (finite q), but target has NaN / +Inf / -Inf in rotating joints on every 10th step
For every received SRCM it logs flags, cycle, echo and cmd, and counts any non-finite action (must stay 0).
Usage: fault_server.py --mode badmagic --duration 20 --out runs/x/fault
"""
import argparse
import csv
import json
import math
import os
import socket
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))
from saros import wire  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=50000)
    ap.add_argument("--mode", choices=["badmagic", "nonfinite"], required=True)
    ap.add_argument("--duration", type=float, default=20.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", a.port))
    s.settimeout(0.2)
    c = dict(mode=a.mode, rx=0, hello=0, actions=0, shutdown=0, nonfinite_actions=0, bad_rx=0,
             replies_bad_magic=0, replies_bad_size=0, replies_valid=0, replies_with_nonfinite_target=0, sources=[])
    step = 0
    end = time.monotonic() + a.duration
    first = None
    bad_vals = [math.nan, math.inf, -math.inf]
    with open(a.out + "_rx.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["host_rx_ns", "src", "flags", "cycle", "echo_sim_step"] + ["cmd_" + n for n in wire.JOINT_NAMES] + ["cmd_finite"])
        while time.monotonic() < end:
            try:
                data, src = s.recvfrom(2048)
            except socket.timeout:
                continue
            c["rx"] += 1
            if first is None:
                first = src
            if "%s:%d" % src not in c["sources"]:
                c["sources"].append("%s:%d" % src)
            try:
                cmd = wire.decode_command(data)
            except wire.WireError:
                c["bad_rx"] += 1
                continue
            fin = all(math.isfinite(x) for x in cmd.cmd)
            w.writerow([time.monotonic_ns(), "%s:%d" % src, cmd.flags, cmd.cycle, cmd.echo_sim_step]
                       + ["%.9g" % x for x in cmd.cmd] + [int(fin)])
            if cmd.flags & wire.CM_SHUTDOWN:
                c["shutdown"] += 1
                break
            if cmd.flags & wire.CM_HELLO:
                c["hello"] += 1
            else:
                c["actions"] += 1
                c["nonfinite_actions"] += not fin
                step += 1
            q = (0.0,) * 6
            tgt = [0.1 * (j + 1) for j in range(6)]
            if a.mode == "nonfinite" and step % 10 == 9:
                tgt[step % 6] = bad_vals[(step // 10) % 3]
                c["replies_with_nonfinite_target"] += 1
            b = wire.encode_state(wire.State(step, step * 10_000_000, q, q, tuple(tgt), 0, 0))
            if a.mode == "badmagic":
                b = b"XRST" + b[4:]
                c["replies_bad_magic"] += 1
                if c["rx"] % 3 == 0:
                    b = b[:99]
                    c["replies_bad_size"] += 1
                    c["replies_bad_magic"] -= 1
            else:
                c["replies_valid"] += 1
            s.sendto(b, src)
    with open(a.out + "_summary.json", "x") as f:
        json.dump(c, f, indent=2)
    print("fault_server: %s" % json.dumps(c), flush=True)


if __name__ == "__main__":
    main()
