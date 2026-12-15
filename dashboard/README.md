# SAROS · digital twin — monitoring dashboard

A read-only monitoring layer for SAROS. It shows the control loop, recorder, dataset quality and Phase 4 benchmark from the files and processes SAROS already produces. It is an additional application next to SAROS. It never talks to the QNX control loop, never opens the QNX serial console, and never writes to `evidence/`.

```
dashboard/
  run.sh                 launcher (build if needed, then serve UI + API on http://127.0.0.1:8765)
  backend/saros_dash/    FastAPI adapter (read-only; reuses saros.recfile / saros.quality / saros.verify_rec)
  backend/tests/         API tests against the real Phase 1–4 evidence
  frontend/              React 19 + TypeScript + Vite + Tailwind v4 + Motion; bespoke SVG charts;
                         src/twin/: 3D SO-101 twin (three.js 0.187, @react-three/fiber 9, drei 10; all MIT)
  var/                   dashboard-owned output (host-only runs, job exports) — git-ignored
```

## Install (once)

```bash
# backend: separate venv, does not touch ~/saros-venv or ~/lerobot-venv
python3 -m venv ~/dash-venv && ~/dash-venv/bin/pip install -r ~/saros/dashboard/backend/requirements.txt
# frontend: Node in user space (official tarball; WSL had no Linux node). Any Node >= 20 works.
#   e.g. ~/.local/node/bin  (this setup: v26.15.0 LTS, SHA-256 verified against nodejs.org SHASUMS256.txt)
export PATH=~/.local/node/bin:$PATH
cd ~/saros/dashboard/frontend && npm ci
```

The existing SAROS environments are used as they are. `~/saros-venv` runs `saros.quality`, `sim_server` and `fake_ctrl` for jobs. `~/lerobot-venv` (lerobot 0.7.1) runs LeRobot exports. Override the paths with `SAROS_PY`, `LEROBOT_PY` and `SAROS_REPO`.

## Start

```bash
bash ~/saros/dashboard/run.sh            # http://127.0.0.1:8765  (builds the UI on first run)
bash ~/saros/dashboard/run.sh --build    # rebuild the UI first
bash ~/saros/dashboard/run.sh --dev      # API :8765 + Vite dev server :5173 with hot reload
```

From Windows, open `http://localhost:8765`; WSL forwards localhost. The keys 1–5 switch modules.

## Modules

| | Module | Shows |
|---|---|---|
| 01 | Mission Control | The 3D twin full-screen, with system state around it: QEMU guest, simulator, UDP port, controller, loop rate, recorder counters, integrity, joint values, the LIVE status or replay transport, then the run ledger and events |
| 02 | Robot Lab | The twin (dominant), six joints (q, qd, target, action against the ctrlrange, hover lights the link), the record behind the pose, full replay transport (speed, step, scrubber, seek by cycle or sim step), movement history, the data path and host-only run control |
| 03 | Recorder | Data path (ctrl p50 → SPSC ring → pulse → rec p20 → file) with the file's real counters, the sequence timeline, a record ledger with filters and go-to-cycle, a record inspector with an independent cross-check against the simulator log, and "pose twin here" |
| 04 | Dataset | Phase 3 exports and quality sets, the episode band and table, an episode inspector (every metric against its threshold), LeRobot schema and units, validation V1–V6, files, and quality/export jobs |
| 05 | Benchmark | Phase 4 results recomputed from `periods_raw.csv`: headline c4 comparison, configuration switcher, repeatability per run, CCDF/histogram, run table, matrix, recorder overhead, limitations |

### Integrity proof, fault lab and recorder isolation

These live inside existing modules (view switch at the top right; the URL carries the selection, e.g.
`#/recorder?rec=<file>&view=proof&i=3000`), so navigation stays the same five modules.

- **Recorder › integrity proof** (`/api/integrity/proof?id=&i=|cycle=`): one control cycle with its observation, action,
  sequence number, CRC, step association and ordering, plus the independent per-record verify_rec R5/R6 comparison
  with the simulator's own logs. PASS/FAIL comes with a plain-language reason. Prev/next, go to cycle, next failing
  record; the selected record poses the 3D twin. Robot Lab and the record ledger link straight to it. The per-record
  rules are the per-record form of `saros.quality`; `tests/test_integrity.py` proves the counts equal `saros.quality`'s
  per episode on real and tampered recordings.
