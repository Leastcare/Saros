# SAROS v0.1 step 8: saros-ctrl on QNX 8.0 (QEMU) driving the MuJoCo SO-101, error paths, priority

13 Dec 2026, ~15:40–15:51 IST. Labels: [T] executed and observed, [V] verified in installed headers/docs, [I] inference.
All guest timing is **QEMU TCG emulation** (guest CLOCK_MONOTONIC), not a real-time measurement.

## Summary
| Criterion | Result |
|---|---|
| A6 deploy over the serial console, guest SHA-256 = host | **PASS** [T] |
| A7 full run: QNX saros-ctrl vs host MuJoCo SO-101, 100 Hz, 60 s, P1–P6 on all six joints | **PASS** [T] (I5 run2; run1 failed in the test harness) |
| Guest-summary vs simulator cross-check | v1 **FAIL** (wrong expectation in my check), v2 **PASS** on the same data |
| A8 `pidin` shows SCHED_FIFO priority 50 | **NOT MET** [T]: `pidin` shows **10f**. Cause found [V]: defect in saros-ctrl (pulse priority). Not fixed (needs approval) |
| A9 error paths: invalid host/args, simulator unavailable, bad magic/size; plus non-finite targets | **PASS** [T] |

## A6 deploy [T] (`01_deploy/`)
- VM `~/qnxvm_v01` booted with the v0.0 command (TCG, `--cpu max`, no AVX2 flag, user-mode net). Pristine image untouched.
- Upload: stripped `saros-ctrl` (18,344 B, from the step-7 build `e34267b9…`), 322 base64 lines, **host and guest SHA-256 both `c374eb584812ef97375c6937b3f060754d5aefd2ecae8e817f70ced410b27722` (MATCH)**. `saros-ctrl -h` in the guest: usage, exit 2.
- Libraries present in the guest: `/proc/boot/{ldqnx-64.so.2, libc.so.6, libm.so.3, libsocket.so.4, libgcc_s.so.1}`. Observation: `ls /usr/lib/ldqnx-64.so.2` reports "No such file", yet the binary (interpreter `/usr/lib/ldqnx-64.so.2`) runs, as did v0.0's Hello World.

## A7 full run, I5 [T]
**run1 (`i5_run1/`): FAILED, test-harness error, controller never started.** My serial tool appends `; echo <marker>` to each command; a command ending in `&` then `;` is a ksh syntax error (`ksh: syntax error: ';' unexpected`). Simulator received 0 packets; adapter: "no saros-ctrl summary"; verify_run: FileNotFoundError. Fix: launch as `( ( … ) & )`.

**run2 (`i5_run2/`): PASS.** saros-ctrl in QNX → `10.0.2.2:50000` → host `sim_server.py` on `127.0.0.1:50000`.
- Guest summary (verbatim, `guest_console.log`): `stop=duration … cycles=6000 actions_sent=5999 hello_sent=1 shutdown_sent=1 init_cycle=1 init_rejected=0 states_rx=5999 bad_size=0 bad_magic=0 foreign_rx=0 recv_errors=0 drain_limited=0 missed_state_total=0 filter_rejected=0 nonfinite_blocked=0 send_errors=0 wrong_pulse=0`, exit 0.
- **Network source validation: `foreign_rx=0`.** Replies reached the guest from 10.0.2.2:50000 as assumed in step 7. Not changed.
- verify_run (P1–P6), same thresholds as I1: P1 0 bad packets; P2 5999 commands finite and within ctrlrange on all 6 joints; P3 exact pairing (0 echo not a sent state, 0 cmd ≠ paired target, 0 echo decreasing, 0 future echo, 0 cycle gaps, 5999/5999 echo = latest state); P4 29/29 hold windows < 0.05 rad on every joint; P5 movement 100 % on every joint; P6 0 filter rejections.

| Joint | max hold err (rad) | mean (rad) | tracking | movement |
|---|---|---|---|---|
| shoulder_pan | 0.00000 | 0.00000 | PASS | 1.000 PASS |
| shoulder_lift | 0.00057 | 0.00038 | PASS | 1.001 PASS |
| elbow_flex | 0.00048 | 0.00047 | PASS | 1.000 PASS |
| wrist_flex | 0.00013 | 0.00012 | PASS | 1.000 PASS |
| wrist_roll | 0.00001 | 0.00000 | PASS | 1.000 PASS |
| gripper | 0.00000 | 0.00000 | PASS | 1.000 PASS |
Identical to the host-only I1 runs (deterministic lockstep simulation).

