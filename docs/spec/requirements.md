# Requirements Document

## Introduction

Demo Recorder records robot-learning demonstrations on QNX 8.0 and exports them as a LeRobot dataset. A QNX 8.0 real-time controller, running in QEMU x86_64, drives a simulated SO-101 robot arm in MuJoCo on the host over UDP. A lower-priority QNX recorder captures every control cycle. Each record pairs the action sent in that cycle with the observation the action was computed from. Host tools export the recording as a LeRobot dataset, attach a quality record to each episode, and reject episodes that fail a threshold. A measured comparison against a Linux/Python baseline recorder under CPU load provides the evidence.

This spec covers the MVP milestones v0.1 (link), v0.2 (record), v0.3 (dataset) and v0.4 (proof) from the project build plan. The v0.0 environment gate (QNX boot, SSH, hello world) is a prerequisite and is not specified here. The v0.5 ship items (README, codelab, video, Devpost text) are out of scope for this document.

Out of scope: policy training, real robot hardware, cameras or video, ROS 2, cloud upload, MCAP export, keyboard teleoperation, and any safety, medical or certification claim. All timing results come from QEMU software emulation, so only relative comparisons between recorders under the same conditions are claimed.

## Glossary

- **QNX_Controller**: The `ctrl` program on the QNX 8.0 guest. It runs a timer-driven control loop at high scheduling priority.
- **Recorder**: The `recorder` program on the QNX 8.0 guest. It runs at lower scheduling priority and drains the Ring_Buffer to episode files.
- **Load_Generator**: The `hog` program on the QNX 8.0 guest. It generates CPU load for experiments.
- **Simulator**: The `sim_server.py` host process. It steps a MuJoCo model of the SO-101 arm and exchanges UDP packets with the QNX_Controller.
- **SO101_Model**: The MuJoCo model of the SO-101 arm, vendored from MuJoCo Menagerie `robotstudio_so101` into `third_party/so101/`.
- **Demo_Source**: The component that produces scripted target joint trajectories for each episode.
- **State_Packet**: The UDP packet sent from the Simulator to the QNX_Controller. It carries magic `DRST`, sim_step, sim_time_ns, joint positions q[6], joint velocities qd[6], the demo target, episode_id and flags.
- **Command_Packet**: The UDP packet sent from the QNX_Controller to the Simulator. It carries magic `DRCM`, the cycle number, the echoed sim_step and cmd[6].
- **Cycle**: One iteration of the QNX_Controller control loop. Cycles are numbered from 0 with a 64-bit counter.
- **Ring_Buffer**: The fixed-capacity shared-memory queue between the QNX_Controller and the Recorder.
- **Record**: The fixed 128-byte record written once per Cycle. It holds cycle, t_cycle_ns, t_state_rx_ns, sim_step, episode_id, flags, obs_q[6], obs_qd[6], action[6] and loop_overrun_us.
- **Episode**: A contiguous sequence of Records from one start flag to one end flag, stored as one binary file `epNNN.bin`.
- **Dropped_Count**: The number of cycle numbers missing from an Episode, counted by the Recorder from gaps in cycle numbers, plus Records the QNX_Controller could not write because the Ring_Buffer was full.
- **Alignment_Error**: For one Record, t_cycle_ns minus t_state_rx_ns, in nanoseconds. It is the age of the observation at the time the action was computed.
- **Max_Gap**: The largest difference between consecutive cycle numbers in an Episode, minus one.
- **Quality_Record**: A JSON file per Episode holding Dropped_Count, Max_Gap, the maximum and mean Alignment_Error, and the run condition label.
- **Quality_Threshold**: A configured limit on Dropped_Count, Max_Gap or Alignment_Error. An Episode that exceeds any limit is rejected.
- **Export_Tool**: The host program `export_lerobot.py`. It converts Episodes into a LeRobot dataset and writes their Quality_Records.
- **LeRobot_Dataset**: A dataset written with the LeRobot `LeRobotDataset` API (`create`, `add_frame`, `save_episode`, `finalize`).
- **Baseline_Recorder**: The host program `linux_recorder.py`. It is a Python recorder that pairs samples by wall-clock timestamps and writes Records in the same format as the Recorder.
- **Report_Tool**: The host program `report.py`. It produces the results table from committed raw data.
- **Build**: The `make` command in `qnx/` that compiles the QNX programs with `qcc -Vgcc_ntox86_64`.
- **Evidence_Directory**: The `evidence/` directory in the repository, holding captured command output, build logs and results.
- **Repository**: The public `qnx-demo-recorder` Git repository.