- **Recorder › fault lab** (`/api/faults`, `POST /api/faults/run`, `POST /api/faults/reset`): five scenarios (missing
  record, CRC corruption, sequence gap, recorder interruption, mismatched observation) are injected into COPIES under
  `dashboard/var/faults/` and checked by running `python -m saros.quality` and `python -m saros.verify_rec` on each copy.
  "Detected" means a validator's own output failed (file gate, episode REJECT, or verify_rec PASS=false). An unmodified
  control copy goes through the same pipeline and must pass; the source's SHA-256 is checked before and after. Copies
  are labelled GENERATED / TEST COPY and are never listed with real recordings. Reset deletes only `dashboard/var/faults/`.
- **Benchmark › recorder isolation** (`/api/benchmark/isolation`): recorder off vs on for the same platform and load
  (c1→c2, c3→c4), from `periods_raw.csv`, `per_run.json` and the recorder files' trailers: missed cycles, average /
  max / p99 period with per-run spread, the controller's own publish cost, drops, notify failures and max_batch.
  Ring occupancy over time and total system overhead were not measured and are shown as unavailable.

Recorder, Dataset and Benchmark show the twin in a docked column on screens at least 1500 px wide. Keys 1–5 switch modules; Space plays or pauses the replay.

## The 3D digital twin

- **Model:** the MuJoCo Menagerie SO-101 (`third_party/so101/so101.xml`, Apache-2.0), the same file the simulator runs. The adapter parses its kinematic tree (`/api/model/so101`) and serves its 14 visual STL meshes (`/api/model/mesh/{name}`). The browser builds the body tree from MJCF pos/quat, and each hinge rotates about its MJCF axis through its anchor. A browser test compares every body frame with MuJoCo's own FK (`backend/tests/fk_reference.json`): max error 6e-10 m.
- **Rendering:** three.js through React Three Fiber, drawn on demand (no frames while nothing changes). Local light formers, one shadow-casting key light and a fogged floor; no HDR download and no post-processing. OrbitControls: left-drag rotates, the wheel zooms, right-drag pans. The preset buttons (¾, front, side, top, gripper) and reset fly the camera, instantly when reduced motion is requested. Optional overlays: a translucent target ghost and joint dials with ctrlrange arcs.
- **LIVE:** `/api/live/joints` is polled at ~10 Hz. It returns the last state and command rows of the running simulator's logs. The pose is the simulator's logged observation q, and the display moves toward the latest real sample (critically damped, never ahead of it). If the log is older than 1.5 s, a poll fails, or the sim step stops advancing, the feed is **stale** and the arm holds still. After the run ends it keeps holding the last live sample (`LIVE · ENDED`) until you switch to replay. The origin is labelled from the adapter's process detection: QNX saros-ctrl in the QEMU guest, or HOST-ONLY fake_ctrl / py_ctrl.
- **REPLAY:** a recorder file (`/api/recordings/trajectory`; pose = `obs_q` of each record, with action, CRC, gap and pairing) or a run's simulator logs (`/api/runs/trajectory`; pose = sim_state q per sim step, with the applied command). Time base is the recorded simulator time, so 1× is the recorded rate. The display is linear between two consecutive real samples. Across missing records it **holds** the last real sample for the real duration of the gap, shown amber on the scrubber. Readouts always show the sample's recorded values, never the interpolated display pose.

## Deployment modes

| | `SAROS_DEPLOYMENT_MODE=local` (default) | `SAROS_DEPLOYMENT_MODE=demo` (public) |
|---|---|---|
| Data | `evidence/`, `runs/`, `dashboard/var/` of this repository | curated tree built from `deploy/demo_manifest.json` (allowlist, SHA-256 per file) |
| Live system | observed from the host (`/proc`, UDP port, QEMU console log) | never inspected; always OFFLINE |
| Writes / processes | host-only runs, quality/export jobs, fault-lab runs (to `dashboard/var/`) | every non-GET request returns 403; no subprocess is started |
| Fault lab | runs new scenarios on isolated copies | shows a pre-generated session (`generated/faults/`, labelled GENERATED) |
| API docs, browser test hook | enabled | disabled |
| Frontend | served by the backend or Vite (`/api` same origin) | built with `VITE_API_BASE_URL`, deployed on Vercel |

See `deploy/README.md` for the Vercel and Render settings.

## Data sources and modes

Every view carries a provenance stamp (`LIVE` / `RECORDED` / `GENERATED` / `OFFLINE` / `ERROR`, plus the file path and time).

