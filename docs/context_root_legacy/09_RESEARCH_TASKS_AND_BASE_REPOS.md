# 09 — Research Tasks and GitHub Repos to Reuse or Adapt

## Decision: build our own repo, reuse components
No existing repo does what Demo Recorder does, so there is nothing to fork as a base. We create a **new repo** (`qnx-demo-recorder`, Apache-2.0) and pull in or adapt the parts below, with attribution in `NOTICE`. A new repo also keeps the "created during the submission period" rule simple.

## Components to reuse

| Need | Repo / resource | What to take | Licence | Verified? |
|---|---|---|---|---|
| SO-101 robot model | [google-deepmind/mujoco_menagerie `robotstudio_so101`](https://github.com/google-deepmind/mujoco_menagerie/tree/main/robotstudio_so101) | `so101.xml`, `scene.xml`, `scene_box.xml`, `assets/` (vendor into `third_party/so101/`) | Apache-2.0 | [V] README + file list; 6 position actuators with ctrl ranges (see 02) |
| Upstream SO-101 model | [TheRobotStudio/SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100/blob/main/Simulation/SO101/README.md) | Reference only (Menagerie is derived from it) | BSD-3-Clause [S] | Read LICENSE |
| Physics | [google-deepmind/mujoco](https://github.com/google-deepmind/mujoco) (`pip install mujoco`) | Python bindings, viewer | Apache-2.0 [S] | — |
| MuJoCo ↔ external controller over UDP | [MarcosOriolPago/mujoco-rampup](https://github.com/MarcosOriolPago/mujoco-rampup) [S] | Pattern for driving a MuJoCo model from an external program over UDP | **Licence unknown** | Read before copying; otherwise use it as a reference only |
| Same, Franka-specific | [TimSchneider42/franky-sim](https://github.com/TimSchneider42/franky-sim) [S] | Pattern: a server that speaks a network protocol and streams 1 kHz state from MuJoCo | Unknown | Reference only |
| QNX controller ↔ MuJoCo precedent | rt-arm ([Devpost](https://devpost.com/software/rt-arm)) [S] | Proves QNX-in-QEMU → host MuJoCo over UDP works | Unknown; repo URL not found | **Research task R1** |
| Dataset format | [huggingface/lerobot](https://github.com/huggingface/lerobot), [API docs](https://huggingface.co/docs/lerobot/main/en/api/datasets) | `LeRobotDataset.create / add_frame / save_episode / finalize` | Apache-2.0 [S] | API [V] |
| Example of writing a custom LeRobot dataset | [gist by lukicdarkoo](https://gist.github.com/lukicdarkoo/83b1060609804baab4e1c660ea158e2e) [S] | Feature dict layout | Gist (check) | Reference |
| MCAP (stretch) | [foxglove/mcap](https://github.com/foxglove/mcap) | Python writer on host; C++ header-only if building on QNX | MIT [S] | C++ README [V] |
| QNX setup on WSL2 | [dev.to tutorial](https://dev.to/adedayoke/run-qnx-80-on-windows-with-wsl2-and-capture-your-first-kernel-trace-5ekg) and [genryjiang/qnx-setup](https://github.com/genryjiang/qnx-setup) | Steps, sshd fix, run script | Check | Tutorial [V] |
| QNX project scaffold | [Rainboy12/qnxdev](https://github.com/Rainboy12/qnxdev) (`qnxdev scaffold`) [S] | Makefile / buildfile pattern (aarch64 by default) | Check | Optional |
| QNX hardware samples (future real-robot path) | [gitlab.com/qnx/projects/hardware-component-samples](https://gitlab.com/qnx/projects/hardware-component-samples) | I²C helpers for a later real SO-101 | Check | README [V] |
| QNX robot arm reference | [qnx/Baby-Robot-Arm-with-Gamepad-Control](https://github.com/qnx/Baby-Robot-Arm-with-Gamepad-Control) | QNX's own arm demo structure (ROS 2, PCA9685) | Check | README [V] |

## Research tasks (do in the new chat, in this order, time-boxed)
| ID | Task | Why | Time box |
|---|---|---|---|
| **R1** | Find the rt-arm GitHub repo (Devpost page "Try it out" link) and read its UDP protocol, sim script and licence | Fastest path to v0.1; avoid reinventing; credit it | 15 min |
| **R2** | Confirm the QNX 8.0 headers for `timer_create` with a pulse sigevent, `SchedSet`/`pthread_setschedparam`, `shm_open`. Use the installed SDP docs (`~/qnx800/...`) or qnx.com docs | Avoid wrong APIs | 15 min, after SDP install |
| **R3** | Read the licences of mujoco_menagerie `robotstudio_so101/LICENSE`, mujoco, lerobot and any repo we copy from | Rules §4: IP compliance | 10 min |
| **R4** | Check that the LeRobot `create()` feature dict accepts float32 state/action without video and how `task` is required; test on the host with dummy data | Exporter correctness | 20 min |
| **R5** | Check whether QEMU user networking under WSL2 lets the guest reach the host UDP server at `10.0.2.2` | v0.1 link | During v0.1 |
| **R6** | Re-run the duplicate search on 15 Dec: "QNX LeRobot", "QNX dataset recorder", "QNX MCAP", "QNX imitation learning" on Devpost and GitHub | Originality | 10 min |
| R7 (stretch) | Try compiling the MCAP C++ writer with `qcc` (lz4/zstd disabled) | Optional QNX-side MCAP | 30 min |

## What "change and rebuild" means here
We don't fork a project; we assemble one:
1. Create `qnx-demo-recorder` on GitHub (public, Apache-2.0).
2. Vendor the SO-101 model into `third_party/so101/` with its LICENSE.
3. Write `qnx/` and `host/` code ourselves, using the references above as patterns. Copy code only where the licence allows, with attribution.
4. Record every external source in `NOTICE` and the README "Prior art" section.
