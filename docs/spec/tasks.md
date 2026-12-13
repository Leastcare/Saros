# Implementation Plan: Demo Recorder

## Overview

This plan covers milestones v0.1 (Link), v0.2 (Record), v0.3 (Dataset) and v0.4 (Proof). The v0.0 environment gate (QNX boot, SSH, hello world) is a prerequisite.

## Notes

- Tasks marked `*` are optional property-based or test tasks. Each property test maps one-to-one to a design property.
- Checkpoints are integration boundaries. Each one saves evidence to `evidence/` before the next milestone starts.
- Timing numbers come from QEMU software emulation and are labelled as such.

## Tasks

- [ ] 1. Repository skeleton and shared wire format
  - [ ] 1.1 Create repository layout, Apache-2.0 LICENSE, NOTICE, README skeleton, and vendor the SO-101 model into `third_party/so101/`
    - Create the directories from the architecture layout: `qnx/`, `host/`, `scripts/`, `evidence/`, `third_party/so101/`
    - Copy `so101.xml`, `scene.xml`, `scene_box.xml` and `assets/` from MuJoCo Menagerie `robotstudio_so101` with its LICENSE
    - _Requirements: 7.5, 7.6_
  - [ ] 1.2 Implement `host/wire.py` codecs for Record, State_Packet, Command_Packet and episode trailer
    - Use `RECORD_FMT = "<4Q2I18fI12x"`, `STATE_FMT = "<4sQQ18fII"`, `CMD_FMT = "<4sQQ6f"`, `TRAILER_FMT = "<4sIQ"`
    - Provide encode and decode functions and reject wrong magic values
    - _Requirements: 3.2, 1.9, 2.3_
  - [ ]* 1.3 Write property test for Record codec round trip
    - **Property 1: Record codec round trip**
    - **Validates: Requirements 3.2, 6.3**
    - Use Hypothesis, at least 100 examples
  - [ ]* 1.4 Write property test for packet codec and magic check
    - **Property 2: Packet codec and magic check**
    - **Validates: Requirements 1.9, 2.3**
    - Use Hypothesis, at least 100 examples

- [ ] 2. Host simulator and demonstration source
  - [ ] 2.1 Implement `host/demos.py` with scripted trajectories and the joint-limit table
    - Read `ctrlrange` values from the vendored MJCF at load time
    - _Requirements: 2.4_
  - [ ]* 2.2 Write property test for demo target bounds
    - **Property 9: Demo target bounds**
    - **Validates: Requirements 2.4**
    - Use Hypothesis, at least 100 examples
  - [ ] 2.3 Implement `host/sim_server.py`: load SO101_Model, UDP loop, step physics per Command_Packet, echo cycle and sim_step, send State_Packet
    - Ignore Command_Packets with a cycle lower than the last one applied
    - _Requirements: 2.1, 2.2, 2.3_
  - [ ] 2.4 Checkpoint: arm tracks a scripted demo from a Python test client
    - Confirm steady-state error is below 0.05 rad for each joint and save the log to `evidence/sim_track.log`
    - _Requirements: 2.5_

- [ ] 3. QNX controller link (v0.1)
  - [ ] 3.1 Create `qnx/common/record.h`, `qnx/common/joint_limits.h` and `qnx/common/clamp.h`
    - Define packed structs for Record, State_Packet and Command_Packet with `_Static_assert` on sizes 128, 100 and 44
    - Verify timer, scheduling and shared-memory signatures against the SDP headers before use (R2)
    - _Requirements: 1.6, 3.2_
  - [ ] 3.2 Build the clamp function as a host shared library for Python tests
    - Create `qnx/common/clamp.c` and a host build target that produces a `.so`
    - _Requirements: 1.6_
  - [ ]* 3.3 Write property test for joint clamp
    - **Property 8: Joint clamp**
    - **Validates: Requirements 1.6**
    - Call the shared library through `ctypes`, at least 100 examples
  - [ ] 3.4 Implement `qnx/ctrl/ctrl.c`: timer pulse loop, non-blocking UDP, state reuse with missed counter, magic check, clamp, Command_Packet send, error exit
    - Create the timer with a pulse sigevent and set SCHED_FIFO priority 50
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 1.7, 1.8, 1.9_
  - [ ] 3.5 Create `qnx/Makefile` for `ctrl` with `qcc -Vgcc_ntox86_64`
    - _Requirements: 7.1_
  - [ ] 3.6 Integration: run `ctrl` in QEMU against the host Simulator and confirm the arm follows the scripted trajectory
    - Confirm priority with `ps` or the scheduler report
    - _Requirements: 1.3, 2.5_
  - [ ] 3.7 Checkpoint v0.1: save the controller log CSV and the guest `uname -a` output to `evidence/`
    - _Requirements: 7.2_

