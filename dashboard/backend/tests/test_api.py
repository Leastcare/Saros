"""Dashboard adapter tests against the REAL SAROS evidence (read-only). Expected values come from the Phase 2-4
evidence files (verified there by verify_rec / quality / p4_analyze), not from the dashboard itself."""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from saros_dash.app import app  # noqa: E402
from saros_dash.paths import REPO  # noqa: E402

C = TestClient(app)
RUN2_REC = "evidence/v0.2/step4_integration/run2/rec_run2.bin"
STALL_REC = "evidence/v0.2/step4_integration/run3_stall/rec_run3_stall.bin"


def sha(p):
    return hashlib.sha256(open(REPO / p, "rb").read()).hexdigest()


def test_health_and_status_offline_when_nothing_runs():
    assert C.get("/api/health").json()["ok"]
    s = C.get("/api/status").json()
    assert s["mode"] in ("LIVE", "OFFLINE")
    if not s["sim"]["running"]:
        assert s["mode"] == "OFFLINE" and s["controller"]["state"] == "OFFLINE"
        t = C.get("/api/live/telemetry").json()
        assert t["source"] == "OFFLINE"


def test_run_catalogue_finds_all_phases_and_labels_recorded():
    r = C.get("/api/runs").json()
    assert r["source"] == "RECORDED"
    ids = {x["id"] for x in r["runs"]}
    assert "evidence/v0.4/runs/qnx_c4_rec_load_r1" in ids and "evidence/v0.2/step4_integration/run2" in ids
    assert "evidence/v0.1/step8b_priority_fix/i5_run1" in ids
    plat = {x["id"]: x["platform"] for x in r["runs"]}
    assert plat["evidence/v0.4/runs/qnx_c4_rec_load_r1"] == "qnx"
    assert plat["evidence/v0.4/runs/py_c4_rec_load_r1"] == "linux_python"
    assert plat["evidence/v0.1/step6_i1/run1"] == "host_fake_ctrl"
    q = next(x for x in r["runs"] if x["id"] == "evidence/v0.1/step8b_priority_fix/i5_run1")
    assert q["priority"]["checks_passed"] == 6000 and q["priority"]["current_min"] == 50


def test_recording_summary_matches_phase2_evidence():
    s = C.get("/api/recordings/summary", params=dict(id=RUN2_REC)).json()
    assert s["source"] == "RECORDED" and s["records"] == 5999 and s["file_crc_ok"]
    assert s["counts"] == dict(crc_fail=0, gap_events=0, missing=0, pairing_fail=0, nonfinite=0, filter_rejected=0)
    assert s["trailer"]["dropped_full"] == 0 and s["recorder_console"]["summary"]["integrity"] == "PASS"
    assert s["verify_rec"]["PASS"] is True
    assert [e["status"] for e in s["episode_status"]] == ["ACCEPT"] * 4 + ["REJECT"]


def test_stall_recording_shows_240_missing():
    s = C.get("/api/recordings/summary", params=dict(id=STALL_REC)).json()
    assert s["counts"]["missing"] == 240 and s["counts"]["gap_events"] == 1
    assert sum(b["gap"] for b in s["timeline"]) == 240
    g = C.get("/api/recordings/records", params=dict(id=STALL_REC, filter="gaps")).json()
    assert g["total"] == 1 and g["rows"][0]["gap_before"] == 240


def test_record_detail_crosschecks_simulator():
    d = C.get("/api/recordings/record", params=dict(id=RUN2_REC, i=1234)).json()
    assert d["crc_ok"] and d["pair_ok"] and all(j["action_eq_clamp"] for j in d["joints"])
    x = d["simulator_crosscheck"]
    assert x["action_matches_applied"] is True and x["obs_matches_sim_state"] is True
    assert x["applied_cmd"]["echo_sim_step"] == d["echo_sim_step"]


def test_corrupt_recording_is_flagged():
    p = "evidence/v0.3/step3_export/run1/inputs/rec_run2_bitflip.bin"
    s = C.get("/api/recordings/summary", params=dict(id=p)).json()
    assert s["file_crc_ok"] is False and s["counts"]["crc_fail"] == 1 and not s["file_gate"]["ok"]


def test_datasets_phase3():
    L = C.get("/api/datasets").json()["sets"]
    ids = {s["id"] for s in L}
    assert "evidence/v0.3/step3_export/run1/run2" in ids and "evidence/v0.3/step3_export/run1/corrupt_bitflip" in ids
    d = C.get("/api/datasets/detail", params=dict(id="evidence/v0.3/step3_export/run1/run2")).json()
    assert d["manifest"]["lerobot_version"] == "0.7.1" and d["info"]["accepted"]["total_frames"] == 5840
    assert d["validation"]["accepted"]["PASS"] is True
    assert [e["status"] for e in d["episodes"]] == ["ACCEPT"] * 4 + ["REJECT"]
    c = C.get("/api/datasets/detail", params=dict(id="evidence/v0.3/step3_export/run1/corrupt_bitflip")).json()
    assert c["manifest"]["status"] == "RECORDING_REJECTED" and "accepted" not in c["info"]
    e = C.get("/api/datasets/episode", params=dict(id="evidence/v0.3/step3_export/run1/run3_stall", ep=1)).json()
    assert e["status"] == "REJECT" and e["metrics"]["missing"]["missing_records"] == 240


def test_benchmark_recomputed_from_raw_matches_report():
    b = C.get("/api/benchmark").json()
    assert b["source"] == "RECORDED" and len(b["runs"]) == 24
    assert b["raw_verification"]["all_ok"] is True
    h = b["raw_verification"]["headline_c4"]["run_mean_pct"]
    assert abs(h["qnx"] - 0.156) < 0.001 and abs(h["py"] - 1.417) < 0.001
    assert all(len(r["hist"]) == len(b["hist_bins_ms"]) - 1 for r in b["runs"])
    assert any("QEMU TCG" in x for x in b["limitations"])


def test_errors_are_explicit():
    r = C.get("/api/recordings/summary", params=dict(id="evidence/v0.2/does_not_exist.bin"))
    assert r.status_code == 404 and r.json()["source"] == "ERROR"
    r = C.get("/api/file", params=dict(path="../../etc/passwd"))
    assert r.status_code == 403 and r.json()["source"] == "ERROR"
    r = C.get("/api/recordings/record", params=dict(id=RUN2_REC, i=999999))
    assert r.status_code == 404


def test_reads_do_not_modify_evidence():
    before = {p: sha(p) for p in (RUN2_REC, STALL_REC, "evidence/v0.4/analysis/per_run.json")}
    for p in (RUN2_REC, STALL_REC):
        C.get("/api/recordings/summary", params=dict(id=p))
        C.get("/api/recordings/record", params=dict(id=p, i=5))
    C.get("/api/benchmark")
    assert before == {p: sha(p) for p in before}


def test_events_never_label_recorded_as_live():
    ev = C.get("/api/events").json()["events"]
    assert ev and all(e["source"] in ("RECORDED", "ERROR") or e["kind"] in ("mode", "qemu", "sim", "rec", "job", "host_run") for e in ev)
