#!/usr/bin/env python3
"""Tiny serial-console driver for the QNX guest (Unix socket). Read-mostly diagnostics.
Usage: qnx_console.py OUTFILE  < commands.txt   (one shell command per line)
Each command is followed by an echo marker so we know when it finished.
"""
import socket, sys, time, re

SOCK = "/home/agnib/logs/qnx_serial.sock"


def drain(s, quiet=0.8, maxwait=5.0):
    buf = b""
    end = time.time() + maxwait
    last = time.time()
    while time.time() < end:
        s.settimeout(0.2)
        try:
            d = s.recv(65536)
        except socket.timeout:
            d = b""
        if d:
            buf += d
            last = time.time()
        elif time.time() - last > quiet:
            break
    return buf


def run(s, n, cmd, timeout):
    marker = "MKRD_%d" % n
    s.sendall((cmd + "; echo MK\"\"RD_%d\r" % n).encode())
    buf = b""
    end = time.time() + timeout
    while time.time() < end:
        s.settimeout(0.5)
        try:
            d = s.recv(65536)
        except socket.timeout:
            d = b""
        if d:
            buf += d
        if re.search(rb"(^|[\r\n])" + marker.encode(), buf):
            break
    else:
        buf += b"\n[TIMEOUT waiting for marker]\n"
    return buf.decode("utf-8", "replace").replace("\r", "")


def main():
    out = open(sys.argv[1], "a")
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(SOCK)
    s.sendall(b"\r")
    first = drain(s)
    out.write("### connect, initial bytes: %r\n" % first[-200:].decode("utf-8", "replace"))
    n = 0
    for line in sys.stdin:
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        tmo = 20
        if line.startswith("@"):
            tmo, line = line[1:].split(" ", 1)
            tmo = int(tmo)
        n += 1
        res = run(s, n, line, tmo)
        out.write("\n### [%d] %s\n%s\n" % (n, line, res))
        out.flush()
        print("### [%d] %s\n%s" % (n, line, res))
    out.close()


main()
