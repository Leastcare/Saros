# SAROS

*Every Cycle. Every Action. Accounted For.*

SAROS is a fixed-rate robot controller on **QNX 8.0**. It is paired with a separate, lower-priority recorder that
captures every control cycle's action together with the exact observation it was computed from. The controller runs
in a QEMU x86_64 guest and drives a simulated **SO-101** arm in **MuJoCo** on the host over UDP. Host tools verify
every recording against the simulator's own logs, grade each episode, and export LeRobot datasets. A web dashboard
with a 3D digital twin lets anyone inspect the evidence cycle by cycle.

> Simulation only. QNX timing comes from QEMU TCG software emulation under WSL2. No physical robot or physical QNX
> hardware was used, and no real-time, safety or certification claim is made.

## Contents

[Problem and objectives](#problem-and-objectives) · [Dashboard](#dashboard-preview) · [Architecture](#system-architecture) ·
[Implementation](#technical-implementation) · [Walkthrough](#dashboard-walkthrough) · [Results](#verified-results) ·
[Integrity and fault testing](#integrity-and-fault-testing) · [Dataset export](#dataset-export) ·
[Local development](#local-development) · [Deployment](#deployment) · [Privacy and security](#privacy-and-security) ·
[Limitations](#limitations-and-future-work) · [Repository](#repository-structure) · [Testing](#testing-and-verification) ·
[Reproducing the QNX experiments](#reproducing-the-qnx-experiments) · [Licence](#licence-and-acknowledgements)

## Problem and objectives

Robot-learning datasets are only as good as the pairing between what a robot saw and what it did. A recorder that
blocks the control loop changes the behaviour it is recording. A recorder that silently drops or reorders samples
teaches a policy the wrong observation→action mapping, and nothing in the dataset reveals it.

SAROS sets out to show, with evidence that can be checked, that:

1. a control loop at a 100 Hz target can publish one record per cycle **without ever waiting** for the recorder;
2. every recorded action is **bit-exactly paired** with the observation it was computed from, labelled by simulator step;
3. every loss is **counted and provable** (sequence numbers, CRC-32, trailer accounting), never silent;
4. unreliable data is **detected and rejected** before it reaches a dataset;
5. the recording architecture's **timing cost** can be measured against a comparable Linux/Python baseline.

**Main contribution:** a QNX recording architecture with a shared-memory SPSC ring, non-blocking `MsgSendPulse`
notification and a lower-priority writer. It comes with an independent verification chain, from guest file to
simulator log to episode quality to LeRobot export, and a dashboard that exposes that chain to inspection.

## Dashboard preview

Screenshots were taken from the production build with the backend in public demo mode, using packaged data
(1600×900, headless Chromium).

| | |
|---|---|
| ![Mission Control](docs/screenshots/01_mission_control.png) **Mission Control:** the SO-101 twin replays the stalled-recorder run; controller, recorder and integrity state around it | ![Robot Lab](docs/screenshots/02_robot_lab.png) **Robot Lab:** joints against their limits, the record behind the pose, and the replay transport |
| ![Recorder ledger](docs/screenshots/03_recorder_ledger.png) **Recorder:** data path with the file's real counters | ![Integrity proof](docs/screenshots/04_integrity_proof.png) **Integrity proof:** one control cycle, every check |
| ![Dataset](docs/screenshots/06_dataset.png) **Dataset:** per-episode quality decisions and LeRobot validation | ![Benchmark](docs/screenshots/07_benchmark.png) **Benchmark:** QNX vs Linux/Python, recomputed from raw periods |
| ![Recorder isolation](docs/screenshots/08_recorder_isolation.png) **Recorder isolation:** recorder off vs on, same platform and load | ![Fault lab](docs/screenshots/05_fault_lab.png) **Fault lab:** five injected faults, all detected by the real validators (full page) |

## System architecture

```mermaid
flowchart LR
  subgraph HOST["Ubuntu 24.04 host (WSL2)"]
    SIM["MuJoCo SO-101<br/>sim_server<br/>5 ms step ×2, lockstep"]
    SLOG[("sim_state.csv<br/>sim_cmd.csv")]
    VER["verify_run / verify_rec<br/>independent checks"]
    QUAL["saros.quality<br/>per-episode ACCEPT / REJECT"]
    EXP["export_lerobot +<br/>validate_lerobot"]
    DASH["Dashboard API (FastAPI)<br/>+ React / 3D twin"]
  end
  subgraph GUEST["QNX 8.0 guest (QEMU TCG)"]
    CTRL["saros-ctrl<br/>SCHED_FIFO 50<br/>100 Hz timer pulse"]
    RING[["shared-memory<br/>SPSC ring (1024 × 168 B)"]]
    REC["saros-rec<br/>SCHED_FIFO 20"]
    FILE[("recorder file<br/>CRC-32 per record,<br/>trailer accounting")]
  end
  SIM -- "SRST state 100 B (UDP)" --> CTRL
  CTRL -- "SRCM action 64 B (UDP)" --> SIM
  CTRL -- "push (never blocks)" --> RING
  CTRL -. "MsgSendPulse (non-blocking)" .-> REC
  RING --> REC --> FILE
  SIM --> SLOG
  FILE -- "downloaded over serial" --> VER
  SLOG --> VER
  FILE --> QUAL --> EXP
  FILE --> DASH
  SLOG --> DASH
  QUAL --> DASH
```

| Component | Responsibility |
|---|---|
| `sim_server` (host, Python + MuJoCo 4.1.0) | Steps the SO-101 model, sends the state (joint q, qd, scripted target, sim step) and advances only when a valid action arrives |
| `saros-ctrl` (QNX, C) | Periodic timer-pulse loop at SCHED_FIFO 50. Reads the newest state, rejects non-finite targets, clamps to the SO-101 limits, sends the action with its cycle number and the sim step it used, and verifies its own priority after every pulse |
| SPSC ring (`qnx/common/saros_ring.c`) | Shared-memory single-producer/single-consumer ring. A full ring drops the record and counts it, so the controller never waits |
| `MsgSendPulse` | Non-blocking wake-up of the recorder |
| `saros-rec` (QNX, C) | Lower-priority (FIFO 20) writer. Drains the ring, does all file I/O, writes a trailer with every counter and a whole-file CRC-32 |
| `verify_rec` / `verify_run` | Compare the guest recording and controller behaviour with the simulator's independent logs (checks R1–R8, P1–P6) |
| `saros.quality` | Grades each simulator episode: missing records, CRC, pairing, non-finite values, limits, timestamps, completeness |
| `export_lerobot` / `validate_lerobot` | Write accepted and rejected episodes as LeRobot v3.0 datasets and read them back with LeRobot |
| Dashboard | Read-only API over those outputs, plus a browser UI and the 3D twin |

Deployment architecture (prepared, **not deployed**; see [Deployment](#deployment)):

```mermaid
flowchart LR
  V(["Visitor"]) --> FE["Vercel<br/>static React build"]
  FE -- "HTTPS GET, CORS (exact origin)" --> BE["Render, Docker<br/>FastAPI, SAROS_DEPLOYMENT_MODE=demo<br/>read-only, non-root"]
  BE --> D[("Curated demo data<br/>227 files, SHA-256 manifest")]
```

## Technical implementation

- **Control loop.**
  - `saros-ctrl` arms a periodic QNX timer that delivers a pulse every 10 ms (100 Hz target).
  - Each cycle it takes the newest state packet. It sends one action carrying `cycle`, `echo_sim_step` (the state it used), `t_cycle_ns` (its own `CLOCK_MONOTONIC`) and the clamped command.
  - The simulator applies an action only if it is valid, so the two stay in lockstep.
- **Scheduling.** The controller runs at SCHED_FIFO 50 and checks its policy and priority after every pulse; exit code 3 means the check failed. The recorder runs at FIFO 20, the load generator at 10.
- **Wire format.** SRST is the 100-byte state packet and SRCM the 64-byte action packet. They are little-endian and byte-compatible between C and Python (2502 C checks, property tests in Python).
- **Recording.**
  - Each action produces a 168-byte record: `seq`, cycle, echo sim step, timestamps, the full observation (q, qd, target, episode, flags), the action, filter result, overrun, missed states and CRC-32.
  - The controller pushes the record into the ring and sends a pulse; both return immediately.
  - Sequence numbers make every drop visible: the gaps must equal the producer's `dropped_full` counter.
- **Verification.**
  - `verify_rec` checks file structure and CRC (R1–R2), loss accounting (R3) and completeness (R4).
  - It checks that each action equals the command the simulator applied (R5) and that each observation equals the state the simulator sent at `echo_sim_step` (R6, q/qd within 1 float32 ulp).
  - It also checks ordering (R7) and the guest summaries (R8).
- **Episode quality.** `saros.quality` applies configurable thresholds per simulator episode (default: zero tolerance) and records the reasons for each decision. Rejected episodes are kept, not deleted.
- **Dashboard.**
  - Backend: FastAPI over the existing parsers, with no second implementation of any check.
  - Frontend: React 19, TypeScript, Vite and Tailwind v4.
  - 3D twin: three.js and React Three Fiber. It is built from the same MJCF the simulator runs; a test compares every body frame with MuJoCo's own forward kinematics (max error < 1e-9 m). It is posed only from recorded or logged joint values; between two real samples the motion is interpolated, and across missing records it holds still.

## Dashboard walkthrough

The five modules are reached from the top bar (keys 1–5). Every value carries a provenance stamp: `LIVE`, `RECORDED`,
`GENERATED`, `OFFLINE` or `ERROR`.

1. **Mission Control.**
   - The twin, full screen, replays a recorded run.
   - Around it: link state (adapter, QNX guest, simulator, UDP port), control loop (controller, target and measured rate, scheduling), recorder counters (recorded, dropped, CRC errors, sequence gaps) and integrity (file gate, pairing, verify_rec).
   - The transport plays, pauses, steps and scrubs the replay; missing-record windows are amber.
2. **Robot Lab.**
   - Choose a recorder file (pose = the observation each cycle used) or a simulator log.
   - Joints are shown against their limits with q, target and action. The record behind the current pose links to the integrity proof.
   - Also: seek by cycle or sim step, 0.25–10× speed, camera presets, a target ghost, joint dials and a movement-history chart.
   - Host-only runs can be started in local mode only.
3. **Recorder.**
   - **Ledger:** the data path with the file's real counters, the sequence timeline and a filterable record table.
   - **Integrity proof:** one cycle in full detail (see below).
   - **Fault lab:** controlled faults injected into isolated copies (see below).
4. **Dataset.** LeRobot exports and quality sets, the episode band and table with reasons, an episode inspector with each metric against its threshold, the LeRobot schema, validation results V1–V6 and the files.
5. **Benchmark.**
   - **Laboratory:** QNX vs Linux/Python in four configurations, recomputed from the raw periods, with distributions, repeatability, a run table and a matrix.
   - **Recorder isolation:** recorder off vs on for the same platform and load, plus publish cost, drops and ring statistics.

## Verified results

All values below come from the evidence in this repository. The dashboard recomputes them from raw files.

**Recorder (Phase 2, QNX guest, 100 Hz, 60 s)**

| Run | Records | Dropped (counted) | CRC errors | Sequence gaps | Pairing | verify_rec |
|---|---|---|---|---|---|---|
| `run2` (normal) | 5,999 | 0 | 0 | 0 | exact (bit-exact action, observation ≤ 1 ulp) | PASS |
| `run3_stall` (recorder deliberately stalled) | 5,759 | 240 | 0 | 1 gap · 240 records | exact | PASS (every drop accounted) |

**Dataset (Phase 3, LeRobot 0.7.1, format v3.0)**

| Source | Accepted | Rejected | Reasons for rejection | LeRobot validation |
|---|---|---|---|---|
| `run2` | 4 episodes · 5,840 frames | 1 · 159 frames | last episode incomplete (no EPISODE_END) | accepted PASS, rejected PASS |
| `run3_stall` | 3 · 4,380 frames | 2 · 1,379 frames | 240 missing records; incomplete last episode | accepted PASS, rejected PASS |
| `run2` with one flipped bit | none | none | file CRC-32 mismatch: no dataset is written | n/a |

**Benchmark (Phase 4).** 24 runs: 2 platforms × 4 configurations × 3 repeats, 60 s each, 143,951 measured loop
periods. Each controller is timed on its own `CLOCK_MONOTONIC`, and the two clocks are never combined. A **missed
cycle** is a period longer than 11 ms (1.1 × the 10 ms nominal period).

| Configuration (mean of 3 runs) | QNX missed | Python missed | QNX p99 | Python p99 | QNX max | Python max |
|---|---|---|---|---|---|---|
| c1 quiet · recorder off | 0.061 % | 0.044 % | 10.377 ms | 10.518 ms | 14.14 ms | 23.20 ms |
| c2 quiet · recorder on | 0.039 % | 0.028 % | 10.364 ms | 10.536 ms | 16.64 ms | 15.88 ms |
| c3 CPU load · recorder off | 0.206 % | 0.361 % | 10.337 ms | 10.386 ms | 20.74 ms | 19.36 ms |
| c4 CPU load · recorder on | **0.156 %** | **1.417 %** | 10.288 ms | 11.997 ms | 24.04 ms | 19.94 ms |

- **Recorder runs.** All 12 recorder-on runs passed integrity and the independent pairing check, with **0 dropped records** (17,996–17,997 written per configuration).
- **Publish cost** (mean per cycle, the controller's own clock): QNX 39.4–60.2 µs, Python 76.1–122.3 µs.
- **Recorder on vs off, same platform and load.**
  - **Missed cycles:** the only change outside the run-to-run spread is Python under load, +1.056 percentage points (c3 → c4). The Python p99 also rose by 1.611 ms there.
  - **QNX:** missed-cycle changes stay within the spread. Two QNX timing changes fall outside it but are small: the mean period +0.0008 ms (quiet) and p99 −0.049 ms (under load).

How to read these numbers:
- The QNX side ran in **QEMU TCG software emulation** under WSL2 and is compared with a native Linux process.
- The Linux/Python baseline had **no real-time priority** (SCHED_OTHER, no root), while QNX used SCHED_FIFO.
- The loads differ: 2 guest workers at about 65 % busy versus 12 host workers at about 74 %.
- There were 3 repeats per configuration on one machine; the exact Mann-Whitney U test cannot reach p < 0.10.
- The results describe the tested configurations only. They do **not** establish that QNX is generally faster or better, or anything about QNX on physical hardware.
- QNX CPU figures from `pidin times` are not reliable.
- Full method: [`evidence/v0.4/REPORT.md`](evidence/v0.4/REPORT.md).

**Other verified results**

| Check | Result |
|---|---|
| Fault lab (Phase 5): 5 faults injected into isolated copies of `run2` | 5 / 5 detected by both validators; control copy PASS; source SHA-256 unchanged |
| I5 QNX `saros-ctrl` vs MuJoCo, 100 Hz, 60 s | verify_run P1–P6 PASS; 6000/6000 priority checks at SCHED_FIFO 50 |
| C unit tests | wire 2502/2502, clamp 161/161, ring 94/94 |
| Python tests | host 56 passed, LeRobot 9 passed, dashboard 48 passed |

## Integrity and fault testing

The **integrity proof** (Recorder › integrity proof) shows one control cycle:
- cycle ID, simulator step, sequence number, controller time and observation sim time;
- the observation received and the action generated, with clamp(target) beside it.

It then lists every check with its verdict and the validator rule it comes from:
- record CRC-32;
- sequence continuity;
- whether the observation's sim time, episode and flags agree with its step label;
- the action–observation pairing rule;
- ordering and finite values;
- the file gate;
- where simulator logs exist, the independent per-record verify_rec R5/R6 comparison.

The verdict is PASS or FAIL with a plain reason, such as "FAIL: Sequence gap: 240 record(s) missing before seq 2331". The
per-record rules are the per-record form of `saros.quality`. A test proves that their counts equal `saros.quality`'s
own counts per episode on real and tampered recordings.

The **fault lab** (Recorder › fault lab) copies a clean recording, injects one fault per copy, then runs the real
`python -m saros.quality` and `python -m saros.verify_rec`:

| Scenario | Injection | Detected by (validator output) |
|---|---|---|
| Missing record | record k removed; trailer `records_written` rewritten to match | quality: loss accounting does not close, episode REJECT; verify_rec R3, R4, R8 |
| CRC corruption | one bit of record k's observation flipped; CRCs left unchanged | quality: file CRC-32 mismatch, bad CRC record; verify_rec R1, R2 |
| Sequence-number gap | sequence numbers from k shifted by +3 (CRCs recomputed) | quality: 3 missing records, episode REJECT; verify_rec R3 |
| Recorder interruption | file ends after record k−1 with no trailer | quality: missing trailer, every episode REJECT; verify_rec R1, R3, R8 |
| Delayed / mismatched observation | record k carries the previous step's observation under its own step label | quality: pairing error, episode REJECT; verify_rec R6 |

- **"Detected"** means a validator's own output failed. A crashed validator would be reported as an error, not as a detection.
- **Control copy.** An unmodified copy goes through the same pipeline and passes.
- **Isolation.** Faults are written only to copies. In local mode they go in `dashboard/var/faults/`. The public demo shows a pre-generated session from `deploy/demo_generated/` and cannot run new faults.
- **Late but labelled observations are not faults.** A correctly labelled late observation (lag > 1) is valid SAROS behaviour, so it is not injected.

## Dataset export

- **Grading.** `saros.quality` writes one JSON report per simulator episode. Each records the frame count (recorded vs expected), missing records, CRC, pairing, non-finite values, joint limits, timestamp order and completeness (EPISODE_START / EPISODE_END), with ACCEPT or REJECT and the reasons.
- **Export.** `saros.export_lerobot` writes accepted and rejected episodes as separate LeRobot v3.0 datasets at 100 fps, using LeRobot 0.7.1's own writer.
  - Each frame holds `observation.state` (q, qd, target), `action`, timestamps and the SAROS cycle and sim step.
  - A recording that fails the file gate produces no dataset at all.
- **Validation.** `saros.validate_lerobot` loads each dataset with `LeRobotDataset` and compares every frame with the recording (checks V1–V6). Repeated exports are byte-identical.

## Local development

Verified on Windows 11 + WSL2 Ubuntu 24.04.5 with Python 3.12.3 and Node 26.15.0 (any Node ≥ 20 should work). The
QNX steps additionally need QNX SDP 8.0 and QEMU (see [Reproducing the QNX experiments](#reproducing-the-qnx-experiments)).
The dashboard does not need them: it reads the evidence in this repository.

```bash
git clone https://github.com/Leastcare/Saros.git ~/saros && cd ~/saros
git checkout phase4-benchmark
# SAROS host tools (simulator, verification, quality)
python3 -m venv ~/saros-venv && ~/saros-venv/bin/pip install -r host/requirements.txt
# dashboard backend (separate venv)
python3 -m venv ~/dash-venv && ~/dash-venv/bin/pip install -r dashboard/backend/requirements.txt
# dashboard frontend
cd dashboard/frontend && npm ci && cd ../..
# start: builds the UI on first run, then serves UI + API on http://127.0.0.1:8765
bash dashboard/run.sh            # --build to rebuild the UI, --dev for Vite on :5173
```

Local mode can start host-only runs, quality and export jobs, and fault-lab runs. All of them write only into the
git-ignored `dashboard/var/`. LeRobot export needs `~/lerobot-venv` (see [Phase 3](#dataset-export-and-quality-v03)).

Tests:

```bash
make -C qnx test                                                        # C: wire, clamp, ring
~/saros-venv/bin/python -m pytest -q -p no:cacheprovider host/tests     # host Python
PYTHONPATH=host ~/lerobot-venv/bin/python -m pytest -q host/tests_lerobot
cd dashboard/backend && ~/dash-venv/bin/python -m pytest -q tests        # API, model FK, integrity, faults, isolation, demo mode
cd ../frontend && npm run build                                          # strict TypeScript + production build
```

Run the public demo backend locally:

```bash
docker build -t saros-api .
docker run --rm -p 10000:10000 -e SAROS_CORS_ORIGINS=http://127.0.0.1:4173 saros-api   # http://127.0.0.1:10000/api/health
```

## Deployment

**Not deployed yet.** The repository is prepared for a split deployment, with the React frontend on Vercel and the
FastAPI backend on Render using Docker. Step-by-step settings, environment variables and the order of operations are
in [`deploy/README.md`](deploy/README.md). Summary:

| | Vercel (frontend) | Render (backend) |
|---|---|---|
| Source | root directory `dashboard/frontend` | repository root, `Dockerfile` |
| Build | `npm ci`, `npm run build` → `dist` | Docker; demo data built and checksummed inside the image |
| Configuration | `VITE_API_BASE_URL=https://<render-service>.onrender.com` | `SAROS_DEPLOYMENT_MODE=demo`, `SAROS_CORS_ORIGINS=https://<vercel-project>.vercel.app` |
| Health / routing | SPA fallback in `vercel.json` | `GET /api/health`, listens on `0.0.0.0:$PORT` |

## Privacy and security

- **Read-only public demo.**
  - The backend refuses every non-GET request with **403**, whatever the UI does.
  - No process is started, and the host is never inspected.
  - Only files in `deploy/demo_manifest.json` can be read; path traversal, absolute paths and unlisted files are refused.
  - Error messages carry no server paths; API docs and the browser test hook are disabled.
- **CORS** allows only the configured exact origins, read methods only, without credentials. Wildcards are refused.
- **No secrets.** None are needed or stored. `.env` files are git-ignored, and only `.env.example` files with placeholders are committed. `VITE_API_BASE_URL` is public by design.
- **Packaged data.** The packaged evidence is genuine. The only change is that the host home-directory prefix is redacted in 9 JSON metadata files; this is recorded in the manifest and proven by a test.
- **Historical evidence logs** in `evidence/` are kept unmodified as experiment records. They contain the developer's local Linux username in file paths, the GitHub no-reply commit address, QEMU user-network addresses (`10.0.2.x`), and the documented default passwords of the throwaway QNX evaluation guest image. They contain no credentials for any reachable system, and none of these files is served by the public demo.

## Limitations and future work

- **Platform.**
  - QNX ran under QEMU TCG on WSL2 (no KVM), with no physical QNX target and no physical robot. Timing reflects the emulator on a shared host.
  - SSH to the guest does not work with QEMU 8.2.2 `--cpu max` (a guest `sshd` crash, likely a QEMU decoder bug fixed in QEMU 10.1); the serial console is used instead.
- **Live dashboard.** Live mode was tested only with the host-only `fake_ctrl` run. A live QNX run, with QEMU running while the dashboard is open, has **not been tested**. A QNX guest recorder file becomes visible only after it is downloaded.
- **Benchmark.**
  - Emulated guest vs native process, unequal scheduling privileges, unequal loads, 3 repeats, one machine.
  - Ring occupancy over time and total system CPU, memory, bandwidth and storage overhead were not measured. The dashboard labels them unavailable; `max_batch` is the only related value.
- **QNX controller log.** The controller keeps no per-cycle log, so for QNX runs `verify_run`'s two-sided echo check is derived from the simulator's packet log, and the recorder file is the independent guest-side record.
- **Demo.** The public demo serves a curated subset (4 runs, 18 recordings). The 3D model downloads about 16 MB of meshes (gzip-compressed) and needs a GPU-backed browser for smooth replay.
- **Future work.** Physical QNX hardware and a real SO-101, a ring-occupancy log, KVM or hardware timing, more repeats, and a loading screen for the 3D model.

## Repository structure

```
qnx/                 C sources for QNX and host tests
  common/            wire format, clamp/filter, SPSC ring
  ctrl/  rec/        saros-ctrl, saros-rec
  tests/  tools/     test_wire / test_clamp / test_ring, probes, load generator
host/saros/          simulator, fake/py controllers, py recorder, verify_run, verify_rec, quality, LeRobot export/validate
host/tests*/         pytest suites
dashboard/
  backend/saros_dash FastAPI adapter (read-only; demo mode)          backend/tests  API + demo-mode tests
  frontend/          React + TypeScript + Vite; src/twin = 3D SO-101   vercel.json, .env.example
  run.sh             local launcher
deploy/              demo data builder + manifest, pre-generated fault results, deployment guide
Dockerfile  render.yaml  .dockerignore  .env.example                 backend deployment
evidence/v0.0–v0.4/  logs, recordings and reports of every phase (never modified)
scripts/  tools/     run/boot/deploy scripts, serial-console tool, negative-control tamper tool
third_party/so101/   MuJoCo Menagerie SO-101 (Apache-2.0, vendored unmodified)
docs/                planning documents, spec, dashboard screenshots
```

## Testing and verification

These were executed for this revision on the machine above:

| Suite | Result |
|---|---|
| C unit tests (`make -C qnx test`) | 2502 / 161 / 94 checks, 0 failures |
| Host pytest / LeRobot pytest | 56 passed / 9 passed |
| Dashboard backend pytest (local mode + a real demo-mode server process) | 48 passed |
| Browser tests, local mode: integrity proof, fault lab, isolation | 19 / 19 |
| Browser tests, 3D twin: FK vs MuJoCo, mouse controls, replay, gaps, adapter down | 22 / 22 |
| All modules and new views at 1920×1080, 1600×900, 1366×768, 1280×720 | no overflow, no console errors (one third-party deprecation warning) |
| Docker image build and container run (`--read-only` root filesystem) | built, healthy, runs as uid 10001, one process |
| Production-like integration: static build calling the container cross-origin | 20 / 20 (5 modules, 3 features, 14 meshes, 403 on writes, no test hook, backend-down state) |
| Evidence checksums before vs after | 1232 / 1232 files unchanged |

Vercel and Render themselves were not exercised: no service has been created.

## Reproducing the QNX experiments

The commands below are the verified procedure, kept from earlier phases.

<details>
<summary><b>Build and run (v0.1): toolchain, QNX image, I1/I5 runs</b></summary>

### Target platform and toolchain

| Item | Value |
|---|---|
| QNX | QNX SDP 8.0 (QNX Everywhere, non-commercial licence) |
| Target | QEMU x86_64 guest built with `mkqnximage --type=qemu --arch=x86_64` |
| Toolchain | `qcc -Vgcc_ntox86_64` (GCC 12.2.0) |
| Host | Windows 11 + WSL2, Ubuntu 24.04.5 LTS |
| Emulator | QEMU 8.2.2, TCG software emulation (no KVM) |

These instructions describe the setup SAROS v0.1 was verified on: one Windows 11 machine with WSL2 `Ubuntu-24.04`.
Other hosts have not been tested. The scripts are not marked executable, so run them with `bash`. They assume these
fixed paths: repository `~/saros`, QNX SDP `~/qnx800`, Python venv `~/saros-venv`, VM working copy `~/qnxvm_v01`.

The blocks marked "readme-check" were extracted from this file and run unchanged on 13 Dec 2026, apart from the run
tag. The output is in `evidence/v0.1/step9_final/readme_check_attempt2/`.

#### 1. One-time prerequisites

| Item | Version used | How it was installed | Evidence |
|---|---|---|---|
| Windows 11 + WSL2 distro `Ubuntu-24.04` | Ubuntu 24.04.5 LTS | Existing | `evidence/v0.0/INDEX.md` |
| Host packages | QEMU 8.2.2, gcc 13.3.0, make 4.3, git 2.43.0, Python 3.12.3 | `sudo apt install qemu-system-x86 bridge-utils build-essential python3-venv python3-pip git` | `evidence/v0.0/install_logs/apt_install.log` |
| `libsecret-1-0` | 0.21.4-1build3 | `sudo apt install libsecret-1-0` (QNX Software Center credential plugin) | `evidence/v0.0/install_logs/apt_libsecret.log` |
| QNX SDP 8.0 | `~/qnx800`, QNX Software Center 2.0.4 | Needs a myQNX account and a free non-commercial licence | `evidence/v0.0/INDEX.md` |
| Python packages | mujoco 4.1.0, numpy 2.5.5, pytest 9.2.0, hypothesis 6.173.2 | `host/requirements.txt` | `evidence/v0.1/step5_model/` |

```bash
python3 -m venv ~/saros-venv
~/saros-venv/bin/pip install -r ~/saros/host/requirements.txt
mkdir ~/qnxvm && cd ~/qnxvm
source ~/qnx800/qnxsdp-env.sh
mkqnximage --type=qemu --arch=x86_64 --ssh-ident=$HOME/.ssh/id_ed25519.pub --hostname=qnxdr --ram=1G --cpu=2 --noprompt --build
mkdir ~/qnxvm_pristine
cp -p ~/qnxvm/output/ifs.bin ~/qnxvm/output/disk-qemu ~/qnxvm/output/disk-qemu.vmdk ~/qnxvm_pristine/
( cd ~/qnxvm_pristine && sha256sum ifs.bin disk-qemu disk-qemu.vmdk > SHA256SUMS )
bash ~/saros/scripts/vm_prepare_v01.sh
```

#### 2. Host build, unit tests and the host-only loop test (I1)

<!-- readme-check -->
```bash
cd ~/saros
T=demo1   # pick a new run tag; the scripts refuse to overwrite an existing run
make -C qnx clean test
( cd host && ~/saros-venv/bin/python -m pytest -q -p no:cacheprovider tests )
bash scripts/run_i1.sh "$T"
```

`run_i1.sh` runs the MuJoCo simulator against `fake_ctrl.py` (a host controller using the same C filter) at 100 Hz for
60 s and should end with `Overall: PASS`. (In step 9 the host suite had 34 tests; it now has 56.)

#### 3. Build `saros-ctrl` for QNX

<!-- readme-check -->
```bash
source ~/qnx800/qnxsdp-env.sh
make -C qnx ctrl-qnx
mkdir -p qnx/build/upload
ntox86_64-strip -o qnx/build/upload/saros-ctrl qnx/build/qnx/saros-ctrl
sha256sum qnx/build/qnx/saros-ctrl qnx/build/upload/saros-ctrl
```

The build uses `-Wall -Wextra -Werror` and links `-lsocket -lm` (QNX `isfinite()` calls `__isfinitef` in `libm.so.3`).

#### 4. Boot the QNX guest

<!-- readme-check -->
```bash
nohup bash scripts/vm_boot.sh ~/qnxvm_v01 "$T" > "runs/vm_boot_$T.out" 2>&1 &
timeout 600 bash -c "until grep -q 'Startup complete' runs/console_$T.log 2>/dev/null; do sleep 5; done"
```

QEMU 8.2.2 TCG `--cpu max`, 2 vCPUs, 1 GB, user-mode networking; the serial console is the Unix socket
`runs/serial_<tag>.sock` (mode 600). The guest reaches the host as `10.0.2.2`.

#### 5. Deploy over the serial console

<!-- readme-check -->
```bash
printf 'mkdir -p /data/home/root/saros\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/mkdir_$T.log"
python3 tools/qnx_serial.py put --sock "runs/serial_$T.sock" --log "runs/put_$T.log" qnx/build/upload/saros-ctrl /data/home/root/saros/saros-ctrl-v01
```

#### 6. Run QNX `saros-ctrl` against the MuJoCo SO-101 (I5)

<!-- readme-check -->
```bash
mkdir -p "runs/$T"
( cd host && exec ~/saros-venv/bin/python -m saros.sim_server --port 50000 --duration 120 --idle-timeout 40 --out "../runs/$T/sim" > "../runs/$T/sim_server.log" 2>&1 ) &
SIM=$!
until ss -lun | grep -q '127.0.0.1:50000 '; do sleep 0.2; done
printf '@120 /data/home/root/saros/saros-ctrl-v01 -d 60; echo "saros-ctrl exit=$?"\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/$T/guest_console.log"
wait "$SIM"
( cd host && ~/saros-venv/bin/python -m saros.qnx_run_adapter --sim "../runs/$T/sim" --guest-summary "../runs/$T/guest_console.log" --out "../runs/$T/ctrl" )
( cd host && ~/saros-venv/bin/python -m saros.verify_run --sim "../runs/$T/sim" --ctrl "../runs/$T/ctrl" --label "QNX saros-ctrl in QEMU (TCG) vs MuJoCo SO-101, 100 Hz, 60 s, $T" --out "../runs/$T/verify_report" )
```

Expect `cycles=6000` with all error counters 0, `priority: policy=SCHED_FIFO expected=50 checks_passed=6000`,
`saros-ctrl exit=0`, and `Overall: PASS` from verify_run. Options: `saros-ctrl [-H host=10.0.2.2] [-p port=50000]
[-r rate_hz=100] [-d duration_s=60] [-P prio=50]`; exit codes 0 normal, 1 error, 2 usage, 3 priority check failed.

#### 7. Stop the guest

<!-- readme-check -->
```bash
printf 'sync; sync; sleep 2; echo synced\n' | python3 tools/qnx_serial.py run --sock "runs/serial_$T.sock" --log "runs/sync_$T.log"
kill -TERM "$(cat "runs/qemu_$T.pid")"
```

Run outputs in `runs/` are not tracked by git.

</details>

<details>
<summary><b>Phase status and per-phase details (v0.1–v0.4)</b></summary>

| Phase | Scope | Branch | Evidence |
|---|---|---|---|
| v0.0 | QNX 8.0 boots in QEMU; qcc Hello World runs in the guest (SSH unresolved, serial console used) | `main` | `evidence/v0.0/INDEX.md` |
| v0.1 | MuJoCo SO-101 ↔ QNX `saros-ctrl` over UDP; scripted trajectory | `main` | `evidence/v0.1/INDEX.md` |
| v0.2 | QNX recorder (shared-memory ring + pulses) | `phase2-recorder` | `evidence/v0.2/INDEX.md` |
| v0.3 | LeRobot export, quality records, filter | `phase3-dataset` | `evidence/v0.3/INDEX.md` |
| v0.4 | Benchmark against a Linux/Python recorder under load | `phase4-benchmark` | `evidence/v0.4/REPORT.md` |
| v0.5 | Dashboard, 3D twin, integrity proof, fault lab, recorder isolation, demo deployment preparation | `phase4-benchmark` | `dashboard/README.md`, `deploy/README.md` |

**v0.1 results** (QEMU TCG): I5 verify_run P1–P6 PASS with max hold error 0.57 mrad; 6000/6000 in-process priority
checks at SCHED_FIFO 50; I7 error paths all PASS (0 non-finite commands sent out of 999). Loop period in I5
min/mean/max 6.932 / 10.0000 / 13.178 ms; in the step 9 rerun 3.994 / 10.0024 / 22.784 ms with the same binary. This
run-to-run variation of TCG emulation on a shared host is one reason no real-time claim is made.

### Dataset export and quality (v0.3)

```bash
python3 -m venv ~/lerobot-venv
~/lerobot-venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
~/lerobot-venv/bin/pip install 'lerobot[dataset]==0.7.1'
~/lerobot-venv/bin/pip install --force-reinstall --no-deps torchvision --index-url https://download.pytorch.org/whl/cpu
cd ~/saros && PYTHONPATH=host ~/lerobot-venv/bin/python -m saros.export_lerobot --rec <rec.bin> --out <new_dir>
PYTHONPATH=host ~/lerobot-venv/bin/python -m saros.validate_lerobot --export <new_dir> --which accepted --out <report.json>
```

The third line replaces the PyPI torchvision that the second line installs, which does not work with the CPU torch.

Compatibility was tested only with lerobot 0.7.1, loading from a local directory.

### Recorder (v0.2)

- **Start order.** Start the recorder first, then the controller.
- **Guest commands.** The exact commands of the verified run are in `evidence/v0.2/step4_integration/run2/guest_cmds.txt`.
- **Host side.** `scripts/p2_run.sh`.

</details>

## Licence and acknowledgements

- **Licence.** SAROS is licensed under the Apache License 2.0; see [`LICENSE`](LICENSE). Third-party components are listed in [`NOTICE`](NOTICE).
- **SO-101 model.** MuJoCo Menagerie `robotstudio_so101` (Apache-2.0), derived from The Robot Studio **SO-ARM100** (Apache-2.0). It is vendored unmodified in `third_party/so101/` (commit `526cc497`, see `third_party/SO101_PROVENANCE.md`) and served by the demo with its licence.
- **Libraries.** MuJoCo, NumPy, FastAPI, three.js, React Three Fiber and drei, React, Vite, Tailwind CSS, Motion, and LeRobot (Hugging Face) for the dataset format.
- **Prior art.** **Last Second** (QNX crash flight recorder with a separate recorder process) and **rt-arm** (QNX controller in QEMU driving MuJoCo over UDP), both on Devpost.
