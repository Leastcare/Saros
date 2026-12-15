"""Public read-only demo mode, tested against a real server process started with SAROS_DEPLOYMENT_MODE=demo on a
demo tree built from deploy/demo_manifest.json (the same build the Docker image runs)."""
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parents[1]
ORIGIN = "https://saros-demo.example.vercel.app"
PRIVATE = re.compile(r"(/home/(?!root/)[A-Za-z0-9_.-]+|/Users/|\\Users\\|/mnt/[a-z]/|/app/|/tmp/)")
sys.path.insert(0, str(REPO / "deploy"))
import build_demo_data as B  # noqa: E402


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    subprocess.run([sys.executable, str(REPO / "deploy" / "build_demo_data.py"), "build", "--out", str(out)], check=True,
                   capture_output=True)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = dict(os.environ, SAROS_DEPLOYMENT_MODE="demo", SAROS_REPO=str(out), SAROS_HOST=str(REPO / "host"),
               SAROS_CORS_ORIGINS=ORIGIN, HOME="/nonexistent-home")
    env.pop("SAROS_FAULT_ROOT", None)
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "saros_dash.app:app", "--app-dir", str(BACKEND), "--host",
                          "127.0.0.1", "--port", str(port), "--log-level", "warning"], env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    base = "http://127.0.0.1:%d" % port
    for _ in range(100):
        try:
            if httpx.get(base + "/api/health").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        p.kill()
        raise RuntimeError(p.stdout.read().decode())
    yield httpx.Client(base_url=base, timeout=60), p, out
    p.terminate()
    p.wait(10)


def children(pid):
    try:
        return open("/proc/%d/task/%d/children" % (pid, pid)).read().split()
    except OSError:
        return []


def test_health_status_offline_and_no_host_details(demo):
    C, p, _ = demo
    h = C.get("/api/health").json()
    assert h["mode"] == "demo" and h["read_only"] is True and h["test_hooks"] is False and h["data"]["files"] > 100
    assert "repo" not in h
    s = C.get("/api/status").json()
    assert s["mode"] == "OFFLINE" and s["source"] == "OFFLINE" and s["deployment"]["read_only"]
    assert s["qemu"] == {"running": False} and s["sim"] == {"running": False} and s["host_controller"] == []
    assert s["latest_recorded"]["recording"].endswith(".bin")
    assert C.get("/api/live/joints").json()["source"] == "OFFLINE"
    assert C.get("/api/live/telemetry").json()["source"] == "OFFLINE"
    assert C.get("/docs").status_code == 404 and C.get("/openapi.json").status_code == 404


def test_every_read_endpoint_works_on_packaged_data_and_leaks_nothing(demo):
    C, p, _ = demo
    rec = C.get("/api/status").json()["latest_recorded"]
    R2 = "evidence/v0.2/step4_integration/run2/rec_run2.bin"
    runs = C.get("/api/runs").json()["runs"]
    assert {r["id"] for r in runs} >= {"evidence/v0.2/step4_integration/run2", "evidence/v0.4/runs/qnx_c4_rec_load_r1"}
    assert all(not r["id"].startswith(("dashboard/", "runs/", "generated/")) for r in runs)
    recs = C.get("/api/recordings").json()["recordings"]
    assert not any("faults" in r["id"] for r in recs) and len(recs) >= 18
    sets = C.get("/api/datasets").json()["sets"]
    ex = next(s for s in sets if s["kind"] == "export" and s["id"].endswith("run1/run2"))
    mesh = next(iter(C.get("/api/model/so101").json()["meshes"]))
    urls = ["/api/runs/detail?id=" + rec["run"], "/api/runs/series?id=" + rec["run"], "/api/runs/frame?id=" + rec["run"],
            "/api/runs/trajectory?id=" + rec["run"], "/api/recordings/summary?id=" + R2, "/api/recordings/records?id=" + R2,
            "/api/recordings/find?id=%s&cycle=100" % R2, "/api/recordings/record?id=%s&i=5" % R2,
            "/api/recordings/trajectory?id=" + R2, "/api/datasets/detail?id=" + ex["id"],
            "/api/datasets/episode?id=%s&ep=0" % ex["id"], "/api/benchmark", "/api/benchmark/isolation",
            "/api/integrity/proof?id=%s&cycle=3001" % R2, "/api/events", "/api/jobs", "/api/faults",
            "/api/model/so101", "/api/model/mesh/" + mesh, "/api/file?path=evidence/v0.4/REPORT.md"]
    for u in urls:
        r = C.get(u)
        assert r.status_code == 200, (u, r.status_code, r.text[:200])
        if "json" in r.headers.get("content-type", ""):
            assert not PRIVATE.search(r.text), (u, PRIVATE.search(r.text).group(0))
            assert '"LIVE"' not in r.text or u.startswith("/api/events"), u
    assert C.get("/api/benchmark").json()["raw_verification"]["all_ok"] is True
    assert C.get("/api/benchmark/isolation").json()["n_runs"] == 24
    assert children(p.pid) == []  # nothing was spawned by any request


