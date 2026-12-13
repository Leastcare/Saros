# SAROS v0.1 step 3: guest → host UDP go/no-go gate (R5)

**Result: PASS.** 13 Dec 2026, ~13:10 IST. Labels: [T] observed.

## Setup [T]
- VM: `~/qnxvm_v01`, fresh copy of `~/qnxvm_pristine` (hashes verified before copy and after the run). No image rebuild, no SSH or CPU-flag change.
- QEMU 8.2.2, TCG, `--cpu max`, 2 vCPU, 1 GB, `-netdev user` (same as v0.0). Exact command: `qemu_command_v01a.txt`.
- Guest access: serial console only. Probe binaries uploaded with `tools/qnx_serial.py put`; guest SHA-256 matched host for both (`put_*_v01a.log`).
- Host: `tools/udp_echo.py` bound to **127.0.0.1:50001 only** (confirmed with `ss -lunp` before the test).
- Guest: `udp_probe 10.0.2.2 50001 100 500` (100 numbered 32-byte datagrams, 500 ms timeout each).

## Results [T]
| Run | Echo server | Result | Log |
|---|---|---|---|
| Run 1 | **Not running** (the IDE refused to start it as a background server; `ss -lun` showed no 50001 listener) | 0/100 echoed. **Invalid test, not a network result** | `guest_probes_v01a_INVALID_no_echo_server.log` |
| Run 2, negative control | No server on 50009 | 0/5 echoed, exit 3 (probe correctly reports failure) | `guest_probes_v01a_run2.log` [1] |
| **Run 2, gate** | Running on 127.0.0.1:50001 | **sent 100, echoed_ok 100, timeouts 0, mismatched 0, foreign 0, send_errors 0, exit 0** | `guest_probes_v01a_run2.log` [2] |

Host echo log (`udp_echo_v01a_run2.csv`): 100 datagrams, seq 0–99 in order, all `magic_ok=1`, source **127.0.0.1:41625**. QEMU user networking delivers guest traffic for 10.0.2.2 to the host loopback, and the replies reached the guest. No `hostfwd` rule was needed for UDP.

Round-trip time [QEMU TCG emulation, guest CLOCK_MONOTONIC]: min 0.618 ms, mean 2.157 ms, max 3.287 ms. Not a real-time measurement.

## Not changed
Networking configuration is exactly as in v0.0 (no bridge, no 0.0.0.0 bind, no new forwards). Run 2 repeated the same test with the server actually running; it is not an alternative configuration.
