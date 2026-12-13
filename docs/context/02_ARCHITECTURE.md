# 02 — Architecture

## Overview

```mermaid
flowchart LR
  subgraph HOST["Host: WSL2 Ubuntu 24.04 (or Linux)"]
    DEMO[demo source<br/>scripted trajectories or keyboard teleop]
    SIM[sim_server.py<br/>MuJoCo SO-101, steps physics]
    LREC[linux_recorder.py<br/>baseline recorder for comparison]
    CONV[export_lerobot.py / export_mcap.py]
    REP[report.py<br/>quality + comparison tables]
  end
  subgraph QNX["QNX 8.0 guest (QEMU x86_64)"]
    CTRL[ctrl<br/>SCHED_FIFO high prio, timer-driven loop<br/>joint-limit clamp]
    RING[(shared-memory ring buffer)]
    REC[recorder<br/>lower prio, gap counter, binary writer]
    HOG[hog<br/>CPU load generator]
  end
  DEMO -- target joints --> SIM
  SIM <-- UDP: state ↔ command --> CTRL
  CTRL -- record --> RING
  CTRL -- MsgSendPulse --> REC
  REC -- drain --> RING
  REC -- episode .bin via scp --> CONV
  CONV --> REP
  LREC --> REP
```

## Control-loop data flow (one cycle)
1. A periodic QNX timer delivers a pulse to `ctrl`, for example at 100 Hz (configurable).
2. `ctrl` reads the newest joint state packet from the sim (UDP, non-blocking).
3. `ctrl` computes the command: the target from the demo source, clamped to SO-101 joint limits.
4. `ctrl` sends the command to the sim (UDP).
5. `ctrl` writes one fixed-size record into the shared-memory ring, then sends a non-blocking pulse to `recorder`.
6. `recorder`, at lower priority, drains the ring to `/data/episodes/epNNN.bin`. It counts gaps in cycle numbers, so drops are measured.

**Pairing rule (the core of the project):** each record stores the action sent at cycle *k* and the observation that action was computed from (the state packet received in cycle *k*), plus the sim step id echoed in that state packet. The export then pairs them exactly, instead of matching by wall-clock time after the fact.

## Wire formats (first draft; finalise in code)

**State packet, sim → ctrl (UDP), little-endian:**
| Field | Type |
|---|---|
| magic `'DRST'` | u32 |
| sim_step | u64 |
| sim_time_ns | u64 |
| q[6] (joint positions, rad) | f32 × 6 |
| qd[6] (joint velocities) | f32 × 6 |
| target[6] (demo target for this step) | f32 × 6 |
| episode_id | u32 |
| flags (episode start/end) | u32 |

**Command packet, ctrl → sim (UDP):** magic `'DRCM'`, cycle u64, echoed sim_step u64, cmd[6] f32.

**Record (ring buffer and file), 128 bytes fixed:**
| Field | Type |
|---|---|
| cycle | u64 |
| t_cycle_ns (QNX `CLOCK_MONOTONIC`) | u64 |
| t_state_rx_ns | u64 |
| sim_step (from state) | u64 |
| episode_id | u32 |
| flags | u32 |
| obs_q[6] | f32 × 6 |
| obs_qd[6] | f32 × 6 |
| action[6] | f32 × 6 |
| loop_overrun_us | u32 |
| padding to 128 | — |

**SO-101 joints (6):** shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper. Control ranges in rad, from MuJoCo Menagerie `so101.xml` [V]:
| Joint | Range (rad) |
|---|---|
| shoulder_pan | ±1.91986 |
| shoulder_lift | ±1.74533 |
| elbow_flex | ±1.69 |
| wrist_flex | ±1.65806 |
| wrist_roll | −2.74385 to 2.84121 |
| gripper | −0.17453 to 1.74533 |

## LeRobot export (host)
Uses the LeRobot API [V, docs]: `LeRobotDataset.create(repo_id, fps, features, root, robot_type, use_videos=False)`, then `add_frame({...,"task": ...})` per frame, `save_episode()` per episode, and `finalize()` at the end.
- Features: `observation.state` float32 (6,), `action` float32 (6,), with joint names. Optionally add `observation.velocity`.
- Custom quality fields go in a side file `quality/episode_NNN.json`, or as extra features if the API accepts them [U].
- Videos: not in the MVP. A MuJoCo-rendered camera view is a stretch goal.

## QNX processes and priorities
| Process | Priority / policy | Role |
|---|---|---|
| `ctrl` | SCHED_FIFO, high (e.g. 50) | Timer-driven loop, UDP I/O, ring write, pulse |
| `recorder` | SCHED_FIFO, lower (e.g. 20) | Drain ring, write file, gap count |
| `hog` | SCHED_FIFO middle (e.g. 30), or default | Load generator for experiments |
| Measurement modes | — | `ctrl --inline` (writes the file itself) is kept only as a reference; it is not the headline (see 04) |

## QNX APIs used (see 05 for verification state)
- `ChannelCreate`, `ConnectAttach`, `MsgReceive` / `MsgReceivePulse`, `MsgSendPulse`: pulse notification and timer events [V].
- `timer_create` / `timer_settime` with a pulse `sigevent`: periodic loop [S, verify headers].
- `pthread_setschedparam` / `SchedSet`: priorities [U, verify].
- `shm_open` + `mmap`: ring buffer [U, POSIX].
- `clock_gettime(CLOCK_MONOTONIC)` or `ClockCycles()`: timestamps [S].
- `tracelogger -w` / `traceprinter`: kernel-trace evidence that `ctrl` preempts the others [V].

## Repository layout (target)
```
qnx-demo-recorder/
  LICENSE (Apache-2.0)  NOTICE  README.md  CODELAB.md
  docs/context/            (this folder)
  qnx/
    Makefile               (qcc -Vgcc_ntox86_64)
    common/record.h        (record + packet structs, shared with host via a generated .py)
    ctrl/ctrl.c
    recorder/recorder.c
    hog/hog.c
    image/                 (mkqnximage snippets)
  host/
    sim_server.py          (MuJoCo SO-101, UDP)
    demos.py               (scripted trajectories)
    linux_recorder.py      (baseline)
    export_lerobot.py
    export_mcap.py         (optional)
    report.py
    requirements.txt
  scripts/  (build.sh, deploy.sh, run_experiment.sh)
  evidence/ (uname.txt, build.log, results.md, trace_excerpt.txt, sample episodes)
  third_party/so101/       (MuJoCo Menagerie SO-101 model, Apache-2.0)
```

## Design decisions and rationale
- **UDP to the host sim:** QEMU user networking forwards ports. rt-arm proves this link works for a QNX-in-QEMU controller and MuJoCo [S].
- **Fixed 128-byte binary records:** cheap to write in the loop, trivial to parse in Python.
- **Shared memory plus pulse instead of `write()` through a resource manager:** avoids copying Last Second's architecture, and keeps the loop non-blocking.
- **Timing claims:** QEMU (TCG, no KVM in WSL) means timings are emulated. Only relative comparisons under the same conditions are claimed.