- [ ] 4. Ring buffer and recorder (v0.2)
  - [ ] 4.1 Implement `qnx/common/ring.h`: single-producer, single-consumer shared-memory ring with 4096 slots and a drop counter
    - Use release and acquire atomics on `head` and `tail`
    - _Requirements: 3.1, 3.4, 3.5_
  - [ ]* 4.2 Write C host tests for ring empty, full, and wrap-around cases
    - _Requirements: 3.5_
  - [ ] 4.3 Extend `ctrl.c` to write one Record per cycle and send a non-blocking pulse to the recorder
    - Discard the Record and increment the drop counter when the ring is full
    - _Requirements: 3.1, 3.3_
  - [ ] 4.4 Implement `qnx/recorder/recorder.c`: pulse loop, ring drain, gap counting, episode start and end flags, trailer write
    - Run at SCHED_FIFO priority 20
    - _Requirements: 3.4, 3.6, 3.7, 3.8_
  - [ ] 4.5 Create `scripts/copy_episodes.sh` to copy episode files from the guest to `evidence/episodes/`
    - _Requirements: 7.3_
  - [ ] 4.6 Integration: record 10 episodes in QEMU and confirm the gap counter reports zero at idle
    - _Requirements: 3.1, 3.4, 3.9_
  - [ ] 4.7 Implement `host/episode.py`: `read_episode` validating size, Record magic and trailer, raising `EpisodeFormatError`
    - _Requirements: 4.1, 3.8_
  - [ ] 4.8 Checkpoint v0.2: commit the 10 raw episode files and the idle run log
    - _Requirements: 3.9_

- [ ] 5. LeRobot export, quality records and filter (v0.3)
  - [ ] 5.1 Implement `host/quality.py`: `compute_quality` and `is_rejected`
    - Dropped_Count = span minus count; Max_Gap from consecutive cycle differences; Alignment_Error = t_cycle_ns minus t_state_rx_ns
    - _Requirements: 5.2, 5.3, 5.4_
  - [ ]* 5.2 Write property test for gap accounting
    - **Property 3: Gap accounting**
    - **Validates: Requirements 3.6, 5.2**
    - Use Hypothesis, at least 100 examples
  - [ ]* 5.3 Write property test for alignment error statistics
    - **Property 4: Alignment error statistics**
    - **Validates: Requirements 5.2, 5.3**
    - Use Hypothesis, at least 100 examples
  - [ ]* 5.4 Write property test for threshold rejection
    - **Property 6: Threshold rejection**
    - **Validates: Requirements 5.4**
    - Use Hypothesis, at least 100 examples
  - [ ] 5.5 Implement `host/lerobot_writer.py` adapter and `host/export_lerobot.py`
    - Build one frame per Record, call `add_frame` with the task text, `save_episode` per episode, `finalize` once
    - Write a Quality_Record JSON per episode, with `qemu_emulation: true`
    - Skip and report episodes that raise `EpisodeFormatError`, and stop an episode on writer errors
    - _Requirements: 4.1, 4.5, 4.6, 5.1_
  - [ ]* 5.6 Write property test for export round trip and pairing
    - **Property 5: Export round trip and pairing**
    - **Validates: Requirements 4.1, 4.8**
    - Use a fake writer adapter, at least 100 examples
  - [ ] 5.7 Add the reject filter to export and an example test with a planted bad episode
    - _Requirements: 5.5, 5.6_
  - [ ]* 5.8 Write property test for filter exclusion idempotence
    - **Property 7: Filter exclusion is idempotent**
    - **Validates: Requirements 5.5**
    - Use Hypothesis, at least 100 examples
  - [ ] 5.9 Example tests for dataset schema: float32 arrays of length 6, joint names in metadata, task text on every frame
    - _Requirements: 4.2, 4.3, 4.4_
  - [ ] 5.10 Integration: load the exported dataset with `LeRobotDataset`
    - Use the real LeRobot install and the 10 committed episodes from 4.8
    - _Requirements: 4.7_
  - [ ] 5.11 Checkpoint v0.3: confirm the planted bad episode is dropped and the dataset loads
    - _Requirements: 5.5, 5.6_

