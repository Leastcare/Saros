# Design Document: Demo Recorder

## Overview

Demo Recorder has two halves that share one binary format.

- **QNX side (C, QNX 8.0 x86_64, run in QEMU):** `ctrl` runs a timer-driven loop at high priority. It exchanges UDP packets with the host simulator, writes one 128-byte Record per cycle into a shared-memory Ring_Buffer, and sends a pulse to `recorder`. `recorder` runs at lower priority, drains the ring into episode files, and counts gaps in cycle numbers. `hog` generates CPU load for experiments.
- **Host side (Python 3, WSL2 Ubuntu):** `sim_server.py` steps a MuJoCo SO-101 model. `export_lerobot.py` reads episode files, writes a LeRobot dataset and a Quality_Record per episode, and applies the threshold filter. `linux_recorder.py` is the baseline recorder, and `report.py` builds the results table.

The core claim is the pairing rule. Each Record holds the action sent in cycle k, the observation that action was computed from, and the sim_step echoed in that observation. Export reads those fields directly. It does not match samples by wall-clock time afterwards.

### Key decisions

| Decision | Choice | Rationale |
|---|---|---|
| Controller-to-simulator link | UDP, QEMU user networking (guest reaches host at 10.0.2.2) | Proven pattern for QNX-in-QEMU to host MuJoCo (rt-arm, [S]). Non-blocking reads are simple. |
| Controller-to-recorder transfer | Shared-memory ring plus non-blocking `MsgSendPulse` | Keeps the control loop free of file I/O. Avoids a resource-manager `write()` path. |
| Record format | Fixed 128-byte little-endian struct, shared by C and Python through `struct` format `<4Q2I18fI12x` | Cheap to write in the loop, trivial to parse, and the size is checkable. |
| Timing source | `CLOCK_MONOTONIC` via `clock_gettime` | Standard POSIX call; `ClockCycles()` is a possible alternative to verify (R2). |
| Dropped samples | Counted from cycle-number gaps only | A Record discarded by a full ring leaves a gap, so one mechanism covers both losses. |
| Export library | LeRobot `LeRobotDataset` API behind a thin writer adapter | Tests can use an in-memory fake writer; the real LeRobot is used in the integration check. |
| Timing claims | Relative comparisons only, labelled QEMU software emulation | QEMU under WSL2 has no KVM (TCG). |

### Assumptions and open items

- Control rate is 100 Hz by default and configurable (Requirement 1.2).
- Demonstrations are scripted. No keyboard teleoperation.
- Every cycle is recorded. Downsampling to the dataset fps happens at export.
- Quality thresholds are proposed defaults, to be tuned after the first recordings: `max_dropped = 5`, `max_gap = 3`, `max_alignment_error_ns = 2_000_000` (2 ms). They are set in a JSON config file.
- The rt-arm repository (task R1) has not been located. Its UDP pattern is not relied on. This design needs only the wire format in this document.
- QNX API signatures marked [U] in the project docs (timer pulse sigevent, `SchedSet`, `shm_open`) are verified against the installed SDP headers before the code relies on them.

## Architecture

```mermaid
flowchart LR
  subgraph HOST["Host: WSL2 Ubuntu 24.04"]
    DEMO[Demo_Source<br/>demos.py]
    SIM[Simulator<br/>sim_server.py + SO101_Model]
    LREC[Baseline_Recorder<br/>linux_recorder.py]
    EXP[Export_Tool<br/>export_lerobot.py]
    REP[Report_Tool<br/>report.py]
  end
  subgraph QNX["QNX 8.0 guest (QEMU x86_64)"]
    CTRL[QNX_Controller<br/>ctrl, SCHED_FIFO 50]
    RING[(Ring_Buffer<br/>shared memory)]
    REC[Recorder<br/>recorder, SCHED_FIFO 20]
    HOG[Load_Generator<br/>hog, SCHED_FIFO 30]
  end
  DEMO -->|target joints| SIM
  SIM <-->|UDP: State_Packet / Command_Packet| CTRL
  CTRL -->|write Record| RING
  CTRL -->|MsgSendPulse| REC
  REC -->|drain| RING
  REC -->|episode .bin, copied to host| EXP
  EXP --> REP
  LREC --> REP
```