def test_integrity_and_pregenerated_fault_lab(demo):
    C, p, _ = demo
    ok = C.get("/api/integrity/proof", params=dict(id="evidence/v0.2/step4_integration/run2/rec_run2.bin", cycle=3001)).json()
    assert ok["verdict"] == "PASS" and ok["source"] == "RECORDED" and ok["crosscheck_source"]
    bad = C.get("/api/integrity/proof", params=dict(id="evidence/v0.2/step4_integration/run2/negative/rec_bitflip.bin", i=10)).json()
    assert bad["verdict"] == "FAIL" and "CRC mismatch" in bad["explanation"]
    F = C.get("/api/faults").json()
    assert F["source"] == "GENERATED" and F["read_only"] and F["pregenerated"] and not F["running"]
    s = F["last"]["summary"]
    assert s["injected"] == 5 == s["detected"] and s["not_detected"] == 0 and s["control_pass"]
    for r in F["last"]["results"]:
        assert r["meta"]["copy"].startswith("generated/faults/")
        if r["key"] == "control":
            continue
        q = C.get("/api/integrity/proof", params=dict(id=r["inspect"]["recording"], i=r["inspect"]["i"])).json()
        assert q["test_copy"] and q["source"] == "GENERATED" and q["verdict"] == "FAIL", r["key"]


def test_writes_are_refused_by_the_backend(demo):
    C, p, out = demo
    before = sorted(str(x.relative_to(out)) for x in out.rglob("*"))
    for path, body in (("/api/jobs", dict(kind="host_run", duration=15)), ("/api/jobs", dict(kind="quality", recording="x")),
                       ("/api/jobs/stop-host-run", {}), ("/api/faults/run", dict(recording="evidence/v0.2/step4_integration/run2/rec_run2.bin")),
                       ("/api/faults/reset", {})):
        r = C.post(path, json=body)
        assert r.status_code == 403 and r.json()["read_only"] is True, path
    for m in ("PUT", "DELETE", "PATCH"):
        assert C.request(m, "/api/faults").status_code == 403
    assert children(p.pid) == []
    assert sorted(str(x.relative_to(out)) for x in out.rglob("*")) == before  # nothing written


@pytest.mark.parametrize("path", [
    "../../etc/passwd", "/etc/passwd", "evidence/../../etc/passwd", "evidence/%2e%2e/%2e%2e/etc/passwd",
    "dashboard/var/live", "MANIFEST.json/../../etc/hosts", "evidence\\v0.4\\REPORT.md", "evidence/v0.4/REPORT.md\x00.txt",
    "evidence/v0.4/runs/qnx_c4_rec_load_r1/00_env.txt", "evidence/v0.4/runs/qnx_c4_rec_load_r1/sim_server.log",
    "host/saros/quality.py", "third_party/so101/scene.xml", ".git/config", "~/.ssh/id_ed25519", "evidence",
    "generated/faults"])
def test_file_access_is_allowlisted(demo, path):
    C, p, _ = demo
    r = C.get("/api/file", params=dict(path=path))
    assert r.status_code in (403, 404), (path, r.status_code)
    assert not PRIVATE.search(r.text) and "root:" not in r.text


def test_cors_only_for_the_configured_origin(demo):
    C, p, _ = demo
    ok = C.get("/api/health", headers=dict(Origin=ORIGIN))
    assert ok.headers.get("access-control-allow-origin") == ORIGIN and "access-control-allow-credentials" not in ok.headers
    bad = C.get("/api/health", headers=dict(Origin="https://evil.example"))
    assert "access-control-allow-origin" not in bad.headers
    pre = C.options("/api/faults/run", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
    assert pre.status_code == 400 or "POST" not in pre.headers.get("access-control-allow-methods", "")
    assert ok.headers.get("x-content-type-options") == "nosniff"
    # a refused write from the configured origin is still readable by that origin (CORS is the outer layer)
    r = C.post("/api/faults/reset", headers=dict(Origin=ORIGIN))
    assert r.status_code == 403 and r.headers.get("access-control-allow-origin") == ORIGIN


def test_packaged_files_match_manifest_and_redaction_is_reversible(demo):
    _, _, out = demo
    M = json.load(open(out / "MANIFEST.json"))
    assert len(M["files"]) == len(list(p for p in out.rglob("*") if p.is_file())) - 1
    for f in M["files"]:
        data = (out / f["path"]).read_bytes()
        assert B.sha(data) == f["sha256"]
        src = (REPO / f["source"]).read_bytes()
        assert B.sha(src) == f["source_sha256"], f["source"]  # original evidence unchanged
        if f["transform"]:
            prefixes = set(B.HOME_RE.findall(src))
            assert len(prefixes) == 1
            assert data.replace(b"~/", prefixes.pop()) == src  # only the home prefix differs
        else:
            assert data == src
        assert f["kind"] in ("RECORDED", "GENERATED", "ASSET")
        assert (f["kind"] == "GENERATED") == f["path"].startswith("generated/")
