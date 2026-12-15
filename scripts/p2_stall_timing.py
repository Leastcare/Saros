#!/usr/bin/env python3
"""Phase 2 analysis (read-only): where did the controller's long periods occur, relative to the dropped records?
Uses the simulator's SRCM log (every cycle) and the recorder file's sequence gaps. Timing = QEMU TCG emulation.
Usage: p2_stall_timing.py <run evidence dir> <rec file name>"""
import csv
import struct
import sys

d, recname = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(d + "/sim_cmd.csv", newline="")))
t = [int(r["t_cycle_ns"]) for r in rows]
cyc = [int(r["cycle"]) for r in rows]
t0 = t[0]
data = open(d + "/" + recname, "rb").read()
n = (len(data) - 64 - 128) // 168
rec_cycles = set()
for i in range(n):
    rec_cycles.add(struct.unpack_from("<Q", data, 64 + i * 168 + 16)[0])
dropped = [c for c in cyc if c not in rec_cycles]
print("records %d, sim-applied cycles %d, dropped cycles %d" % (n, len(cyc), len(dropped)))
if dropped:
    i0, i1 = cyc.index(dropped[0]), cyc.index(dropped[-1])
    print("dropped cycles %d..%d, contiguous=%s, controller time %.3f..%.3f s after first action" % (
        dropped[0], dropped[-1], dropped[-1] - dropped[0] + 1 == len(dropped), (t[i0] - t0) / 1e9, (t[i1] - t0) / 1e9))
print("periods > 20 ms (cycle, time after first action, period):")
for i in range(1, len(t)):
    p = (t[i] - t[i - 1]) / 1e6
    if p > 20:
        print("  cycle %d at %.3f s: %.3f ms" % (cyc[i], (t[i] - t0) / 1e9, p))