### Control cycle sequence

```mermaid
sequenceDiagram
  participant T as Timer pulse
  participant C as QNX_Controller
  participant S as Simulator
  participant R as Recorder
  T->>C: pulse (100 Hz)
  C->>C: poll latest State_Packet (non-blocking)
  alt none received
    C->>C: reuse last state, missed++
  end
  C->>C: target from Demo_Source, clamp to joint limits
  C->>S: Command_Packet (cycle, echoed sim_step, cmd)
  C->>C: write Record (cycle, times, sim_step, obs, action)
  C-->>R: non-blocking pulse
  S->>S: step physics, build State_Packet
  S->>C: State_Packet (sim_step, q, qd, target)
  R->>R: drain Ring_Buffer, detect cycle gaps, append to epNNN.bin
```

## Components and Interfaces

### QNX side (C)

| File | Responsibility | Requirements |
|---|---|---|
| `qnx/common/record.h` | Record, State_Packet and Command_Packet structs; flag bits; limits | 3.2, 1.9, 2.3 |
| `qnx/common/clamp.h` | Pure function `clamp_cmd(const float *in, float *out, const joint_limits_t *lim)` | 1.6 |
| `qnx/common/ring.h` | Shared-memory SPSC ring: `ring_push()`, `ring_pop_batch()`, drop counter | 3.1, 3.4, 3.5 |
| `qnx/ctrl/ctrl.c` | Timer setup (`timer_create`, pulse sigevent), UDP socket, control loop, log to CSV | 1.1–1.8 |
| `qnx/recorder/recorder.c` | Pulse receive loop, ring drain, gap counting, episode files and trailer | 3.3, 3.4, 3.6–3.9 |
| `qnx/hog/hog.c` | Busy loop at configured priority for N seconds | 6.1 |
| `qnx/Makefile` | `qcc -Vgcc_ntox86_64` builds for `ctrl`, `recorder`, `hog`, and `test_host` | 7.1 |

Shared-memory ring layout:

```c
typedef struct {
    _Atomic uint64_t head;        /* written by QNX_Controller */
    _Atomic uint64_t tail;        /* written by Recorder */
    _Atomic uint64_t dropped;     /* ring-full discards, informational */
    uint32_t         capacity;    /* power of two, default 4096 */
    uint32_t         _pad;
    record_t         slots[];     /* 4096 x 128 B = 512 KiB */
} ring_t;
```

Single producer and single consumer. The producer writes a slot, then publishes `head` with a release store. The consumer reads `head` with an acquire load. If `head - tail == capacity`, the producer discards the Record and increments `dropped`.

Control-loop pseudocode (`ctrl.c`):

```c
for (;;) {
    MsgReceivePulse(chid, &pulse, sizeof pulse, NULL);   /* timer pulse */
    cycle++;
    if (recv_state_nonblock(sock, &st) == 0) { last = st; }
    else { missed++; }
    if (last.magic != DRST_MAGIC) continue;              /* 1.9 */
    target = demo_target(cycle);                          /* from Demo_Source table */
    clamp_cmd(target_from_demo, cmd, &limits);            /* 1.6 */
    send_cmd(sock, cycle, last.sim_step, cmd);            /* 1.7 */
    rec.cycle = cycle; rec.t_cycle_ns = now_ns();
    rec.t_state_rx_ns = last_rx_ns; rec.sim_step = last.sim_step;
    rec.episode_id = last.episode_id; rec.flags = last.flags;
    memcpy(rec.obs_q, last.q, 24); memcpy(rec.obs_qd, last.qd, 24);
    memcpy(rec.action, cmd, 24);
    if (ring_push(&ring, &rec) == RING_FULL) { /* discard, 3.5 */ }
    MsgSendPulseEx(recorder_coid, ...);                   /* 3.3, non-blocking */
}
```

