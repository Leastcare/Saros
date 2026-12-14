# SAROS v0.4 benchmark report: QNX controller vs Linux/Python baseline

Branch `phase4-benchmark` (from `phase3-dataset` @ `0810045e`). Runs on 14 Dec 2026, 07:15–07:50 UTC. Not committed.

**Every QNX number is QEMU TCG emulation under WSL2.** The guest's CLOCK_MONOTONIC measures an emulated machine whose virtual CPUs are host threads. Nothing here describes QNX on physical hardware.

## 1. Configuration

| Item | QNX controller | Linux/Python baseline |
|---|---|---|
| Controller | `saros-ctrl-v02` (Phase 2 binary, unchanged; rebuild reproduces `91b9b486…`) | `host/saros/py_ctrl.py` (new; mirrors saros-ctrl per cycle) |
| Recorder | `saros-rec` (Phase 2, unchanged), SPSC ring in shm, MsgSendPulse notify, 20 ms timer | `host/saros/py_rec.py`: **same C ring code** (`libsaros_ring.so` via ctypes) in `/dev/shm`, non-blocking Unix-datagram notify, 20 ms select timeout; **same file format** |
| Scheduling | Controller SCHED_FIFO 50, recorder SCHED_FIFO 20 | Controller SCHED_OTHER nice 0, recorder nice +10. Real-time priority is not available (`ulimit -r` = 0, no root) |
| Wait mechanism | Periodic CLOCK_MONOTONIC timer → pulse → MsgReceivePulse; late pulses are compressed (no catch-up) | Absolute deadlines t0 + k·10 ms, sleep until 200 µs before, then spin; a late cycle is followed immediately by the next (catch-up). Same strategy as the v0.1 host stand-in |
| Packets, filter, limits | SRST 100 B / SRCM 64 B, C command filter/clamp, SO-101 ctrlrange | Same packets (`wire.py`, byte-compatible), **same C filter** (`libsaros_clamp.so`), same limits |
| Simulator | `sim_server.py`, MuJoCo 4.1.0, SO-101 @ 526cc497, timestep 5 ms (2 steps per command), lockstep, same 7-waypoint trajectory, 127.0.0.1:50000 | identical |
| Machine | QEMU 8.2.2 TCG `--cpu max`, 2 vCPU, 1 GB, user networking, on WSL2 | WSL2 Ubuntu 24.04.5, kernel 6.18.58.1, 12 logical CPUs |
| Host | AMD Ryzen 5 5600H (6 cores / 12 threads), 3.5 GB RAM in WSL, Windows 11 | same |
| Rate, duration | 100 Hz, 60 s (6000 cycles) per run | same |
| CPU load (c3, c4) | `saros-load` in the guest: 2 workers (= guest vCPUs), 75 % duty in 10 ms windows, priority 10 (inherited). Achieved busy fraction 0.649–0.660 (from `pidin times`) | `saros-load` (same C source, gcc): 12 workers (= host logical CPUs), 75 %, nice 0. Achieved busy fraction 0.743–0.744 in a separate calibration run on the idle host (not measured during the matrix runs) |
| Repeats, order | 3 per configuration; rotated order (r1: c1 c2 c3 c4, r2: c2 c3 c4 c1, r3: c3 c4 c1 c2); all QNX runs first, then all Python runs with QEMU stopped | same |
| Python / tools | Python 3.12.3, numpy 2.5.5; analysis in `~/bench-venv` (numpy 2.5.5, matplotlib 3.11.2) | same |

Configurations: **c1** no load, recorder off; **c2** no load, recorder on; **c3** CPU load, recorder off; **c4** CPU load, recorder on.

## 2. Metric definitions

The timing source and method are the same for both platforms: the simulator logs `t_cycle_ns` from every SRCM, which is the **controller's own** CLOCK_MONOTONIC at cycle start. For QNX that is the guest clock; for Python it is the host clock. A period is the difference between two consecutive controller cycles of **one run on one clock**. The two clocks are never subtracted or combined.

