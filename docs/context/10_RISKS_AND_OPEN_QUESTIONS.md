# 10 — Risks, Fallbacks and Open Questions

## Risks
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| QNX licence/SDP/QEMU setup takes too long | Medium | **Fatal** | Do it first; hard stop 13 Dec 12:00 (see 07) |
| WSL2 quirks: guest networking, sshd crash, no KVM | High | Medium | Follow the tutorial fixes in 06; user-mode networking |
| Guest can't reach the host UDP sim | Medium | High | Use `10.0.2.2`; fallback: plant model in C inside QNX |
| MuJoCo viewer doesn't open under WSLg | Medium | Low | Headless + offscreen render for video |
| LeRobot install too heavy (PyTorch) | Medium | Medium | Write v3 parquet layout with pyarrow; validate once |
| The Linux baseline shows no difference under WSL load | Medium | Medium | Report honestly; the pitch rests on exact pairing + quality records, not on "Linux is bad" |
| Emulated timing questioned by judges | High | Medium | Label every number "QEMU TCG emulation"; claim only relative results |
| Looks like a duplicate of Last Second | Medium | High | Different headline (training data); credit it; don't use the resmgr `write()` pattern |
| A new entry appears doing QNX + LeRobot | Low | High | Re-check on 15 Dec (R6); emphasise the quality record and comparison |
| 7.3 GB RAM exhausted | Medium | Medium | One VM, no ROS 2, close the browser during builds |
| Video runs over 3 min or uses copyrighted music | Low | **Disqualifying** | Script to 2:45; no music |

## Open questions (answer during the build)
1. Control rate: 100 Hz or higher? Start at 100 Hz (enough for LeRobot, which commonly records at 30 fps [I]); go higher if emulation allows.
2. Demo source: scripted trajectories only, or keyboard teleop too? Start scripted (reproducible); teleop is a stretch goal.
3. Dataset fps vs control rate: record every cycle, then downsample to the dataset fps on export, or record at dataset fps? Decide in v0.3. Recording every cycle keeps the raw truth.
4. Alignment metric definition: |sim_step(observation used) − expected step| and the age of the observation (t_cycle − t_state_rx). Finalise in v0.4.
5. Linux baseline design: the same Python sim with a Python recorder thread that pairs by wall-clock timestamps (the common practice). Keep it fair and documented.
6. Single person or team? Adjust the roles in 07.

## Unverified items carried over from research
- QNX 8.0 header details for timers, scheduling and shared memory (R2).
- rt-arm repo and licence (R1).
- Licence files of the Menagerie SO-101 model, MuJoCo and LeRobot (R3).
- WSL2 is not officially supported by QNX.
- The Ubuntu version of the installed WSL distro.
- Judge titles (the event page returned 403).