- [ ] 6. Load generator, baseline and results (v0.4)
  - [ ] 6.1 Create `qnx/hog/hog.c`: busy loop at a configured priority for N seconds
    - _Requirements: 6.1_
  - [ ] 6.2 Implement `host/linux_recorder.py`: Python recorder pairing by wall-clock timestamps, writing the same Record format
    - _Requirements: 6.2, 6.3, 6.4_
  - [ ] 6.3 Create `scripts/run_experiment.sh` for idle and loaded conditions, QNX and Linux recorders
    - Save raw episodes, Quality_Records and console logs to `evidence/`
    - _Requirements: 6.1, 6.2, 7.3_
  - [ ] 6.4 Implement `host/report.py`: missing samples, Alignment_Error and loop jitter per recorder and condition, with the QEMU emulation label
    - Read only raw episode files from `evidence/`
    - _Requirements: 6.5, 6.6, 6.7_
  - [ ]* 6.5 Write example tests for report output
    - Check the emulation label is present and the table has one row per recorder and condition
    - _Requirements: 6.6, 6.7_
  - [ ] 6.6 Integration: run all four conditions and commit `evidence/results.md` with the raw data
    - _Requirements: 6.5, 7.3_
  - [ ] 6.7 Checkpoint v0.4: confirm results are generated from committed raw data only

- [ ] 7. Build and repository evidence
  - [ ] 7.1 Makefile target that builds `ctrl`, `recorder`, `hog` and the host test binary in one command
    - _Requirements: 7.1_
  - [ ] 7.2 Smoke checks: Apache-2.0 LICENSE and NOTICE present, README cites Last Second, rt-arm, LeRobot and MuJoCo Menagerie, README states QNX version, QEMU x86_64 target and qcc toolchain
    - _Requirements: 7.4, 7.5, 7.6_
  - [ ] 7.3 Final checkpoint: clean clone builds with the Makefile and reproduces the results table from committed data
    - _Requirements: 7.1, 7.3_

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1", "3.1"] },
    { "id": 2, "tasks": ["1.3", "1.4", "2.2", "2.3", "3.2", "4.1", "4.7", "6.1", "7.2"] },
    { "id": 3, "tasks": ["2.4", "3.3", "3.4", "4.2", "5.1", "6.2", "6.4"] },
    { "id": 4, "tasks": ["3.5", "4.3", "5.2", "5.3", "5.4", "5.5", "6.5"] },
    { "id": 5, "tasks": ["3.6", "4.4", "5.6", "5.7", "5.9"] },
    { "id": 6, "tasks": ["3.7", "4.5", "5.8", "7.1"] },
    { "id": 7, "tasks": ["4.6"] },
    { "id": 8, "tasks": ["4.8", "5.10", "6.3"] },
    { "id": 9, "tasks": ["5.11"] },
    { "id": 10, "tasks": ["6.6"] },
    { "id": 11, "tasks": ["6.7"] },
    { "id": 12, "tasks": ["7.3"] }
  ]
}
```