Note: `MsgSendPulse` names are [U] until checked against the SDP header (R2).

### Host side (Python)

| File | Responsibility | Requirements |
|---|---|---|
| `host/wire.py` | `RECORD_FMT`, `STATE_FMT`, `CMD_FMT`, encode and decode functions, trailer | 3.2, 1.9, 2.3 |
| `host/episode.py` | `read_episode(path) -> Episode`; validates size, magic and trailer | 4.1, 3.8 |
| `host/quality.py` | `compute_quality(records, trailer)`, `is_rejected(q, thresholds)` | 5.2–5.4 |
| `host/export_lerobot.py` | Build frames, call writer adapter, save episodes, write quality files, filter | 4.1–4.8, 5.1, 5.5 |
| `host/lerobot_writer.py` | Adapter over `LeRobotDataset.create / add_frame / save_episode / finalize` | 4.2–4.7 |
| `host/sim_server.py` | MuJoCo load, UDP loop, step per command, State_Packet | 2.1–2.3 |
| `host/demos.py` | Scripted trajectories and joint-limit table | 2.4 |
| `host/linux_recorder.py` | Baseline: Python loop, wall-clock pairing, same Record format | 6.2–6.4 |
| `host/report.py` | Metrics from raw episodes, results table, emulation label | 6.5–6.7 |

Python dataclasses and the exact `struct` formats:

```python
RECORD_FMT = "<4Q2I18fI12x"     # 128 bytes
STATE_FMT  = "<4sQQ18fII"       # 100 bytes, magic b"DRST"
CMD_FMT    = "<4sQQ6f"          # 44 bytes,  magic b"DRCM"
TRAILER_FMT = "<4sIQ"           # 16 bytes,  magic b"DRTR", record_count, dropped_count

@dataclass(frozen=True)
class Record:
    cycle: int; t_cycle_ns: int; t_state_rx_ns: int; sim_step: int
    episode_id: int; flags: int
    obs_q: tuple[float, ...]    # length 6
    obs_qd: tuple[float, ...]   # length 6
    action: tuple[float, ...]   # length 6
    loop_overrun_us: int
```

Episode file: a sequence of Records, followed by one 16-byte trailer. `flags` bit 0 is episode start and bit 1 is episode end. The trailer `dropped_count` is the sum of cycle gaps found by the Recorder.

### Export and quality rules

- `Dropped_Count = (last.cycle − first.cycle + 1) − len(records)`.
- `Max_Gap = max(b.cycle − a.cycle − 1)` over consecutive Records. Zero if there is no gap.
- `Alignment_Error_i = t_cycle_ns_i − t_state_rx_ns_i`. The quality record stores its maximum and mean.
- An Episode is rejected when `dropped > max_dropped`, `max_gap > max_gap_limit`, or `max_alignment_error_ns` is exceeded by any Record. `is_rejected` returns true if and only if at least one of these holds.
- Episode frames map one-to-one to Records, in order. Frame i holds Record i's action and obs_q.

### Simulator and link behaviour

- The Simulator advances the physics by one step per Command_Packet. It echoes the received cycle and sim_step in its next State_Packet. A stale or out-of-order Command_Packet with a lower cycle is ignored.
- Joint limits come from the SO101_Model `ctrlrange` values in `02_ARCHITECTURE.md`, read from the MJCF at load time.
- The QNX_Controller's clamp uses the same limits, compiled into `joint_limits.h`. A test asserts that both tables match.

## Data Models

- **Record**: 128 bytes, see the struct above. Fixed layout, no padding beyond the explicit 12-byte tail.
- **State_Packet**: 100 bytes. Magic `DRST`.
- **Command_Packet**: 44 bytes. Magic `DRCM`.
- **Ring_Buffer**: 4096 slots, power of two. Header holds `head`, `tail` and `dropped`.
- **Episode file**: N × 128 bytes of Records, then a 16-byte trailer.
- **Quality_Record (JSON)**:

