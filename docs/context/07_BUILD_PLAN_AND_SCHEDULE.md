# 07 — Build Plan and Schedule

Time left at 12 Dec 20:05 IST: **3 days 4 h 25 min** to the deadline (16 Dec 00:30 IST). Internal freeze: 15 Dec 18:00 IST.

## Milestones (each one must work end to end before the next starts)

| Version | Scope | Done when |
|---|---|---|
| **v0.0 Gate** | QNX 8.0 boots in QEMU, ssh works, hello world built with `qcc` runs in the guest | `evidence/uname.txt` and `evidence/hello.log` committed |
| **v0.1 Link** | `sim_server.py` runs the MuJoCo SO-101 and talks UDP; `ctrl` on QNX receives state and sends commands at a fixed rate; the arm follows a scripted trajectory | Arm visibly tracks the target; a CSV of the loop log |
| **v0.2 Record** | Ring buffer + pulse + `recorder`; episodes start/end via sim flags; binary files copied to the host | 10 episodes recorded, gap counter reports 0 at idle |
| **v0.3 Dataset** | `export_lerobot.py` builds a LeRobot dataset; quality JSON per episode; threshold filter | `LeRobotDataset(...)` loads it; filter drops a planted bad episode |
| **v0.4 Proof** | `hog` load; `linux_recorder.py` baseline recording the same demos; `report.py` table | `evidence/results.md` from committed raw data |
| **v0.5 Ship** | README, CODELAB.md, video, Devpost text; clean-clone rebuild | Submitted |
| Stretch | MCAP export, MuJoCo camera frames as video in the dataset, keyboard teleop, kernel-trace excerpt, aarch64 build | Only after v0.5 is safe |

## Schedule (IST)

| When | Tasks | Gate |
|---|---|---|
| **12 Dec, 20:00–24:00** | Licence request first. WSL Ubuntu version check. SDP install. QEMU image + sshd fix. Hello world. Create GitHub repo (Apache-2.0) and push skeleton + `docs/context/` | **G0: v0.0 by 23:59.** Hard stop 13 Dec 12:00, otherwise no QNX entry is realistic |
| **13 Dec morning** | `sim_server.py` with MuJoCo SO-101 (host only, no QNX yet): load model, step, UDP protocol, scripted trajectories | Sim moves the arm from a Python test client |
| **13 Dec afternoon** | `ctrl.c`: timer pulse loop, UDP non-blocking, clamp, send. Run in guest against host sim | **G1: v0.1 by 18:00** |
| **13 Dec evening** | `ring.h`, `recorder.c`, episode flags, copy-out script | v0.2 started |
| **14 Dec morning** | Finish v0.2. `export_lerobot.py` + quality JSON + filter | **v0.3 by 13:00** |
| **14 Dec afternoon** | `hog.c`, `linux_recorder.py`, `run_experiment.sh`, `report.py`; run all 4 conditions | **G2: v0.4 by 18:00** |
| **14 Dec evening** | README with QNX-evidence table; codelab draft; screenshots | — |
| **15 Dec morning** | Record and edit the video (under 3:00, no music); Devpost text | — |
| **15 Dec afternoon** | Clean-clone rebuild test; final duplicate re-check (see 04); submit | **Submit by 18:00** |

## Fallbacks (decide at each gate, don't drift)
| If this fails | Do this |
|---|---|
| G0 by 13 Dec 12:00 | Stop. No valid QNX entry is possible |
| MuJoCo or its viewer under WSL | Run the sim headless; render offscreen frames for the video; or use a simple 6-joint kinematic model in Python |
| QEMU guest ↔ host UDP | Use the hostfwd TCP/UDP options, or run the sim inside the guest as a C plant model (qsil-style) |
| LeRobot install too heavy | Write parquet in the LeRobot v3 layout directly with pyarrow; validate later |
| MCAP | Drop it (stretch only) |
| Linux baseline under WSL is "too good" | Report honestly. The quality record and exact pairing are still the product; the comparison is evidence, not the whole pitch |

## Team roles (if more than one person)
- **Embedded:** QNX setup, `ctrl`, `recorder`, `hog`, Makefile, image.
- **Host/ML:** `sim_server.py`, demos, exporters, report.
- **Docs/video:** README, codelab, video, Devpost.

## Definition of done for each code task
- Builds with one command (`make` for QNX, `pip install -r` for host).
- A short test or log is committed under `evidence/`.
- README updated with the command used.
