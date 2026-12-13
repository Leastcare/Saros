# 04 — Prior Art and What Is Original

Checked 11–12 Dec 2026 using web search, GitHub topic pages and the parts of Devpost pages that loaded (many return 403). **A search that finds nothing is not proof that nothing exists.**

## Closest prior art (credit it in the README)

| Project | What it does | Overlap | How we differ |
|---|---|---|---|
| **Last Second** ([Devpost](https://devpost.com/software/last-second)) [V] | Crash "flight recorder" resource manager `/dev/blackbox` on QNX 8.0. A 1 kHz loop `write()`s 32-byte samples; the recorder runs in its own process, stamps them with `ClockCycles()`, keeps the last 30 s, freezes on a missed heartbeat or crash, saves CSV atomically, and uses a security policy | **High** for the "separate recorder process" pattern | We record **training episodes**, not incidents. We pair action with observation exactly, export LeRobot, attach per-episode quality, and compare against a Linux recorder. **Do not claim "separate recorder is better" as our headline** |
| **rt-arm** ([Devpost](https://devpost.com/software/rt-arm)) [S] | 1 kHz QNX joint controller in QEMU driving a MuJoCo Franka Panda on the host over UDP; same C builds on Linux for comparison | **High** for the QNX ↔ MuJoCo link | They measure control; we produce and grade datasets. Repo URL not found yet (Devpost 403) |
| PulseRTOS ([Devpost](https://devpost.com/software/pulsertos)) [S] | Lock-free SPSC ring buffer, jitter profiler, resource manager, web viewer | Ring-buffer telemetry | Ours is a means, not the product |
| QNX SafePulse Lab, QNX-DeterministicGuard v3, rtcollector [S] | Telemetry ring buffers or agents | Partial | Same |
| qsil ([Devpost](https://devpost.com/software/qsil-lockstep-sil-testing-on-qnx-8-0)) [S] | Controller in lockstep with a plant model | Partial | SIL testing, not data |
| Sift + QNX partnership [S] | Commercial live-telemetry streaming from QNX 8.0 into Sift (SQL) | Shows QNX's interest in Physical AI data | We produce offline, training-ready robot-learning datasets |
| QNX's own [Baby-Robot-Arm-with-Gamepad-Control](https://github.com/qnx/Baby-Robot-Arm-with-Gamepad-Control) [V] | ROS 2 arm on a Pi with QNX 8.0; gamepad, MediaPipe and pose teleop; PCA9685 servo board | Teleop on QNX is done | No dataset recording |
| Cadence Labs (not QNX) [S] | Quest hand tracking → SO-101 arms → synchronized LeRobot episodes | Same output format | No RTOS, no timing guarantee or measurement |
| Retake (not QNX) [S] | Flags bad robot demonstrations before training | Demo quality idea | We grade timing quality at recording time |
| LeRobot recorder, NVIDIA Isaac ROS MCAP→LeRobot converter, lerobot-to-mcap [S] | Standard dataset tools | Format and tooling | We feed them from QNX |

## Safety/supervisor entries (saturated theme; avoid sounding like them)
AeroGuard-RT, qsentry, SafePulse Lab, ReflexGate, DoseKeeper, relmw-qnx, AEGIS-CBF, SafeCage, Split Loop, Interlock RT, cellguard, QNX-CortexCage, Crash-Proof Patient Monitor and more. Demo Recorder is **not** a safety supervisor. The joint-limit clamp is a basic safeguard, not the pitch.

## What is new (our claim, to be proven)
1. **Exact action/observation pairing** recorded by a real-time QNX loop, using sim step ids, not post-hoc timestamp matching.
2. **Per-episode quality record** (drops, max gap, alignment error, load conditions) shipped with the dataset, plus a filter that rejects bad episodes.
3. **Measured comparison** against a typical Linux/Python recorder recording the same demonstrations under the same load.
4. **LeRobot export from QNX**: no QNX entry found doing this [S].

## Ideas already rejected (do not drift back into them)
| Idea | Reason |
|---|---|
| AEGIS RT (safety supervisor) | 15+ duplicates |
| IPCScope (kernel trace → Perfetto) | kevscope, QNX Trace Studio, qtrace exist |
| UA-Bridge (OPC UA) | Verified open62541 QNX 8.0 port already submitted |
| TeleMirror (pose → arm) | QNX's own arm repo does it |
| Boot profiler, fault lab, resmgr framework, OTA, pump interlock | Crowded |

## Re-check before submitting (15 Dec)
Search Devpost and GitHub again for "QNX LeRobot", "QNX dataset", "QNX MCAP", "QNX demonstration recorder". New entries keep appearing up to the deadline.