**Controller log for verify_run:** saros-ctrl keeps no per-cycle log (v0.2 recorder work). `qnx_run_adapter.py` derives it from the SRCM packets the simulator received; this is labelled in the report, and verify_run's two-sided echo sub-check is therefore **not independent** for this run. The independent guest evidence is saros-ctrl's own exit summary, cross-checked against the simulator:
- Cross-check v1 (`ctrl_crosscheck.md`): **FAIL** on `states_rx (5999) == states_sent (6000)`. My expectation was wrong: the simulator replies to the controller's last action after the controller's final cycle, so that state is never received. Host-only I1 shows the same 5999/6000, and the I7 fault-server runs show the same off-by-one (499 of 500, 99 of 100). v1 also showed `overruns_ge_1ms=None` (my key regex excluded digits).
- Cross-check v2 (`ctrl_v2_crosscheck.md`, same data, hashes checked before/after): expectation `states_sent − 1 ≤ states_rx ≤ states_sent`, regex fixed: **PASS**, all 10 checks.

Timing, report only [QEMU TCG emulation, guest CLOCK_MONOTONIC]: period min 6.384 / mean 10.0105 / max 54.616 ms (stdev 0.640 from SRCM timestamps); overrun max 67.7 ms; overruns ≥ 1 ms 1941; late ≥ 1 period 1933. Interpretation [I]: 6000 pulses over ~60.06 s means the loop fell about 6 periods behind its ideal schedule once (merged/late timer pulses) and stayed behind, so "overrun" (lateness vs t0 + k·period) stays high afterwards. **These cycles ran at priority 10, not 50** (next section).

## A8 priority, I6 [T][V] (`i5_run2/guest_console.log`, `i6_priority_docs.txt`)
- `pidin` 5 s into the run: `733186 1 a/home/root/saros/saros-ctrl 10f RECEIVE`. FIFO, but **priority 10**, not 50.
- saros-ctrl's own start-up check passed (it set SCHED_FIFO 50 and read it back as 50; otherwise it exits 1).
- Cause [V], from the installed SDP 8.0 header `sys/siginfo.h` lines 272–275: *"for SIGEV_PULSE set the receiving thread's priority to the priority at which the process was created"* (`SIGEV_PULSE_PRIO_INHERIT`). saros-ctrl was started from ksh at priority 10, its timer pulse uses `SIGEV_PULSE_PRIO_INHERIT`, and its channel does not set `_NTO_CHF_FIXED_PRIORITY`. The ChannelCreate doc: "By default, when a message is received from a channel, the thread priority of the receiver is set to match that of the thread that sent the message"; `_NTO_CHF_FIXED_PRIORITY` suppresses this. MsgReceivePulse doc: "The thread's effective priority might change." So after the first pulse the controller ran at 10.
- This is a **defect in my step-7 code**. The step-2 `api_probe` only read the priority before any pulse arrived, so it did not catch it.
- **Not fixed** (needs approval). Proposed fix: deliver the timer pulse at the configured priority (`SIGEV_PULSE_INIT(&ev, coid, cfg.prio, …)` instead of `SIGEV_PULSE_PRIO_INHERIT`), and/or create the channel with `_NTO_CHF_FIXED_PRIORITY`; plus a run-time check that reads the thread priority after the first pulse and reports it in the summary. Re-run I5 and `pidin` afterwards.

## A9 error paths, I7 (`i7_run1/`) [T]
| Case | Observed | Expected | Result |
|---|---|---|---|
| `-H 999.1.1.1`, `-H notanip` | "invalid IPv4 host address", exit 2 | exit 2 | PASS |
| `-p 0`, `-r 0`, extra argument | usage, exit 2 | exit 2 | PASS |
| Simulator unavailable (nothing on 127.0.0.1:50000), 5 s | 500 cycles, 500 HELLO, **0 actions**, init_cycle −1, states_rx 0, recv_errors 0, exit 0 | HELLO only, never acts | PASS |
| Bad magic / bad size replies only (fault server: 334 wrong magic, 166 wrong size), 5 s | bad_magic 333, bad_size 166, **0 actions**, never initialised, exit 0; server received 500 HELLO | rejected, never acts | PASS |
| (additional) valid states, 100 of 1000 targets with NaN/+Inf/−Inf, 10 s | filter_rejected 99, nonfinite_blocked 0; **server received 999 actions, 0 non-finite** | whole-vector rejection, hold, never send non-finite | PASS |

## Unchanged
Packet formats, joint limits, actuator gains, tracking tolerance, network source validation, pristine image, SSH config, CPU flags, all earlier evidence (integrity check `../integrity_check_after_step8.txt`). VM stopped after sync.
