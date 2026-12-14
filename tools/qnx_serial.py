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


B64_LINE = re.compile(r"^[A-Za-z0-9+/]+={0,2}$")


def cmd_get(a):
    """v0.2: download a guest file: guest SHA-256 (openssl), base64 over the console, decode, compare hashes."""
    with open(a.log, "x") as log:
        log.write("# get %s -> %s\n" % (a.remote, a.local))
        c = Console(a.sock, log)
        out = c.run("openssl dgst -sha256 '%s'" % a.remote, timeout=60)
        m = re.search(r"= ([0-9a-f]{64})", out)
        want = m.group(1) if m else None
        t0 = time.time()
        out = c.run("base64 '%s'" % a.remote, timeout=a.timeout, quiet_log=True)
        dt = time.time() - t0
        timed_out = "[TIMEOUT" in out
        lines = [ln.strip() for ln in out.split("\n")]
        b64 = [ln for ln in lines if B64_LINE.match(ln) and not ln.startswith("MKRD")]
        try:
            data = base64.b64decode("".join(b64), validate=True)
        except Exception as e:  # noqa: BLE001
            data = b""
            log.write("# base64 decode error: %s\n" % e)
        got = hashlib.sha256(data).hexdigest()
        ok = want is not None and got == want and not timed_out
        with open(a.local, "xb") as f:
            f.write(data)
        log.write("# base64 lines %d, bytes %d, transfer %.1f s, timeout %s\n# guest sha256 %s\n# host  sha256 %s\n"
                  "# RESULT %s\n" % (len(b64), len(data), dt, timed_out, want, got, "MATCH" if ok else "MISMATCH"))
    print("get %s: %d bytes in %.1f s; guest %s host %s -> %s" % (a.remote, len(data), dt, want, got,
                                                                  "MATCH" if ok else "MISMATCH"))
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get")
    g.add_argument("--sock", required=True)
    g.add_argument("--log", required=True)
    g.add_argument("--timeout", type=int, default=900)
    g.add_argument("remote")
    g.add_argument("local")
    r = sub.add_parser("run")
    r.add_argument("--sock", required=True)
    r.add_argument("--log", required=True)
    p = sub.add_parser("put")
    p.add_argument("--sock", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("local")
    p.add_argument("remote")
    a = ap.parse_args()
    {"run": cmd_run, "put": cmd_put, "get": cmd_get}[a.cmd](a)


if __name__ == "__main__":
    main()
