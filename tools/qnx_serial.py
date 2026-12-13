#!/usr/bin/env python3
"""SAROS serial-console driver for the QNX guest (QEMU serial on a host-local Unix socket).

SSH to the guest does not work (see README), so all guest interaction goes through this tool.
Generalised from the v0.0 helper (evidence/v0.0/serial_run/qnx_console.py).

  qnx_serial.py run  --sock S --log L  < commands.txt      one shell command per line; '@N cmd' sets an N-second timeout
  qnx_serial.py put  --sock S --log L  LOCAL REMOTE         base64 upload, then verify SHA-256 in the guest (openssl)

Each command is followed by an echoed marker so completion is detected reliably. Logs are opened in
exclusive-create mode: an existing log is never overwritten.
"""
import argparse
import base64
import hashlib
import re
import socket
import sys
import time


class Console:
    def __init__(self, sock_path, log):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(sock_path)
        self.log = log
        self.n = 0
        self.s.sendall(b"\r")
        self._drain(0.8, 5.0)

    def _drain(self, quiet, maxwait):
        buf, end, last = b"", time.time() + maxwait, time.time()
        while time.time() < end:
            self.s.settimeout(0.2)
            try:
                d = self.s.recv(65536)
            except socket.timeout:
                d = b""
            if d:
                buf += d
                last = time.time()
            elif time.time() - last > quiet:
                break
        return buf

    def run(self, cmd, timeout=20, quiet_log=False):
        self.n += 1
        marker = "MKRD_%d" % self.n
        self.s.sendall((cmd + '; echo MK""RD_%d\r' % self.n).encode())
        buf, end = b"", time.time() + timeout
        pat = re.compile(rb"(^|[\r\n])" + marker.encode())
        while time.time() < end:
            self.s.settimeout(0.5)
            try:
                d = self.s.recv(65536)
            except socket.timeout:
                d = b""
            if d:
                buf += d
            if pat.search(buf):
                break
        else:
            buf += b"\n[TIMEOUT waiting for marker]\n"
        out = buf.decode("utf-8", "replace").replace("\r", "")
        if not quiet_log:
            self.log.write("\n### [%d] %s\n%s\n" % (self.n, cmd, out))
            self.log.flush()
        return out


def cmd_run(a):
    with open(a.log, "x") as log:
        c = Console(a.sock, log)
        for line in sys.stdin:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            tmo = 20
            if line.startswith("@"):
                t, line = line[1:].split(" ", 1)
                tmo = int(t)
            out = c.run(line, tmo)
            print("### [%d] %s\n%s" % (c.n, line, out))


def cmd_put(a):
    data = open(a.local, "rb").read()
    want = hashlib.sha256(data).hexdigest()
    b64 = base64.encodebytes(data).decode().splitlines()  # 76-char lines, charset safe in single quotes
    tmp = a.remote + ".b64"
    with open(a.log, "x") as log:
        log.write("# put %s -> %s, %d bytes, sha256 %s, %d base64 lines\n" % (a.local, a.remote, len(data), want, len(b64)))
        c = Console(a.sock, log)
        c.run("rm -f '%s' '%s'; : > '%s'" % (tmp, a.remote, tmp))
        timeouts = 0
        for i, line in enumerate(b64):
            out = c.run("echo '%s' >> '%s'" % (line, tmp), quiet_log=True)
            if "[TIMEOUT" in out:
                timeouts += 1
            if i % 100 == 0:
                print("  sent %d/%d lines" % (i, len(b64)), flush=True)
        log.write("# upload lines sent: %d, console timeouts: %d\n" % (len(b64), timeouts))
        c.run("base64 -d '%s' > '%s'; echo decode_rc=$?; rm -f '%s'" % (tmp, a.remote, tmp))
        c.run("chmod 755 '%s'; ls -l '%s'" % (a.remote, a.remote))
        out = c.run("openssl dgst -sha256 '%s'" % a.remote, timeout=30)
        got = re.search(r"= ([0-9a-f]{64})", out)
        ok = bool(got) and got.group(1) == want and timeouts == 0
        log.write("# host sha256  %s\n# guest sha256 %s\n# RESULT %s\n" % (want, got.group(1) if got else "?", "MATCH" if ok else "MISMATCH"))
    print("put %s: host %s guest %s -> %s" % (a.remote, want, got.group(1) if got else "?", "MATCH" if ok else "MISMATCH"))
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--sock", required=True)
    r.add_argument("--log", required=True)
    p = sub.add_parser("put")
    p.add_argument("--sock", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("local")
    p.add_argument("remote")
    a = ap.parse_args()
    cmd_run(a) if a.cmd == "run" else cmd_put(a)


if __name__ == "__main__":
    main()
