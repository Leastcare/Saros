# SAROS run verification: I5 rerun after priority fix: QNX saros-ctrl-v2 in QEMU (TCG) vs host MuJoCo SO-101, 100 Hz, 60 s, run1

**Overall: PASS**

| Check | Result | Details |
|---|---|---|
| P1 packets | PASS | sim bad_size 0, bad_magic 0, foreign 0, stale 0; ctrl bad_rx 0 |
| P2 commands finite + within ctrlrange | PASS | 5999 applied; non-finite 0; out of limits {'shoulder_pan': 0, 'shoulder_lift': 0, 'elbow_flex': 0, 'wrist_flex': 0, 'wrist_roll': 0, 'gripper': 0} |
| P3 pairing | PASS | echo not a sent state 0; cmd != paired target 0; cycles increasing True; cycle gaps 0; echo decreasing 0; echo refers to future 0; sim vs ctrl echo mismatch 0 (missing 0); echo = latest state 5999, older state 0 |
| P4 tracking < 0.050 rad (hold windows, 0.3 s settle) | PASS | 29 windows checked, 0 failed |
| P5 movement >= 50 % of scripted range | PASS | see table |
| P6 filter rejections = 0 | PASS | 0 (C counter 0) |

## Per-joint tracking (hold windows after settle) and movement

| Joint | samples | max err (rad) | mean err | p99 err | tracking | max err during motion (info) | scripted range | observed range | fraction | movement |
|---|---|---|---|---|---|---|---|---|---|---|
| shoulder_pan | 1450 | 0.00000 | 0.00000 | 0.00000 | PASS | 0.0044 | [-0.800, 0.600] | [-0.8000, 0.6000] | 1.000 | PASS |
| shoulder_lift | 1450 | 0.00057 | 0.00038 | 0.00057 | PASS | 0.0022 | [-0.900, 0.000] | [-0.8998, 0.0008] | 1.001 | PASS |
| elbow_flex | 1450 | 0.00048 | 0.00047 | 0.00048 | PASS | 0.0032 | [0.000, 0.900] | [0.0004, 0.9005] | 1.000 | PASS |
| wrist_flex | 1450 | 0.00013 | 0.00012 | 0.00013 | PASS | 0.0019 | [0.000, 0.700] | [0.0001, 0.7001] | 1.000 | PASS |
| wrist_roll | 1450 | 0.00001 | 0.00000 | 0.00001 | PASS | 0.0046 | [-0.800, 0.800] | [-0.8000, 0.8000] | 1.000 | PASS |
| gripper | 1450 | 0.00000 | 0.00000 | 0.00000 | PASS | 0.0045 | [0.000, 1.200] | [-0.0000, 1.2000] | 1.000 | PASS |

**Controller log source:** derived from SRCM packets received by the simulator (not an independent guest log); timing = QEMU TCG emulation, guest CLOCK_MONOTONIC t_cycle_ns. The P3 sub-check 'sim vs ctrl echo mismatch' is therefore not independent for this run; see the guest-summary cross-check.

## Timing (report only; source: QEMU TCG emulation, guest CLOCK_MONOTONIC)

cycles 5999; period ms min 6.932 / mean 10.0000 / max 13.178 / stdev 0.1758; overrun max 3126 us; overruns >= 1 ms: 1; missed states 0; sim steps 5999 (59.99 s sim time, 5 episodes started)