## Requirements

### Requirement 1: Fixed-Rate Control Loop

**User Story:** As a QNX developer, I want a fixed-rate control loop on QNX, so that the arm receives commands on a steady schedule while other work runs.

#### Acceptance Criteria

1. WHEN the periodic timer of the QNX_Controller fires, THE QNX_Controller SHALL execute one Cycle.
2. THE QNX_Controller SHALL run its control loop at a configurable rate with a default of 100 Hz.
3. THE QNX_Controller SHALL run at a higher scheduling priority than the Recorder and the Load_Generator.
4. WHEN a State_Packet is available, THE QNX_Controller SHALL read it without blocking the Cycle.
5. IF no State_Packet arrives during a Cycle, THEN THE QNX_Controller SHALL reuse the most recent State_Packet and increment a missed-state counter.
6. THE QNX_Controller SHALL clamp every command to the SO101_Model joint limits before sending it.
7. WHEN a command is computed, THE QNX_Controller SHALL send a Command_Packet to the Simulator.
8. IF the QNX_Controller cannot open its UDP socket, THEN THE QNX_Controller SHALL print an error message and exit with a non-zero status.
9. IF a received State_Packet has a magic value other than `DRST`, THEN THE QNX_Controller SHALL discard the packet.

### Requirement 2: Simulated Arm Link

**User Story:** As a robotics engineer, I want a simulated SO-101 arm that follows the controller's commands, so that I can test the link before adding recording.

#### Acceptance Criteria

1. THE Simulator SHALL load the SO101_Model from the vendored MuJoCo Menagerie files.
2. WHEN a Command_Packet arrives, THE Simulator SHALL apply the commanded joint targets and advance the physics by one step.
3. WHEN the physics advances, THE Simulator SHALL send a State_Packet that contains the current sim_step, sim_time_ns and the Demo_Source target.
4. WHILE a scripted demonstration is running, THE Demo_Source SHALL produce target joint trajectories that stay within the SO101_Model joint limits.
5. WHILE a scripted demonstration is running, THE Simulator SHALL report joint positions that follow the commanded targets with a steady-state error below 0.05 rad for each joint.

### Requirement 3: Cycle Recording

**User Story:** As a robotics engineer, I want every control cycle recorded with its action and the observation it was computed from, so that each training sample is paired correctly.

#### Acceptance Criteria

1. WHEN a Cycle completes, THE QNX_Controller SHALL write one Record to the Ring_Buffer.
2. THE Record SHALL contain the cycle number, t_cycle_ns, t_state_rx_ns, the sim_step of the State_Packet used in that Cycle, the observation values obs_q and obs_qd, and the action sent in that Cycle.
3. WHEN a Record is written, THE QNX_Controller SHALL send a non-blocking pulse to the Recorder.
4. WHEN the Recorder receives a pulse, THE Recorder SHALL drain all unread Records from the Ring_Buffer into the current Episode file.
5. IF the Ring_Buffer is full, THEN THE QNX_Controller SHALL discard the new Record, increment its drop counter and continue the Cycle without blocking.
6. WHEN the Recorder finds a gap in consecutive cycle numbers, THE Recorder SHALL add the size of the gap to the Dropped_Count of the current Episode.
7. WHEN a Record carries the episode start flag, THE Recorder SHALL open a new Episode file named from its episode_id.
8. WHEN a Record carries the episode end flag, THE Recorder SHALL close the Episode file and write its Dropped_Count to the file's trailer.
9. WHILE the QNX_Controller runs at idle, THE Recorder SHALL report a Dropped_Count of zero for each Episode.

