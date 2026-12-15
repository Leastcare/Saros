# SAROS v0.2 evidence index: separate QNX recorder

Branch `phase2-recorder` (from `main` @ `305eae95`). Not committed. Labels: [T] tested on this machine, [V] verified in installed SDP 8.0 headers/docs, [R] run in the QNX 8.0 guest. **All timing is QEMU TCG software emulation** on a WSL2 host. Nothing here is a physical real-time claim.

## What was built

| Component | File | Notes |
|---|---|---|
| SPSC shared-memory ring and 168-byte record | `qnx/common/saros_ring.{h,c}` | C11 `<stdatomic.h>`, 64-bit lock-free atomics (compile-time check). `head` is written only by the producer and `tail` only by the consumer, each on its own cache line, with release/acquire publication. Per-record CRC-32 (zlib-compatible). Every push attempt gets a sequence number; a full ring drops and counts the record, and the producer never waits |
| Recorder process `saros-rec` | `qnx/rec/saros_rec.c` | Separate process at SCHED_FIFO 20; `-P` accepts only 1..49, below the controller's 50. Creates the shm (`O_CREAT\|O_EXCL`) and a public `_NTO_CHF_FIXED_PRIORITY` channel. Woken by the controller's pulses plus a 20 ms timer pulse. Drains the ring, checks magic, CRC and sequence, and writes a file (64 B header, records, 128 B trailer with all counters and a whole-file CRC-32). fsync at the end. Prints `integrity=PASS\|FAIL` |
| Controller hook | `qnx/ctrl/saros_ctrl.c` (`-R /shm`) | Without `-R`, the v0.1 behaviour is unchanged. With `-R`: attach at start-up (shm_open, fstat, mmap, header check, page pre-touch, ConnectAttach; any failure → exit 1 before the loop). Per action after the SRCM send: `saros_rec_fill` (refuses unless `echo_sim_step == state.sim_step`), `saros_ring_push`, `MsgSendPulse` ("nonblocking"; blocking states: none). No file I/O, locks or waits in the loop. At exit: final counters, then `producer_done` (release), then a wake-up pulse |
| Host verifier | `host/saros/verify_rec.py` | Checks R1–R8 of the guest file against the simulator's own logs. Also writes a controller log derived from the **guest** file for `verify_run` |
| Tools | `tools/qnx_serial.py get`, `tools/rec_tamper.py` | `get` downloads a file over the serial console as base64 and compares SHA-256 with the guest's `openssl dgst`. The tamper tool writes negative-control copies |

## Results

| Step | Result | Evidence |
|---|---|---|
| 1. QNX API check [V] | shm_open, ftruncate, mmap MAP_SHARED, ChannelCreate flags, ConnectAttach(pid, chid), MsgSendPulse ("nonblocking", blocking states: none, EAGAIN when out of pulse memory) all found. A public channel needs PROCMGR_AID_PUBLIC_CHANNEL (root has it); cross-UID pulses need PROCMGR_AID_CONNECTION (not needed, same UID). `stdatomic.h` present; qcc compile with `ATOMIC_LLONG_LOCK_FREE == 2` OK | `step1_api/` |
| 2. Build and host tests [T] | qcc `-Wall -Wextra -Werror` clean for saros-ctrl, saros-rec, the TEST-ONLY faultprio build, and the ring/wire/clamp objects. No Linux-only APIs imported; atomics inlined. Host: test_wire 2502/2502, test_clamp 161/161, **test_ring 94/94**, pytest 34/34 | `step2_build/run1/` |
| test_ring coverage [T] | Wraparound (8-slot ring wrapped >100×). Full/overflow (cap 4: 4 kept, 6 dropped and counted, gap = 6). 1e6 pushes on a full ring with no consumer return immediately. Bit flip and bad magic detected. Pairing guard. Two-thread SPSC stress (2e6, 2e6, 3e5 records): 0 CRC/content/order errors, received + dropped == attempts, gaps == dropped | `step2_build/run1/01_host_tests.log` |
| 3. Deploy [T][R] | Stripped `saros-ctrl-v02` `29405aa9…2153` and `saros-rec` `14cdd1cc…69db4`, SHA-256 MATCH. After the unsynced VM stop (run1), `saros-rec` was missing from the guest disk; it was re-uploaded (MATCH) and synced | `step3_deploy/v02a/`, `v02b_reverify/` |
| I8 run1 | **NOT PERFORMED (harness failure):** QEMU did not outlive the deploy call; 0 packets | `step4_integration/run1/NOTE.md` |
| **I8 run2** [R]: recorder + controller vs MuJoCo, 100 Hz, 60 s | `pidin` **ctrl 50f, rec 20f** (×2); ctrl priority checks 6000/6000; recorder 9110 checks at 20, 0 mismatches. 5999 actions → **5999 records, 0 dropped, 0 notify failures, 0 CRC errors, integrity=PASS**. File 1,008,024 B, download SHA-256 MATCH. **verify_rec R1–R8 PASS**: every action bit-exact vs the simulator's applied command, every observation equal to the state the simulator sent (target bit-exact; q/qd ≤ 1 float32 ulp, 70887/71988 bit-exact). verify_run P1–P6 PASS with the recorder-derived log, **including the two-sided P3 echo check, now against an independent guest-side log**; cross-check 10/10. Timing [QEMU TCG]: period 7.455/10.0000/12.503 ms; publish (fill+push+pulse) mean 53 µs, max 747 µs | `step4_integration/run2/` |
| Negative controls (run2 file copies) [T] | bitflip → R1+R2 FAIL; swap_action → R5 FAIL; obs_shift → R6 FAIL; drop_record → R3+R4+R8 FAIL. All fail as required | `step4_integration/run2/negative/summary.txt` |
| **I9 run3_stall** [R]: ring 64 slots, recorder SIGSTOPped for 3 s | Controller ran on: no period > 20 ms during the drop window (20.9–23.3 s). **240 records dropped and counted** (one contiguous block, cycles 2092–2331); file gaps 240 == dropped_full 240; 5759 + 240 == 5999 attempts; integrity=PASS; verify_rec R1–R8 PASS (pairing exact for all 5759 recorded cycles). verify_run with the recorder log **FAILS P3 only on "missing 240"** (dropped cycles have no log entry, as expected); with the packet log it passes. One 183 ms controller stall at 33.7 s, **outside** the drop window, at the time of the second `pidin` sample; cause not established (run2 also had two pidin samples and no stall). `late_ge_period=2643` = 6000 − 3357: one stall shifts all later cycles against the ideal schedule | `step4_integration/run3_stall/`, `stall_timing_analysis.txt` |
| Regression run4_norec [R] | v0.2 binary **without** `-R`: verify_run P1–P6 PASS, cross-check PASS, priority 6000/6000. Timing [QEMU TCG]: max period 21.707 ms, 2170 late cycles from one stall, **with no recorder present** | `step4_integration/run4_norec/` |

## Limitations

- Timing is QEMU TCG emulation only. Stalls of 20–180 ms occur with and without the recorder (run3, run4); they are not attributed to the recorder, and no real-time claim is made.
- The recorder file is downloaded over the serial console (about 70 s per MB).
- On a stopped (SIGSTOP) recorder the controller keeps running and drops records. Dropped cycles are counted, not recovered.
- A recorder killed without reaching its trailer leaves no trailer (`verify_rec` R1 would fail), and its shm object stays in `/dev/shmem`. `saros-rec` then refuses to start on that name (`O_EXCL`); use a new `-n` name.
- One machine and one guest; tested at 100 Hz, 60 s.
