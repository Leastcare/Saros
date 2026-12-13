# SAROS v0.1 step 6: host-only simulation, fake controller, verification, test I1

**Result: I1 PASS (A2 met), twice (run1, run2).** 13 Dec 2026, ~14:30–14:50 IST. Labels: [T] executed here.
No QNX involved. Timing numbers come from host Python on WSL2: not QNX, not real-time, report only.

## Implementation
| File | Role |
|---|---|
| `host/saros/sim_server.py` | MuJoCo SO-101 lockstep UDP server, bound **127.0.0.1:50000 only**. Valid SRCM action → `ctrl = cmd` (actuator order == joint order, by name) → 2 physics steps (10 ms) → sim_step + 1 → reply SRST with q, qd (by joint name) and the host-scripted target for the new step. HELLO → current state, no physics. Stale cycle, bad size, bad magic, foreign source → counted, dropped. SHUTDOWN → never applied, server stops. Episodes of 1460 steps run back to back with START/END flags. Logs `sim_cmd.csv`, `sim_state.csv`, `sim_summary.json` |
| `host/saros/fake_ctrl.py` | Host stand-in for saros-ctrl: 100 Hz absolute schedule; drains SRST, keeps newest valid; reuses last + counts missed; HELLO until first state; filter initialised from the first validated state; action = **C filter in `libsaros_clamp.so` via ctypes** (same code as QNX); SRCM with cycle, echo_sim_step, t_cycle_ns, overrun, missed; final SHUTDOWN. Logs `ctrl_ctrl.csv`, `ctrl_ctrl_summary.json` |
| `host/saros/verify_run.py` | Pass/fail checks P1–P6 per joint (below); writes `verify_report*.md/json`; exit 0 = PASS |
| `scripts/run_i1.sh` | Runs sim + fake_ctrl (100 Hz, 60 s) + verify; outputs per run tag |

Unchanged: actuator gains (kp 998.22, kv 2.731, forcerange ±2.94), joint limits (MJCF ctrlrange), trajectory (`demos.py`), tracking tolerance 0.05 rad.

## Acceptance checks (fixed in `verify_run.py`)
P1 packets valid; P2 every applied command finite and within ctrlrange (float32), per joint; P3 exact pairing; P4 tracking: in every hold window after a 0.3 s settle, |q − target| < **0.05 rad** for each joint; P5 each joint's observed range ≥ 50 % of its scripted range; P6 no filter rejections.

## Results [T]
| | run1 (verify v1 and v2) | run2 (verify v2) |
|---|---|---|
| Overall | **PASS** | **PASS** |
| Commands applied / states sent | 5999 / 6000 (1 HELLO) | 5999 / 6000 |
| P1 bad size / bad magic / foreign / stale / ctrl bad rx | 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| P2 non-finite / out of limits (all joints) | 0 / 0 | 0 / 0 |
| P3 echo not a sent state / cmd ≠ paired target / echo decreasing / echo in future / sim-vs-ctrl echo mismatch / cycle gaps | 0 / 0 / 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 / 0 / 0 |
| P3 echo = latest state / older (reused) state | 5997 / 2 | 5999 / 0 |
| P4 hold windows checked / failed | 29 / 0 | 29 / 0 |
| P6 filter rejections | 0 | 0 |
| Sim time | 59.99 s, 5999 steps, 5 episodes started (4 full) | same |

Per-joint tracking in hold windows (1450 samples each; identical in run1 and run2, deterministic lockstep):
| Joint | max err (rad) | mean err (rad) | vs 0.05 | max err during motion (info) run1 / run2 | observed / scripted range | movement |
|---|---|---|---|---|---|---|
| shoulder_pan | 0.00000 | 0.00000 | PASS | 0.0100 / 0.0044 | 1.000 | PASS |
| shoulder_lift | 0.00057 | 0.00038 | PASS | 0.0023 / 0.0022 | 1.001 | PASS |
| elbow_flex | 0.00048 | 0.00047 | PASS | 0.0032 / 0.0032 | 1.000 | PASS |
| wrist_flex | 0.00013 | 0.00012 | PASS | 0.0029 / 0.0019 | 1.000 | PASS |
| wrist_roll | 0.00001 | 0.00000 | PASS | 0.0114 / 0.0046 | 1.000 | PASS |
| gripper | 0.00000 | 0.00000 | PASS | 0.0045 / 0.0045 | 1.000 | PASS |

The step-5 concern (force saturation at ±2.94 under gravity) did not cause a tracking failure: the largest hold error is 0.57 mrad (shoulder_lift), about 1 % of the tolerance.

Timing, report only (host Python on WSL2, not QNX, not real-time):
| | run1 | run2 |
|---|---|---|
| period ms min / mean / max / stdev | 0.103 / 10.0000 / 26.676 / 0.3517 | 8.875 / 10.0000 / 11.134 / 0.1850 |
| max overrun; overruns ≥ 1 ms | 16.9 ms; 21 | 1.6 ms; 46 |
| missed states (state reused) | 2 | 0 |
In run1 one host stall of ~17 ms made the controller reuse the previous state twice; pairing stayed exact (the commands echo the older step they were computed from) and the larger motion-phase errors in run1 come from those reused steps.

## Verifier negative controls (corrupted COPIES of run1 logs in /tmp; originals' SHA-256 unchanged)
| Case | verify v1 (`regression_run1/`) | verify v2 (`regression_run2/`) |
|---|---|---|
| one command set to 1.75 rad (elbow_flex, limit 1.69) | FAIL (P2, P3), correct | FAIL (P2, P3), correct |
| one command's echo_sim_step moved 7 steps back (inside a hold window) | **PASS: verifier gap found** | FAIL (P3: echo decreasing 1, sim-vs-ctrl mismatch 1), correct |
| wrist_flex q + 0.06 rad for 6 steps in one hold window | FAIL (P4, 4 windows), correct | FAIL (P4), correct |
The gap: in a hold window the target 7 steps earlier is identical, so "command equals paired target" could not see the wrong echo. Fix (verify v2): echo must never decrease, never refer to a future state, and the simulator's echo for each cycle must equal the step the controller logged as used. Run1 data was re-verified unchanged with v2 (`run1/verify_report_v2.*`, data hashes checked before/after).

## Regression [T]
C `test_wire` 2502/2502, `test_clamp` 161/161; qcc wire + clamp OK; pytest 34/34 (U1–U6), in both `regression_run1/` and `regression_run2/`.

## Files
`run1/` and `run2/`: `00_env.txt`, `01_build.log`, `sim_server.log`, `fake_ctrl.log`, `sim_cmd.csv` (per applied command), `sim_state.csv` (per state sent), `sim_summary.json`, `ctrl_ctrl.csv` (per cycle), `ctrl_ctrl_summary.json`, `verify_report.{md,json}`, `verify_exit_code.txt`; run1 also `verify_report_v2.*`, `verify_v2_exit_code.txt`, `data_SHA256SUMS_before_reverify.txt`.
