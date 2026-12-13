# 01 — Vision, Aim and Goals

## One-line pitch
**Demo Recorder: robot-learning data you can trust, recorded by QNX.** A QNX 8.0 real-time controller drives a simulated robot arm. Every demonstration is recorded as a training-ready LeRobot dataset, with proof that each action is paired with the right observation.

## The problem
- Robots increasingly learn tasks by imitating human demonstrations. Tools like Hugging Face LeRobot train policies (ACT, Diffusion Policy, SmolVLA, π0) from recorded episodes [S].
- Each training sample pairs **what the robot was told to do (action)** with **what it sensed (observation)** at the same moment.
- If those two streams drift apart in time, or samples go missing when the computer is busy, the policy learns from wrong pairs. The dataset gives no sign of it.
- Dataset tools often leave timestamps and alignment implicit [S, RoboPipe on Devpost].
- Most demo recording today runs on general-purpose Linux in Python. Nothing guarantees timing when the machine is loaded [I].

## Why QNX
- QNX is a real-time microkernel OS. Separate processes, fixed priorities and kernel message passing let a control loop keep its timing while other work runs [V, QNX 8.0 docs].
- QNX is publicly positioning itself as the real-time foundation under "Physical AI". Its CES 2027 demos pair AI perception with real-time motion control, plus a "Physical AI Studio" with ROS 2 tools and simulators on QNX OS 8 [V, QNX press release 19 Nov 2026].
- QNX partners with Sift to stream QNX 8.0 telemetry for Physical AI [S, Business Wire 17 Sep 2026]. Real-world data from QNX systems is an area QNX cares about.

## Aim
Show that QNX 8.0 can be the trusted data path for robot learning: record demonstrations with a measured, published guarantee on alignment and completeness, and export them in the format the robot-learning community already uses.

## Vision (beyond the hackathon)
Any robot running QNX can produce training data whose timing quality is stated in the dataset itself. Each episode carries its drop count, alignment error and recording conditions, so ML teams can filter bad demos before training.

## Goals (hackathon scope)
1. **G-QNX:** a real QNX 8.0 program (in QEMU) runs a fixed-rate control loop that drives a simulated SO-101 arm in MuJoCo on the host.
2. **G-REC:** a separate, lower-priority QNX recorder captures every cycle's action and observation without slowing the loop.
3. **G-DATA:** a host tool converts the recording to a valid **LeRobot dataset**, plus an MCAP file for Foxglove (MCAP is optional; see 10).
4. **G-PROOF:** a measured comparison under CPU load. Record the same scripted demonstrations through QNX and through a plain Linux/Python recorder, then report:
   - missing samples;
   - action/observation misalignment;
   - loop jitter.
   All numbers are labelled as QEMU software-emulation results.
5. **G-QUALITY:** each exported episode includes a quality record (drops, max gap, alignment error), and the tool can reject episodes that fail a threshold.
6. **G-SHIP:** public repo, README with QNX evidence, video under 3 min, Devpost submission, and a codelab for the bonus prize.

## Non-goals
- Training a policy, or claiming a trained policy is better (no time to prove it).
- Real hardware, cameras, ROS 2, cloud upload.
- Safety or medical certification claims of any kind.
- Re-implementing Last Second's crash flight recorder (prior art, see 04).

## Users
- Robotics and ML engineers collecting imitation-learning demonstrations (LeRobot ecosystem, SO-101 arm users).
- QNX developers prototyping Physical AI before hardware exists.

## Success criteria (definition of done)
- [ ] `uname -a` from the QNX 8.0 guest committed as evidence.
- [ ] The arm in MuJoCo visibly follows commands sent by the QNX controller.
- [ ] At least 10 recorded episodes export to a LeRobot dataset that loads with `LeRobotDataset(...)`.
- [ ] A results table, QNX vs Linux recorder under load, idle and loaded, generated from committed raw data.
- [ ] Each episode has a quality record. A threshold filter demonstrably drops at least one bad episode.
- [ ] Repo public, Apache-2.0 licence visible in About, build/run instructions name the QNX version, target (QEMU x86_64) and toolchain.
- [ ] Video under 3:00 on YouTube (public), Devpost submitted before 15 Dec 18:00 IST.
