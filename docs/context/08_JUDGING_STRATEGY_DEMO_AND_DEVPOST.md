# 08 — Judging Strategy, Demo Video and Devpost Text

## Map to the four equally weighted criteria

| Criterion | What judges must see | Evidence to produce | Weakness | Mitigation |
|---|---|---|---|---|
| **Technological Implementation** | Real QNX 8.0 processes with priorities, a timer-pulse loop, shared memory + `MsgSendPulse`, a UDP sim link, clean C | `qnx/` sources, build log, `uname -a`, results from committed raw data, optional `tracelogger` excerpt showing `ctrl` preempting others | "It's just a logger" | Show exact pairing, quality grading and the measured comparison |
| **Design** | A complete workflow: record demos → get a dataset → see its quality → filter bad episodes | One script per step; a dataset that opens in standard tools; a readable results table | Two-OS setup looks fiddly | `scripts/` wrappers, committed sample dataset, clear README |
| **Potential Impact** | Robot-learning data quality is a real problem; QNX is moving into Physical AI | Cite QNX's CES 2027 Physical AI release and the Sift partnership; explain how misaligned pairs poison training | Abstract problem | Show a concrete misaligned pair from the Linux baseline under load |
| **Innovation & AI Creativity** | Non-obvious use: QNX as the trusted data path *for* AI | Per-episode quality record; exact pairing via sim step ids | No AI model inside | State it plainly: AI consumes the data. Keeping AI out of the real-time path is deliberate. The criterion wording asks for creative QNX use and problem understanding [V] |

**QNX-specific bonus angle:** native pulses, fixed priorities, process separation (microkernel architecture), real-time timers. Say exactly which file uses which API.

## Video storyboard (target 2:45, no music, no third-party logos)
| Time | Shot | Line |
|---|---|---|
| 0:00–0:15 | MuJoCo SO-101 moving; title card | "Robots learn from demonstrations. If action and observation drift apart, they learn the wrong thing." |
| 0:15–0:30 | Terminal: `uname -a` in the QNX 8.0 guest | "The controller and recorder run on QNX 8.0." |
| 0:30–0:55 | Architecture diagram | "A high-priority loop drives the arm; a separate recorder captures every cycle without slowing it." |
| 0:55–1:30 | Live run: record 3 episodes; dataset folder appears | "Each demo becomes a LeRobot episode, with a quality record." |
| 1:30–2:10 | Start CPU load; results table, QNX vs Linux recorder | "Under the same load, here is what each recorder lost." |
| 2:10–2:30 | Quality filter rejects a bad episode; dataset loads in LeRobot | "Bad demos are caught before training." |
| 2:30–2:45 | Repo, codelab, limits | "QEMU timings are emulated; only the comparison is claimed. Simulation only." |

## Devpost text outline
1. **Inspiration:** imitation learning, data alignment, QNX Physical AI.
2. **What it does:** bullet list of the workflow.
3. **How we built it:** architecture, QNX APIs with file names, host tools.
4. **Evidence of QNX use (required):** table of file → function → QNX API / tool, plus the `uname -a` output.
5. **Results:** the comparison table with conditions stated.
6. **Prior art:** credit Last Second, rt-arm, LeRobot; state what's new.
7. **Challenges / limitations:** QEMU emulation, simulation only, no safety claims.
8. **What's next:** real SO-101 on a Raspberry Pi 5 with QNX, camera streams, MCAP.
9. **Build and run:** QNX SDP 8.0, QEMU x86_64, qcc, commands.

## Codelab (Best Codelab bonus, $3,500)
- **Title:** "Record robot-learning data on QNX 8.0: a real-time loop, a shared-memory ring and pulses, in QEMU".
- **Steps:**
  1. Set up the licence, SDP and a QEMU image (with the WSL2 fixes).
  2. Build a timer-pulse periodic loop.
  3. Build a shared-memory ring and wake the recorder with `MsgSendPulse`.
  4. Connect to MuJoCo over UDP.
  5. Export LeRobot.
  6. Measure under load.
- Every command tested, expected output shown, troubleshooting included.
- It must be authored during the submission period and have its own URL; `CODELAB.md` in the repo works.

## Community Choice
Post a short clip and the repo link organically. No vote trading.