```json
{
  "episode": "ep003",
  "condition": "qnx_idle",
  "records": 1000,
  "dropped": 0,
  "max_gap": 0,
  "alignment_error_ns": {"max": 1830000, "mean": 412000},
  "rejected": false,
  "qemu_emulation": true
}
```

- **Thresholds (JSON)**: `{"max_dropped": 5, "max_gap": 3, "max_alignment_error_ns": 2000000}`.

## Error Handling

| Condition | Behaviour | Requirement |
|---|---|---|
| UDP socket cannot open | Print error, exit non-zero | 1.8 |
| State_Packet missing in a cycle | Reuse last state, increment `missed`, keep cycle | 1.5 |
| State_Packet magic wrong | Discard the packet, do not update the last state | 1.9 |
| Ring full | Discard the Record, increment `dropped`, continue without blocking | 3.5 |
| Gap in cycle numbers | Recorder adds gap size to Dropped_Count | 3.6 |
| Episode file size not a multiple of 128 after the trailer, or bad trailer magic | `read_episode` raises `EpisodeFormatError`; export skips that episode and reports it | 4.1 |
| LeRobot writer raises | Export stops for that episode, the partial episode is not saved, the error is logged with the episode id | 4.5 |
| Threshold file missing | Use the defaults above and record that in the export log | 5.4 |
| Simulator not running | QNX_Controller keeps cycling with reused state and reports `missed`; the run is flagged in the log | 1.5 |

## Testing Strategy

Two test layers, plus the QNX evidence checks.

1. **Property-based tests (host, Python)** with **Hypothesis**, at least 100 examples per property (default set to 200). These cover the pure logic listed in Correctness Properties. Tests live in `host/tests/test_props_*.py`.
2. **Example and edge-case tests (host, Python `pytest`)**: header and trailer layout, empty episode, a planted bad episode (requirement 5.6), missing threshold file, corrupt file, LeRobot dataset loads, and feature names and dtypes (4.2, 4.3, 4.4).
3. **C unit tests on the host build** (`qnx/test_host/`, compiled with the host `gcc`): ring push and pop with full and empty cases, gap counter, clamp table, and `sizeof` checks for every packed struct. The clamp function is also exposed through a shared library so the Python property tests (Property 8) can call it with `ctypes`.
4. **Integration tests on QNX (QEMU)**: arm tracks the demo (2.5), idle recording reports zero drops (3.9), load run (6.1), build and evidence capture (7.1–7.3). These are run by `scripts/run_experiment.sh` and their outputs are committed to `evidence/`.
5. **Smoke checks**: licence and NOTICE present, README cites the four prior sources (7.5, 7.6), QNX version and toolchain stated (7.4).

Property tests generate Records, State_Packets and Command_Packets with bounded random values. They do not generate timing claims. All QEMU results are labelled `qemu_emulation: true`.

## Correctness Properties

*A property is a characteristic that must hold across all valid executions. These properties are checked with property-based tests. Each is implemented with Hypothesis, at least 100 examples per property.*

Requirements that are not covered here (timer, priority, IPC, LeRobot load, build, licence, and single-scenario examples) are tested by example, edge-case, integration or smoke tests, as listed in the Testing Strategy.

### Property 1: Record codec round trip

*For any* valid Record values (64-bit cycle and time fields, 32-bit episode_id and flags, and float32 arrays of length 6 for obs_q, obs_qd and action), encoding the Record to 128 bytes and decoding it returns the same values, and the encoded length is exactly 128 bytes.

**Validates: Requirements 3.2, 6.3**

### Property 2: Packet codec and magic check

*For any* State_Packet or Command_Packet values, encoding and then decoding returns the same values, with the encoded lengths 100 and 44 bytes. *For any* byte string whose first four bytes are not `DRST`, the State_Packet decoder rejects it and the controller discards it.

**Validates: Requirements 1.9, 2.3**

