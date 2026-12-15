# Public demo deployment (Vercel frontend + Render backend)

**Status: prepared and tested locally. Nothing has been deployed, and no Vercel or Render service exists yet.**

```
Visitor ──► Vercel: static React build (dashboard/frontend/dist)
              │  fetch / CORS (exact origin, GET only, no credentials)
              ▼
            Render: Docker, FastAPI (SAROS_DEPLOYMENT_MODE=demo, read-only)
              │  allowlist = deploy/demo_manifest.json (227 files, checksummed)
              ▼
            /app/demo: curated recordings, simulator logs, benchmark data, LeRobot exports,
                       pre-generated fault-lab results, SO-101 model + meshes
```

The two halves deploy independently. The frontend only knows the backend's public URL
(`VITE_API_BASE_URL`, compiled into public JavaScript). The backend only knows the frontend's
origin (`SAROS_CORS_ORIGINS`). A change on one side needs a rebuild of the other only if the API
contract changes.

## Demo data

`deploy/demo_manifest.json` is the single allowlist. For each file it records the packaged path, the
source path in this repository, its purpose, its kind (`RECORDED`, `GENERATED` or `ASSET`), the
SHA-256 of the source and of the packaged copy, and its provenance.

- **RECORDED (137 files, 39.8 MB).** Genuine SAROS evidence:
  - the Phase 2 QNX runs (`run2`, `run3_stall`) with their simulator logs, guest console summaries and verify_rec results;
  - the four `rec_tamper` negative controls;
  - the Phase 4 analysis (`periods_raw.csv`, `per_run.json`, `aggregate.json`, `REPORT.md`) and the recorder files and summaries of all 12 recorder-on runs;
  - simulator logs and quality reports for `qnx_c4_rec_load_r1` and `py_c4_rec_load_r1`;
  - the Phase 3 LeRobot exports and validation results.
- **GENERATED (71 files, 7.2 MB).** One fault-lab session: 6 isolated copies of `run2` (control + 5 faults), each with the real `saros.quality` reports and `saros.verify_rec` output. They are kept under `generated/faults/` and are never listed with real recordings.
- **ASSET (19 files, 16.3 MB).** The SO-101 MJCF, the 14 visual STL meshes the dashboard renders, and the licence and provenance files.

The only transformation ever applied is redaction of the host home-directory prefix (`/home/<user>/` → `~/`). It is applied to metadata paths in 9 JSON files (`sim_summary.json`, `verify_run.json`, `export_manifest.json`). `dashboard/backend/tests/test_demo.py` proves that the redacted copy differs from its source only in that prefix. Original evidence is never written.

```bash
python3 deploy/build_demo_data.py build  --out /tmp/saros_demo   # copy + verify checksums + privacy gate
python3 deploy/build_demo_data.py verify --out /tmp/saros_demo
python3 deploy/build_demo_data.py select        # maintainers: rebuild the manifest after changing the selection
python3 deploy/build_demo_data.py dockerignore  # regenerate .dockerignore from the manifest
```

The fault-lab results were produced by `deploy/generate_fault_results.py`, which runs the real lab
against a built demo tree. Copies are created only in a temporary tree. They are regenerated only on a
maintainer's machine, never by the public service.

## Render (backend)

Create a **Web Service** from this repository with the **Docker** runtime. `render.yaml` is a Blueprint that describes the same settings.

| Setting | Value |
|---|---|
| Branch | `phase4-benchmark` |
| Dockerfile / context | `./Dockerfile` / `.` |
| Health check path | `/api/health` |
| `SAROS_DEPLOYMENT_MODE` | `demo` (already the image default) |
| `SAROS_CORS_ORIGINS` | the exact Vercel origin, e.g. `https://<project>.vercel.app` (comma-separated list; `*` is refused) |
| `SAROS_CORS_ORIGIN_REGEX` | optional, for Vercel preview URLs |

- **Port.** The container listens on `0.0.0.0:$PORT`, which Render sets.
- **User.** It runs as the unprivileged user `saros` (uid 10001); code and data are owned by root and read-only for it.
- **Storage.** No disk or persistent storage is needed; the evidence is inside the image.
- **Image contents.** The build context is limited by `.dockerignore` to the backend, the `saros` package and the manifest's source files. The image is about 352 MB.

## Vercel (frontend)

| Setting | Value |
|---|---|
| Root directory | `dashboard/frontend` |
| Framework preset | Vite (`vercel.json`) |
| Install / build command | `npm ci` / `npm run build` |
| Output directory | `dist` |
| `VITE_API_BASE_URL` | the Render URL, e.g. `https://<service>.onrender.com` (public, not a secret) |

- **Build guard.** A Vercel build fails if `VITE_API_BASE_URL` is missing or is not an `https://` URL.
- **Routing.** `vercel.json` sets the SPA fallback (the app uses hash routes), security headers and long caching for hashed assets.
- **No source maps** are produced.

## Order of operations

1. Create the Render service. Leave `SAROS_CORS_ORIGINS` empty for now and wait until `/api/health` returns `"mode": "demo"`.
2. Create the Vercel project with `VITE_API_BASE_URL` set to the Render URL.
3. Set `SAROS_CORS_ORIGINS` on Render to the Vercel origin, then redeploy the backend.
4. Open the Vercel URL. The top bar shows `PUBLIC DEMO · READ-ONLY`.

## What the public demo refuses

The backend enforces these restrictions itself; disabled buttons in the UI are only a convenience.

- **Writes.** Every request other than GET, HEAD or OPTIONS returns **403** before any route runs. This covers jobs, host runs, stopping runs, fault-lab runs and reset. `jobs.start` and `faults.start`/`reset` also refuse independently.
- **Host inspection.** No subprocess is ever started, and no host process, socket or QEMU console is inspected: live status is always OFFLINE.
- **File access.** Only files in the manifest can be read. `..`, absolute paths, backslashes, NUL bytes, `~`, directories and anything outside `evidence/` and `generated/` are refused.
- **Error responses** contain no server paths.
- **No API docs.** `/docs` and `/openapi.json` are disabled.
- **No test hook.** The development browser hook `window.__saros` is installed only when the backend reports local mode.