### Requirement 4: LeRobot Export

**User Story:** As an ML engineer, I want episodes exported as a LeRobot dataset, so that I can load them with the standard tools.

#### Acceptance Criteria

1. WHEN an Episode file is exported, THE Export_Tool SHALL write one LeRobot_Dataset frame for each Record in the Episode.
2. THE Export_Tool SHALL store each frame's action as a float32 array of length 6 and its observation.state as a float32 array of length 6.
3. THE Export_Tool SHALL store the six joint names in the dataset feature metadata.
4. THE Export_Tool SHALL set the task text on every frame.
5. WHEN all frames of an Episode have been added, THE Export_Tool SHALL call `save_episode` for that Episode.
6. WHEN all Episodes have been saved, THE Export_Tool SHALL call `finalize` on the LeRobot_Dataset.
7. THE Export_Tool SHALL write a LeRobot_Dataset that loads without error with `LeRobotDataset`.
8. WHEN an Episode is exported and then read back from the LeRobot_Dataset, THE Export_Tool SHALL produce action and observation values equal to the action and obs_q values in the source Records.

### Requirement 5: Episode Quality and Filtering

**User Story:** As an ML engineer, I want a quality record for each episode and a threshold filter, so that I can exclude bad demonstrations before training.

#### Acceptance Criteria

1. WHEN an Episode is exported, THE Export_Tool SHALL write a Quality_Record file for that Episode.
2. THE Quality_Record SHALL contain Dropped_Count, Max_Gap, the maximum Alignment_Error and the mean Alignment_Error for the Episode.
3. THE Export_Tool SHALL compute Alignment_Error for each Record as t_cycle_ns minus t_state_rx_ns.
4. WHEN an Episode exceeds any Quality_Threshold, THE Export_Tool SHALL mark the Episode as rejected in its Quality_Record.
5. WHERE the reject filter is enabled, THE Export_Tool SHALL leave rejected Episodes out of the LeRobot_Dataset.
6. WHEN the reject filter is run on a dataset that contains a planted bad Episode, THE Export_Tool SHALL reject that Episode.

### Requirement 6: Linux Baseline Comparison

**User Story:** As a QNX developer, I want a measured comparison against a Linux baseline under CPU load, so that the QNX recorder's results can be judged against a concrete alternative.

#### Acceptance Criteria

1. WHEN an experiment condition is set to loaded, THE Load_Generator SHALL keep the CPU busy for the full duration of the run.
2. THE Baseline_Recorder SHALL record the same scripted demonstrations that the QNX path records, under the same condition labels.
3. THE Baseline_Recorder SHALL write Records in the same binary format as the Recorder.
4. THE Baseline_Recorder SHALL pair each action with the observation from the same cycle using wall-clock timestamps.
5. WHEN an experiment run completes, THE Report_Tool SHALL produce a results table with missing samples, Alignment_Error and loop jitter for each recorder and condition.
6. THE Report_Tool SHALL compute every number from the raw Episode data committed in the Evidence_Directory.
7. THE Report_Tool SHALL label every results table as QEMU software-emulation results.

### Requirement 7: Build and Evidence

**User Story:** As a judge or reviewer, I want reproducible build steps and evidence from a real QNX 8.0 guest, so that I can verify the project runs on QNX.

#### Acceptance Criteria

1. WHEN the developer runs the Build, THE Build SHALL produce the `ctrl`, `recorder` and `hog` programs for the QNX 8.0 x86_64 target with one command.
2. WHEN the QNX guest is running, THE Repository SHALL contain the output of `uname -a` from that guest in the Evidence_Directory.
3. WHEN an experiment run completes, THE Repository SHALL contain the raw Episode files, Quality_Records and console logs for that run in the Evidence_Directory.
4. THE Repository SHALL state the QNX version, the QEMU x86_64 target and the qcc toolchain in its build instructions.
5. THE Repository SHALL include an Apache-2.0 licence file and a NOTICE file that lists every third-party source and its licence.
6. THE Repository SHALL cite Last Second, rt-arm, LeRobot and MuJoCo Menagerie in its README.