### Property 3: Gap accounting

*For any* strictly increasing sequence of cycle numbers `c_0 < c_1 < ... < c_{n-1}` with n ≥ 1, `dropped_count = (c_{n-1} − c_0 + 1) − n`, and `max_gap = max_i (c_{i+1} − c_i − 1)`, with `max_gap = 0` when n = 1 or there are no gaps.

**Validates: Requirements 3.6, 5.2**

### Property 4: Alignment error statistics

*For any* non-empty list of Records, the Alignment_Error of each Record equals `t_cycle_ns − t_state_rx_ns`, and the quality record's statistics satisfy `min ≤ mean ≤ max`, where max and mean are taken over those per-record values.

**Validates: Requirements 5.2, 5.3**

### Property 5: Export round trip and pairing

*For any* non-empty list of valid Records, exporting them as an episode through the writer adapter yields exactly one frame per Record, in order, and reading the frames back gives, for every index i, the same action and observation.state values as `Record_i.action` and `Record_i.obs_q`.

**Validates: Requirements 4.1, 4.8**

### Property 6: Threshold rejection

*For any* Quality_Record statistics and any thresholds, `is_rejected(q, t)` is true if and only if at least one of `q.dropped > t.max_dropped`, `q.max_gap > t.max_gap`, or `q.max_alignment_error_ns > t.max_alignment_error_ns` holds.

**Validates: Requirements 5.4**

### Property 7: Filter exclusion is idempotent

*For any* collection of episodes with quality records, the set of episodes kept by the reject filter contains no rejected episode, and applying the filter a second time to the kept set returns the same set.

**Validates: Requirements 5.5**

### Property 8: Joint clamp

*For any* command vector `c` and joint limit table `L`, the output `clamp(c, L)` lies within `[lo_j, hi_j]` for every joint j. Clamping is idempotent (`clamp(clamp(c)) = clamp(c)`), and `clamp(c) = c` for every `c` already inside the limits. The property is tested through the host shared-library build of the C clamp function.

**Validates: Requirements 1.6**

### Property 9: Demo target bounds

*For any* demonstration parameters and any cycle number in the demo's range, every target joint value produced by Demo_Source lies within the SO101_Model joint limits for that joint.

**Validates: Requirements 2.4**

## Task Plan Notes

Implementation order follows the build plan milestones: v0.1 Link, v0.2 Record, v0.3 Dataset, v0.4 Proof. The host-only work (wire format and sim) comes first, so the QNX work can be tested against it. The QNX environment gate (v0.0) is a prerequisite and is not a task in this plan.

## Test Strategy Summary by Requirement

| Requirement | Strategy |
|---|---|
| 1.1, 1.3, 1.4, 1.7 | Integration on QEMU |
| 1.2 | Example (config default) |
| 1.5, 1.8 | Edge-case (C host test, QEMU run) |
| 1.6 | Property 8 |
| 1.9 | Property 2 |
| 2.1, 2.5 | Integration |
| 2.2, 2.3 | Example |
| 2.4 | Property 9 |
| 3.1, 3.3, 3.4, 3.9 | Integration on QEMU |
| 3.2 | Property 1 |
| 3.5 | Edge-case (C host test) |
| 3.6 | Property 3 |
| 3.7, 3.8 | Example (C host test with file output) |
| 4.1, 4.8 | Property 5 |
| 4.2, 4.3, 4.4, 4.5, 4.6 | Example with mock writer adapter |
| 4.7 | Integration (real LeRobot install) |
| 5.1, 5.6 | Example |
| 5.2 | Properties 3 and 4 |
| 5.3 | Property 4 |
| 5.4 | Property 6 |
| 5.5 | Property 7 |
| 6.1, 6.2 | Integration |
| 6.3 | Property 1 |
| 6.4, 6.5, 6.6, 6.7 | Example |
| 7.1, 7.2, 7.3, 7.5 | Smoke |
| 7.4, 7.6 | Document review (smoke) |