- **Period statistics:** period_i = (t_i − t_{i−1}) / 1e6 ms. Reported: min, mean, median, p95, p99, max and std (numpy linear percentiles).
- **Jitter:** |period_i − 10 ms|, reported as mean, p99 and max.
- **Threshold counts:**
  - **>10 ms:** period strictly over 10.000 ms. About half of all cycles exceed it from noise alone.
  - **Deadline miss:** period over 11 ms, meaning the cycle started more than 10 % of a period late relative to the previous cycle. Deadline miss % = 100 × count / N.
  - **Lost slot:** period over 20 ms, meaning a whole 10 ms control slot passed without a command.
- **Schedule lag** (informational): lateness of at least 10 ms against the controller's own ideal schedule t0 + k·P. After one stall, a periodic timer that doesn't catch up (QNX) stays shifted, while a catch-up loop (Python) recovers. This metric therefore favours catch-up loops.
- **CPU %:** (utime + stime) / wall, as a percentage of one CPU.
  - QNX: `pidin times` delta between samples at about 5 s and 55 s, with the window taken as 50 s.
  - Python: `os.times()` over the 60 s loop.
  - QEMU host process: `/proc/<pid>/stat` over the guest session.
- **Publish cost:** the time each controller measured for fill + push + notify per record.
- **Statistical comparison:** QNX vs Python per configuration on run-level values, with an exact two-sided Mann-Whitney U test (3 vs 3). The smallest attainable p is 0.10, so no difference here can be "significant at 0.05". "QNX lower in k/9 pairs" counts every QNX run against every Python run.

## 3. Results (mean of 3 repeats; full table with min..max: `analysis/comparison.md`)

| Metric | QNX c1 | Py c1 | QNX c2 | Py c2 | QNX c3 | Py c3 | QNX c4 | Py c4 |
|---|---|---|---|---|---|---|---|---|
| mean period (ms) | 10.0000 | 10.0000 | 10.0008 | 10.0000 | 10.0021 | 9.9997 | 10.0038 | 10.0000 |
| median (ms) | 10.002 | 9.998 | 9.999 | 9.999 | 9.999 | 10.000 | 10.000 | 10.000 |
| p95 (ms) | 10.238 | 10.208 | 10.236 | 10.161 | 10.153 | 10.038 | 10.155 | 10.091 |
| p99 (ms) | 10.377 | 10.518 | 10.364 | 10.536 | 10.337 | 10.386 | 10.288 | **11.997** |
| max (ms) | 14.14 | 23.20 | 16.64 | 15.88 | 20.74 | 19.36 | 24.04 | 19.94 |
| min (ms) | 6.017 | 2.459 | 7.151 | 6.108 | 2.760 | 2.381 | 4.390 | 0.152 |
| mean \|jitter\| (ms) | 0.118 | 0.081 | 0.114 | 0.072 | 0.088 | 0.048 | 0.084 | 0.123 |
| p99 \|jitter\| (ms) | 0.458 | 0.598 | 0.437 | 0.613 | 0.518 | 0.838 | 0.431 | **3.911** |
| >10 ms (%) | 50.4 | 48.3 | 49.8 | 48.8 | 49.8 | 50.2 | 50.0 | 50.5 |
| deadline miss >11 ms (%) | 0.061 | 0.044 | 0.039 | 0.028 | 0.206 | 0.361 | 0.156 | **1.417** |
| lost slot >20 ms (%) | 0.000 | 0.017 | 0.006 | 0.006 | 0.011 | 0.006 | 0.028 | 0.022 |
| schedule lag ≥1 P (%) | 0.0 | 0.0 | 32.7 | 0.0 | 31.2 | 0.0 | 37.5 | 0.0 |
| controller CPU (% of 1 CPU) | 5.31* | 2.36 | 5.98* | 3.66 | 2.17* | 1.37 | 2.50* | 2.13 |
| recorder CPU (%) | — | — | 1.26* | 2.83 | — | — | 1.03* | 1.34 |
| publish mean / max (µs) | — | — | 60 / 908 | 122 / 956 | — | — | 39 / 1094 | 76 / 4942 |
| records / dropped / notify fail | — | — | 5999 / 0 / 0 | 5999 / 0 / 0 | — | — | 5999 / 0 / 0 | 5999 / 0 / 0 |
| QEMU host process CPU (% of 1 host CPU) | 31.7 | — | 34.7 | — | 151.2 | — | 152.3 | — |

