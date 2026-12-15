"""SAROS ECLIPSE dashboard API (read-only adapter over existing SAROS outputs; writes only into dashboard/var/).

Every response carries `source`: LIVE (observed from a running system now), RECORDED (from evidence/run files),
OFFLINE (nothing running) or ERROR (could not parse/validate). Run: uvicorn saros_dash.app:app --port 8765
"""
import functools
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fastapi.middleware.gzip import GZipMiddleware

from . import benchmark, catalog, datasets, faults, integrity, jobs, live, model, recordings, runs
from .paths import REPO, safe_path

app = FastAPI(title="SAROS ECLIPSE API", version="0.2")
app.add_middleware(GZipMiddleware, minimum_size=2048)  # trajectories (~1 MB JSON) and STL meshes compress well
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
_t0 = time.time()


def _err(e):
    if isinstance(e, (FileNotFoundError, IndexError, KeyError)):
        return HTTPException(404, dict(source="ERROR", error=str(e) or type(e).__name__))
    if isinstance(e, PermissionError):
        return HTTPException(403, dict(source="ERROR", error=str(e)))
    return HTTPException(422, dict(source="ERROR", error="%s: %s" % (type(e).__name__, e)))


def guarded(fn):
    @functools.wraps(fn)  # keeps the signature, so FastAPI still sees the real query parameters
    def w(*a, **k):
        try:
            return fn(*a, **k)
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001 - every failure becomes an explicit ERROR payload
            raise _err(e)
    return w


@app.get("/api/health")
def health():
    return dict(ok=True, repo=str(REPO), uptime_s=time.time() - _t0, server_time=time.time())


@app.get("/api/status")
@guarded
def status():
    S = live.status()
    S.pop("_live", None)
    runs_, recs = catalog.scan()
    latest = next((r for r in runs_ if r.get("platform") == "qnx" and r.get("recordings")), None)
    S["latest_recorded"] = dict(run=latest["id"], started=latest["started"], recording=latest["recordings"][0]) if latest else None
    S["catalog"] = dict(runs=len(runs_), recordings=len(recs))
    S["source"] = S["mode"]
    return S


@app.get("/api/live/telemetry")
@guarded
def live_telemetry():
    S = live.status()
    T = live.telemetry(S)
    if T is None:
        return dict(source="OFFLINE", reason="no running simulator with fresh logs", status=dict(sim=S["sim"], qemu=S["qemu"]))
    T["controller"] = S["controller"]
    T["recorder"] = S["recorder"]
    return T


@app.get("/api/live/joints")
@guarded
def live_joints():
    S = live.status()
    J = live.joints(S)
    if J is None:
        return dict(source="OFFLINE", reason="no running simulator with fresh logs")
    J["controller"] = S["controller"]
    J["qemu_running"] = S["qemu"]["running"]
    return J


@app.get("/api/model/so101")
@guarded
def so101_model():
    m = dict(model.model())
    m["model_source"] = m.pop("source")  # provenance of the MJCF file; `source` stays the data-mode label
    return dict(source="RECORDED", **m)


