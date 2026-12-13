#!/usr/bin/env python3
# Passive probe: connect to the test VM serial socket, send one CR, read for 8 s. Does not run any guest command.
import socket, time
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect("/home/agnib/logs/qnx_serial_test.sock")
s.sendall(b"\r")
buf = b""
end = time.time() + 8
while time.time() < end:
    s.settimeout(0.5)
    try:
        d = s.recv(65536)
    except socket.timeout:
        continue
    if not d:
        break
    buf += d
print("bytes received:", len(buf))
print(repr(buf[-300:]))