\* QNX CPU values come from `pidin times` and **are not reliable**. The controller is SCHED_FIFO 50, yet its measured CPU halves when priority-10 load runs (5.3 % → 2.2 %). This points to tick-sampled time accounting, which attributes ticks to whichever thread is running, rather than to a real change in the controller's work. The QNX CPU figures are reported as measured, and no conclusion is drawn from them.

**Correctness (all 24 runs):**
- verify_run P1–P6 PASS, including P3 pairing.
- In all 12 recorder runs: recorder integrity PASS, verify_rec R1–R8 PASS (independent check against the simulator logs), 0 dropped records, 0 notification failures.

**Statistical comparison** (`analysis/aggregate.json`, `comparison.md`):
- **c1 and c2 (no load):**
  - QNX had the lower p99 period and the lower p99 |jitter| in **9/9** pairs (p = 0.10).
  - Python had the lower mean |jitter| in **9/9** pairs (p = 0.10).
  - Deadline misses were low on both (0.03–0.06 %) with no consistent difference. Max periods were mixed.
- **c3 (load, recorder off):**
  - QNX had the lower p99 |jitter| in 9/9 pairs and fewer deadline misses in 8/9 (p = 0.20).
  - Python had the lower mean |jitter| in 9/9. p99 period was similar (6/9).
- **c4 (load, recorder on):**
  - QNX was lower in **9/9** pairs on p99 period (10.29 vs 12.00 ms), p99 |jitter| (0.43 vs 3.91 ms), period std (0.30 vs 0.64 ms), mean |jitter| (0.084 vs 0.123 ms) and deadline misses (0.16 % vs 1.42 %). All p = 0.10.
  - Python had the lower **max** period in 9/9 (19.9 vs 24.0 ms).
- **Recorder effect within each platform:**
  - QNX: p99 was unchanged when the recorder was enabled (c1→c2: 10.38→10.36 ms; c3→c4: 10.34→10.29 ms), and deadline misses did not rise (0.061→0.039 %, 0.206→0.156 %).
  - Python under load: enabling the recorder raised p99 from 10.39 to 12.00 ms and deadline misses from 0.36 % to 1.42 %. Without load it had no visible effect (10.52→10.54 ms).
  - Publish cost: QNX mean 39–60 µs, max ≤ 1.4 ms; Python mean 76–122 µs, max up to 6.9 ms.

Plots in `analysis/`: `period_ccdf.png` (tail per run), `period_hist.png` (pooled distributions), `deadline_miss.png`, `p99_period.png`, `publish_cost.png`.

## 4. Conclusions (for this setup only)

1. Without artificial load, both controllers held a 10.000 ms mean period with deadline misses (>11 ms) below 0.07 %. QNX in emulation had a tighter 99th percentile. Python on the host had lower average jitter. Neither is better on every metric.
2. With CPU load **and** recording, the Python baseline's tail timing degraded clearly: p99 period 12.0 ms and 1.4 % deadline misses, against 10.3 ms and 0.16 % for QNX, consistent across all repeats. Under load without recording, the difference was smaller and less consistent.
3. Long single periods happened on **both** platforms: per-run maxima ranged from 10.85 ms (Python c2 r3) to 28.83 ms (QNX c3 r3). The QNX controller's largest stalls under load (up to 28.8 ms) exceed Python's (up to 21.1 ms). For QNX these come from emulation and host scheduling of QEMU's vCPU threads, which this setup cannot separate from guest behaviour.
4. The QNX recorder added no measurable tail-latency cost to the priority-50 loop in these runs. The Python recorder did add cost under load.
5. These results reflect the **priority setup each platform could use here**: SCHED_FIFO in the QNX guest, against SCHED_OTHER without root on Linux. They come from one machine and 3 repeats per configuration. They do not show QNX is faster in general, and they say nothing about QNX on real hardware.