@app.get("/api/model/mesh/{name}")
@guarded
def so101_mesh(name: str):
    return FileResponse(model.mesh_path(name), media_type="model/stl", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/runs/trajectory")
@guarded
def run_trajectory(id: str):
    return dict(source="RECORDED", run=id, **runs.trajectory(id))


@app.get("/api/recordings/trajectory")
@guarded
def rec_trajectory(id: str):
    return dict(source="RECORDED", recording=id, **recordings.trajectory(id))


@app.get("/api/runs")
@guarded
def list_runs():
    r, _ = catalog.scan()
    return dict(source="RECORDED", runs=r)


@app.get("/api/runs/detail")
@guarded
def run_detail(id: str):
    r = catalog.find_run(id)
    if not r:
        raise FileNotFoundError(id)
    return dict(source="RECORDED", run=r)


@app.get("/api/runs/series")
@guarded
def run_series(id: str, points: int = 600):
    return dict(source="RECORDED", run=id, **runs.series(id, points))


@app.get("/api/runs/frame")
@guarded
def run_frame(id: str, index: int = 0):
    return dict(source="RECORDED", run=id, **runs.frame(id, index))


@app.get("/api/recordings")
@guarded
def list_recs():
    return dict(source="RECORDED", recordings=recordings.list_recordings())


@app.get("/api/recordings/summary")
@guarded
def rec_summary(id: str):
    return recordings.summary(id)


@app.get("/api/recordings/records")
@guarded
def rec_records(id: str, offset: int = 0, limit: int = Query(50, le=500), filter: str = "all"):
    return dict(source="RECORDED", **recordings.records(id, offset, limit, filter))


@app.get("/api/recordings/find")
@guarded
def rec_find(id: str, cycle: int):
    return dict(index=recordings.find_cycle(id, cycle))


@app.get("/api/recordings/record")
@guarded
def rec_record(id: str, i: int):
    return dict(source="RECORDED", **recordings.record(id, i))


@app.get("/api/datasets")
@guarded
def ds_list():
    return dict(source="RECORDED", sets=datasets.list_sets())


@app.get("/api/datasets/detail")
@guarded
def ds_detail(id: str):
    return datasets.get_set(id)


@app.get("/api/datasets/episode")
@guarded
def ds_episode(id: str, ep: int):
    return dict(source="RECORDED", **datasets.episode(id, ep))


@app.get("/api/integrity/proof")
@guarded
def integrity_proof(id: str, i: int | None = None, cycle: int | None = None):
    return integrity.proof(id, i=i, cycle=cycle)


@app.get("/api/benchmark")
@guarded
def bench():
    return benchmark.data()


@app.get("/api/benchmark/isolation")
@guarded
def bench_isolation():
    return benchmark.isolation()


@app.get("/api/events")
@guarded
def events(limit: int = 40):
    r, _ = catalog.scan()
    ev = []
    for x in r[:60]:
        if x.get("error"):
            ev.append(dict(t=x.get("started"), level="error", kind="parse", text="%s: %s" % (x["id"], x["error"]), source="ERROR"))
            continue
        vr = (x.get("verify_run") or {}).get("PASS")
        vrec = (x.get("verify_rec") or {}).get("PASS")
        lvl = "ok" if vr and (vrec in (None, True)) else ("warn" if vr is None else "error")
        txt = "%s · %s · verify_run %s%s" % (x["name"], x["platform"], {True: "PASS", False: "FAIL", None: "n/a"}[vr],
                                             "" if vrec is None else " · verify_rec %s" % ("PASS" if vrec else "FAIL"))
        ev.append(dict(t=x.get("started"), level=lvl, kind="run", text=txt, run=x["id"], source="RECORDED"))
    lv = [dict(t=time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(e["t"])), level=e["level"], kind=e["kind"],
               text=e["text"], source="LIVE") for e in live.live_events()]
    allev = sorted(ev + lv, key=lambda e: e["t"] or "", reverse=True)[:limit]
    return dict(events=allev)


class JobReq(BaseModel):
    kind: str
    recording: str | None = None
    duration: int = 30


@app.post("/api/jobs")
@guarded
def job_start(req: JobReq):
    try:
        return jobs.start(req.kind, req.recording, req.duration)
    except RuntimeError as e:
        raise HTTPException(409, dict(source="ERROR", error=str(e)))


@app.post("/api/jobs/stop-host-run")
@guarded
def job_stop():
    try:
        return jobs.stop_host_run()
    except RuntimeError as e:
        raise HTTPException(409, dict(source="ERROR", error=str(e)))


@app.get("/api/jobs")
def job_list():
    return dict(jobs=jobs.list_jobs())


class FaultReq(BaseModel):
    recording: str
    record_index: int | None = None
    scenarios: list[str] | None = None


@app.get("/api/faults")
@guarded
def faults_status():
    return faults.status()


@app.post("/api/faults/run")
@guarded
def faults_run(req: FaultReq):
    try:
        return faults.start(req.recording, req.record_index, req.scenarios)
    except (RuntimeError, ValueError) as e:
        raise HTTPException(409, dict(source="ERROR", error=str(e)))


@app.post("/api/faults/reset")
@guarded
def faults_reset():
    try:
        return faults.reset()
    except RuntimeError as e:
        raise HTTPException(409, dict(source="ERROR", error=str(e)))


@app.get("/api/file")
@guarded
def get_file(path: str):
    p = safe_path(path)
    if p.is_dir():
        raise PermissionError("directories are not served")
    return FileResponse(p, filename=p.name)


@app.exception_handler(HTTPException)
async def http_exc(request, exc):
    body = exc.detail if isinstance(exc.detail, dict) else dict(source="ERROR", error=str(exc.detail))
    return JSONResponse(body, status_code=exc.status_code)


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="ui")