| Source | How it is read | Mode |
|---|---|---|
| Running `saros.sim_server` | Its process command line (`/proc`) gives the `--out` prefix. The adapter tails the growing `_state.csv` / `_cmd.csv`. Lockstep means a fresh command row proves a controller is sending actions | **LIVE** while the logs changed within 3 s |
| QEMU guest | The `qemu-system-x86_64` process and the read-only tail of `runs/console_<tag>.log` (QEMU's chardev log). The serial socket is never opened: it accepts one client, and the run scripts need it | LIVE (process state) |
| Host controller / recorder | The `saros.fake_ctrl` / `saros.py_ctrl` / `saros.py_rec` processes | LIVE |
| Run directories (`sim_cmd.csv` + `sim_state.csv`) under `evidence/`, `runs/`, `dashboard/var/` | Controller and recorder console summaries, `verify_run` / `verify_rec` JSON, `config.json` | RECORDED |
| Recorder files (`SRRF`) | `saros.recfile.RecFile`. Per-record CRC, sequence gaps and `action == clamp(target)` via `saros.quality` | RECORDED |
| Phase 3 exports / quality sets | `export_manifest.json`, `meta/info.json`, `quality/*.json`, `*_validate_*.json` | RECORDED / GENERATED |
| Phase 4 analysis | `per_run.json` and `aggregate.json`. Every run's deadline-miss %, lost-slot %, p99, max and median are recomputed from `periods_raw.csv` and compared with the report (all 24 match) | RECORDED |

**Live vs historical.** A view is LIVE only while a simulator is running with fresh logs. Everything else is RECORDED and says so. The top-bar stamp reads `LIVE`, `LIVE · ENDED`, `RECORDED` (the twin replays evidence), `OFFLINE` or `ERROR`, and Mission Control states that nothing on the page is live when nothing runs.

**What can be live:**
- Any run started by the documented scripts (README "Build and run", `scripts/p4_*`, `scripts/run_i1.sh`) is picked up automatically, QNX runs included.
- QNX controller activity is inferred from SRCM packets arriving at the simulator.
- The QNX controller's priority and the guest recorder's counters become available only after the run: from the exit summaries, and from the recorder file once it has been downloaded.

## Operations (all write only to `dashboard/var/`)

- **Start host-only run** (Robot module): the existing v0.1 test I1 pair, `saros.sim_server` + `saros.fake_ctrl` (MuJoCo with the Python stand-in controller and the C filter), for 15/30/60 s. It refuses to start if UDP 50000 is busy, and **Stop** signals only the processes the dashboard started. This is not the QNX controller.
- **Run quality analysis** (Dataset module): `python -m saros.quality` on a chosen recording.
- **Export + validate** (Dataset module): `saros.export_lerobot`, then `saros.validate_lerobot` for the accepted and rejected datasets, in the LeRobot venv.

## Tests

```bash
cd ~/saros/dashboard/backend && ~/dash-venv/bin/python -m pytest -q tests     # adapter vs real evidence + MJCF model vs MuJoCo FK
cd ~/saros/dashboard/frontend && npm run build                                 # strict TypeScript + production build
```
`backend/tests/make_fk_reference.py` regenerates `fk_reference.json` with MuJoCo (`~/saros-venv`). The browser checks (FK of the rendered scene, mouse rotate/zoom/pan/reset, replay play/pause/restart/scrub/seek, gap hold, adapter down, live hold) were run with Playwright from outside the repository.

## Troubleshooting

- **"adapter unreachable":** the backend isn't running. Start `run.sh` and check that port 8765 is free.
- **Nothing becomes LIVE during a QNX run:** the simulator must be running with `--out`, and its logs must change within 3 s. A run that is still waiting for HELLO doesn't count.
- **"UDP 127.0.0.1:50000 is in use":** another simulator is running. The dashboard won't start a second one.
- **Export job fails:** check `~/lerobot-venv`, which needs the CPU torchvision fix from `evidence/v0.3/step1_lerobot/05_fix_torchvision.log`, and read the job's `job.log` (linked in the UI).
- **`/tmp` disappears:** WSL clears `/tmp` when the distro stops. The dashboard never uses it.

## Limitations

- The 3D arm is rendered in the browser from logged joint values. It is not a MuJoCo viewport, and nothing is streamed from the simulator, so the simulator isn't slowed down. It shows the observed pose only: no contacts, forces or physics are computed in the browser.
- Live twin updates are limited by the ~10 Hz poll and by CSV buffering; motion between polls is display smoothing.
- The twin uses WebGL. The 14 visual STL meshes total 16.3 MB uncompressed and are fetched once (gzip-compressed). The scene is ~400 k triangles and needs a GPU-backed browser for smooth replay.
- QNX timing is **QEMU TCG emulation under WSL2**. No physical robot or physical QNX hardware was used.
- During a live QNX run, the guest recorder's file and the controller's priority checks are visible only after the run.
- Polling intervals: status every 2 s, live telemetry every 1 s. Live telemetry reads the tail of CSV files written with normal buffering, so it can lag the simulator by a few rows.
- Desktop/laptop first: tested at 1920×1080, 1600×900, 1366×768 and 1280×720.