## 5. Limitations

- **Emulated vs native:** QNX runs inside QEMU TCG, a software CPU emulator, while Python runs natively under WSL2. Guest timing includes emulation and host scheduling of QEMU threads (QEMU used about 32 % of a host CPU idle, about 152 % with guest load). This is not a like-for-like hardware comparison.
- **Different priorities:** Linux had no real-time scheduling (no root). The Linux load ran at the same nice level as the Python controller. The QNX load ran at priority 10, below the controller's 50. This difference in scheduling class is a major factor in the c3/c4 results.
- **Load is not identical:** 2 guest workers achieving about 65 % (QNX), against 12 host workers achieving about 74 % (Linux). In the Linux runs the load also competes with the simulator; in the QNX runs it does not.
- **Different wait mechanisms:** QNX uses a periodic timer without catch-up; Python uses absolute deadlines with catch-up. This shapes min periods (Python 0.13 ms bursts under load) and the schedule-lag metric.
- **CPU accounting:** QNX `pidin times` values are unreliable (section 3). The Linux load's achieved duty during the matrix runs was not captured; the 0.743–0.744 figure comes from a separate idle-host calibration run.
- **Sample size:** 3 repeats per configuration (minimum attainable p = 0.10), one machine, 60 s runs.
- **Clocks:** each platform is measured on its own clock. Absolute times are never compared across platforms.

## 6. Harness issues found (runs kept, not re-run)

- In `p4_qnx_run.sh`, the second guest session waited with `grep -q "[s]aros-(rec|load)"` without `-E`, so it never waited. The load workers' final busy fractions were not printed. The achieved QNX load was computed from the `pidin times` samples instead.
- `p4_py_run.sh` killed `saros-load` before it printed its busy fractions. A separate calibration run (`load_calibration/`) measured the generator on the idle host.
- Analysis cross-check (`analysis/crosscheck_vs_ctrl_summary.txt`): max and mean agree with each controller's own exit summary in 23/24 runs. The exception is `qnx_c2_rec_noload_r2`, where the summary also covers the 2 HELLO cycles before the first action. That's where its 12.734 ms maximum occurred, and the simulator's action log doesn't contain those cycles.
- The smoke runs `smoke_qnx_rec_load` and `smoke_py_rec_load` (10 s) are kept and excluded from the statistics.

## 7. Reproduction

```bash
cd ~/saros
make -C qnx bench-host                                         # libsaros_ring.so + saros-load (host)
source ~/qnx800/qnxsdp-env.sh && make -C qnx load-qnx          # saros-load (QNX)
# QNX: persistent VM (keep it running in its own terminal), then prepare + 3 rotated repeats
bash scripts/vm_boot.sh ~/qnxvm_v01 v04a                       # separate terminal
bash scripts/p4_vm_prepare.sh v04a
for r in 1 2 3; do bash scripts/p4_matrix.sh qnx $r v04a; done
# stop the VM (guest sync first), then the Linux/Python baseline on the idle host
for r in 1 2 3; do bash scripts/p4_matrix.sh py $r; done
python3 -m venv ~/bench-venv && ~/bench-venv/bin/pip install numpy==2.5.5 matplotlib
~/bench-venv/bin/python scripts/p4_analyze.py                  # writes evidence/v0.4/analysis/ (refuses to overwrite)
```
