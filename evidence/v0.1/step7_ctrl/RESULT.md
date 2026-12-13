# SAROS v0.1 step 7: saros-ctrl (QNX controller) implementation and build

**Result: built cleanly (run2); all regressions pass. Not deployed, not executed (step 8).** 13 Dec 2026, ~15:20–15:30 IST.
Labels: [T] executed on the host, [V] verified in SDP headers / the image, [I] inference, not yet tested.

## Implementation: `qnx/ctrl/saros_ctrl.c`
Uses only the QNX APIs verified in step 2 (`evidence/v0.1/api_verification.md`) and links the shared code unchanged: `common/saros_wire.c` (SRST/SRCM encode/decode) and `common/saros_clamp.c` (filter + clamp). No wire or filter logic is duplicated.

| Function | How |
|---|---|
| Fixed rate | `timer_create(CLOCK_MONOTONIC)` + `SIGEV_PULSE_INIT` → private channel; `MsgReceivePulse` per cycle; default 100 Hz (`-r`, 1–1000) |
| Priority | `pthread_setschedparam(SCHED_FIFO, 50)` (`-P`), read back with `pthread_getschedparam`; exits 1 if not FIFO/50 |
| UDP | `socket(AF_INET, SOCK_DGRAM)`, `O_NONBLOCK`, `recvfrom(MSG_DONTWAIT)`, `sendto`; host `10.0.2.2:50000` by default (`-H`, `-p`, `inet_pton`-validated) |
| State reception | Drains up to 64 datagrams per cycle; accepts only from the configured host:port; `saros_state_decode` (size, magic); keeps the newest by `sim_step`; counts bad_size, bad_magic, foreign_rx, recv_errors |
| Missing state | Reuses the last state, `missed_state_total`++ |
| HELLO | Sent while no valid state has been received, or while initial states are non-finite |
| Initialisation | `saros_filter_init(q)` on each newly received state until one is all-finite (hold = clamped q); non-finite → `init_rejected`++, keep sending HELLO |
| Target validation + clamp | `saros_filter_apply(target)`: any NaN/±Inf → whole vector rejected, last valid command held, counter++ |
| Never non-finite | `send_cmd` refuses to send an action with any non-finite value (`nonfinite_blocked`), in addition to the filter guarantee |
| Command | SRCM {cycle, echo_sim_step, t_cycle_ns, loop_overrun_us (vs. t0 + k·period), missed_state_total, cmd} |
| SHUTDOWN | On duration end or SIGINT/SIGTERM: SRCM with SHUTDOWN flag, no action |
| Errors | Usage → exit 2; setup failures (sigaction, scheduling, socket, fcntl, ChannelCreate, ConnectAttach, timer_create, timer_settime) → message + cleanup + exit 1; `MsgReceivePulse` error or filter error → stop, SHUTDOWN, summary, exit 1; send errors counted |
| Exit summary | Counters above + filter_rejected + timing (period min/mean/max, overrun max, overruns ≥ 1 ms, late ≥ 1 period), labelled "QEMU TCG emulation" |

Unchanged: packet formats (SRST 100 B, SRCM 64 B), joint limits, actuator gains, tracking tolerance.

## Build [T]
| Run | Command | Result |
|---|---|---|
| run1 | `qcc -Vgcc_ntox86_64 -std=gnu11 -O2 -Wall -Wextra -Werror -o build/qnx/saros-ctrl ctrl/saros_ctrl.c common/saros_wire.c common/saros_clamp.c -lsocket` | **Link failed**: `undefined reference to '__isfinitef'` (5×, in saros_clamp.c) |
| run2 | same + `-lm` | **exit 0, no warnings** |

Cause [V] (`run1/07_isfinite_investigation.txt`): QNX `math.h` line 76 defines `isfinite(x)` via `__isfinitef`, which is exported by `libm.so.3` (not libc). Host gcc inlines it, so the host builds never needed `-lm`, and step 5's QNX check only compiled (`-c`), never linked. `libm.so.3` is in the guest IFS. Fix: link `-lm` (Makefile comment added); shared code unchanged.

## Binary [T][V] (`run2/02_binary.txt`, `run2/03_libs_in_image.txt`)
- `build/qnx/saros-ctrl`: ELF 64-bit LSB PIE, x86-64, 23,744 bytes, SHA-256 `e34267b91ce4cf6550602a109e7b27ae63d189cfcf02ee025f06ed40c1bf1e8b` (identical after a clean rebuild).
- Program interpreter: `/usr/lib/ldqnx-64.so.2` (the same interpreter as the v0.0 Hello World, which ran in the guest).
- NEEDED: `libsocket.so.4`, `libm.so.3`, `libc.so.6`, `libgcc_s.so.1`. All present in the pristine guest IFS (`dumpifs`, read-only; pristine hashes OK before and after): `proc/boot/libsocket.so.4`, `libm.so.3`, `libc.so.6`, `libgcc_s.so.1`, `ldqnx-64.so.2`.
- Imports: ChannelCreate, ChannelDestroy, ConnectAttach, ConnectDetach, MsgReceivePulse, timer_create/settime/delete, clock_gettime, pthread_get/setschedparam, socket, recvfrom, sendto, inet_pton, fcntl, sigaction, __isfinitef + standard libc. Forbidden APIs (epoll, timerfd, signalfd, sched_setaffinity, ClockPeriod): **none**.
- Shared code linked once: `saros_state_encode/decode`, `saros_cmd_encode/decode`, `saros_filter_init/apply`, `saros_clamp`, `saros_vec_finite`, `saros_limits_valid` each appear once.

## Regression [T] (run2)
C `test_wire` 2502/2502, `test_clamp` 161/161; qcc wire + clamp + ctrl OK; pytest **34/34** (U1–U6); host-only I1 (fake_ctrl + sim_server + verify_run v2) **PASS** (`evidence/v0.1/step6_i1/after_step7_run2/`).

## Not yet tested (step 8)
- saros-ctrl has not run anywhere. All behaviour above is implemented, not yet observed.
- [I] The foreign-source filter assumes the simulator's replies reach the guest with source `10.0.2.2:50000` (QEMU user-mode NAT). The UDP gate did not check the reply's source address. If this assumption is wrong, every state would be counted as foreign and saros-ctrl would keep sending HELLO; step 8 will show this immediately in the summary (`foreign_rx`).
- The non-finite rejection path inside saros-ctrl is exercised only through the shared filter's tests (U4, C test_clamp), not yet end-to-end.
