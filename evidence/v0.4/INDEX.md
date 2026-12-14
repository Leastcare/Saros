# SAROS v0.4 evidence index: performance benchmark

Main document: **`REPORT.md`** (configuration, metric definitions, results, statistics, conclusions, limitations, reproduction). All QNX timing is **QEMU TCG emulation under WSL2**.

| Item | Location |
|---|---|
| New code | `host/saros/py_ctrl.py` (Linux/Python controller), `host/saros/py_rec.py` (Linux/Python recorder), `host/saros/py_ring.py` (ctypes access to the same C ring), `qnx/tools/saros_load.c` (CPU load, one source for QNX and Linux), `qnx/Makefile` (`bench-host`, `load-qnx`) |
| Scripts | `scripts/p4_py_run.sh`, `p4_qnx_run.sh`, `p4_matrix.sh`, `p4_post.sh`, `p4_vm_prepare.sh`, `p4_analyze.py`, `p4_check_cpu_samples.sh`, `p4_crosscheck_and_regress.sh` |
| QNX preparation [T][R] | `qnx_prepare/`: `saros-load` uploaded (SHA-256 MATCH), v0.2 binaries re-verified (MATCH), `pidin times` format probe, VM console log |
| Raw runs (24 matrix runs + 2 smoke runs) [T][R] | `runs/<platform>_<config>_<rec>_<load>_r<rep>/`: `config.json`, `00_env.txt`, `sim_cmd.csv` / `sim_state.csv` (raw per-cycle data), controller and recorder console logs, CPU samples, `qemu_host_cpu.json`, recorder file (`rec_*.bin`) + `rec_verify_rec.*` + `quality/`, `verify_run.*`, `post_status.txt`. `runs/run_order.log` lists the execution order |
| Load calibration [T] | `load_calibration/linux_12w_75pct_60s.log` (12 workers 0.743–0.744 on the idle host) |
| Analysis [T] | `analysis/periods_raw.csv` (every period, every run), `per_run.csv/json`, `aggregate.json`, `comparison.md`, `crosscheck_vs_ctrl_summary.txt`, `bench_venv_freeze.txt`, plots `period_ccdf.png`, `period_hist.png`, `deadline_miss.png`, `p99_period.png`, `publish_cost.png` |
| Regression [T] | `regression/`: C 2502/161/94 all pass; host pytest 56/56; LeRobot pytest 9/9; QNX rebuild reproduces the Phase 2 hashes of `saros-ctrl` (`91b9b486…`) and `saros-rec` (`c59834b1…`) |

Key results (details and caveats in `REPORT.md`):
- **Correctness:** all 24 runs pass P1–P6, and all 12 recorder runs pass integrity and verify_rec with 0 drops.
- **No load:** both controllers are comparable. QNX has the lower p99, Python the lower mean jitter.
- **CPU load with recording:** Python p99 12.0 ms and 1.42 % deadline misses, against QNX 10.29 ms and 0.16 %, in 9/9 run pairs (exact p = 0.10, the minimum with 3 vs 3).
- **Per-run maximum periods:** 10.85–28.83 ms, on both platforms.
- **CPU:** the QNX `pidin times` values are not reliable.
