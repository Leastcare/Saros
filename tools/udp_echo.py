#!/usr/bin/env python3
"""SAROS v0.1 step 3 (R5): host-side UDP echo server for the guest probe.

Binds 127.0.0.1 only (QEMU user networking forwards guest traffic for 10.0.2.2 to host loopback).
Echoes every datagram unchanged and logs: host monotonic time, source address, length, probe seq.
Exits after --duration seconds. Usage: tools_udp_echo.py --port 50001 --duration 600 --log FILE
"""
import argparse
import socket
import struct
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50001)
    ap.add_argument("--duration", type=float, default=600.0)
    ap.add_argument("--log", required=True)
    a = ap.parse_args()

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((a.bind, a.port))
    s.settimeout(0.5)
    end = time.monotonic() + a.duration
    n = 0
    with open(a.log, "x", buffering=1) as log:
        log.write("# udp echo server bound %s:%d, duration %.0fs\n" % (a.bind, a.port, a.duration))
        log.write("host_mono_s,src_ip,src_port,len,magic_ok,seq\n")
        while time.monotonic() < end:
            try:
                data, src = s.recvfrom(2048)
            except socket.timeout:
                continue
            s.sendto(data, src)
            n += 1
            magic_ok, seq = 0, -1
            if len(data) >= 8:
                magic, seq = struct.unpack_from("<II", data, 0)
                magic_ok = int(magic == 0x50525253)
            log.write("%.6f,%s,%d,%d,%d,%d\n" % (time.monotonic(), src[0], src[1], len(data), magic_ok, seq))
        log.write("# done, echoed %d datagrams\n" % n)


if __name__ == "__main__":
    main()
