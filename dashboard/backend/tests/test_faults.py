"""Fault-injection lab: faults go only into copies; detection is what the real validators report.
Uses dashboard/var/faults_test/ (removed at the end); evidence is only read."""
import hashlib
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402
from saros_dash import faults, integrity  # noqa: E402
from saros_dash.app import app  # noqa: E402
from saros_dash.paths import REPO, VAR  # noqa: E402

C = TestClient(app)
SRC = "evidence/v0.2/step4_integration/run2/rec_run2.bin"


def sha(p):
    return hashlib.sha256(open(REPO / p, "rb").read()).hexdigest()


@pytest.fixture(scope="module")
def lab():
    old = faults.ROOT
    faults.ROOT = VAR / "faults_test"
    if faults.ROOT.exists():
        faults.reset()
    before = sha(SRC)
    faults.start(SRC, record_index=2500)
    t0 = time.time()
    while faults.status()["running"] and time.time() - t0 < 600:
        time.sleep(0.5)
    st = faults.status()
    yield st, before
    faults.reset()
    assert not faults.ROOT.exists()
    faults.ROOT = old


def test_every_fault_detected_by_the_real_validators(lab):
    st, before = lab
    assert st["error"] is None, st["error"]
    L = st["last"]
    s = L["summary"]
    assert s["injected"] == 5 and s["detected"] == 5 and s["not_detected"] == 0 and s["validator_errors"] == 0
    assert s["control_pass"] and s["control_verify_rec"] is True
    assert s["source_unchanged"] and sha(SRC) == before
    R = {r["key"]: r for r in L["results"]}
    assert R["control"]["quality"]["file_gate_ok"] and R["control"]["verify_rec"]["PASS"]
    ep = R["crc_corruption"]["meta"]["episode"]
    # the validators' own words
    assert "file CRC-32 mismatch" in R["crc_corruption"]["quality"]["file_gate_errors"]
    assert {"R1_file_structure", "R2_record_integrity"} <= set(R["crc_corruption"]["verify_rec"]["failed"])
    assert "R3_loss_accounting" in R["missing_record"]["verify_rec"]["failed"]
    assert any("loss accounting" in e for e in R["missing_record"]["quality"]["file_gate_errors"])
    assert any("missing_records=3" in x for x in R["sequence_gap"]["affected_episode_reasons"])
    assert "R3_loss_accounting" in R["sequence_gap"]["verify_rec"]["failed"]
    assert not R["recorder_interruption"]["quality"]["file_gate_ok"]
    assert R["recorder_interruption"]["quality"]["accepted"] == []
    assert any("pairing_errors" in x for x in R["mismatched_observation"]["affected_episode_reasons"])
    assert "R6_observation_pairing" in R["mismatched_observation"]["verify_rec"]["failed"]
    for k, r in R.items():
        if k != "control":
            assert r["affected_episode_status"] == "REJECT" and r["meta"]["episode"] == ep and r["meta"]["cycle"] == 2501


def test_copies_are_isolated_and_inspectable(lab):
    st, _ = lab
    R = {r["key"]: r for r in st["last"]["results"]}
    for r in R.values():
        assert r["meta"]["copy"].startswith("dashboard/var/faults_test/")
    assert not any("var/faults" in x["id"] for x in C.get("/api/recordings").json()["recordings"])
    p = integrity.proof(R["crc_corruption"]["inspect"]["recording"], i=R["crc_corruption"]["inspect"]["i"])
    assert p["test_copy"] and p["source"] == "GENERATED" and p["verdict"] == "FAIL" and "CRC mismatch" in p["explanation"]
    m = integrity.proof(R["mismatched_observation"]["inspect"]["recording"], i=R["mismatched_observation"]["inspect"]["i"])
    assert "Simulator step ID mismatch" in m["explanation"] and m["crosscheck_source"]["dir"].endswith("run2")


def test_unclean_or_tampered_sources_are_refused():
    r = C.post("/api/faults/run", json=dict(recording="evidence/v0.2/step4_integration/run3_stall/rec_run3_stall.bin"))
    assert r.status_code == 409 and "clean" in r.json()["error"]
    r = C.post("/api/faults/run", json=dict(recording="evidence/v0.2/step4_integration/run2/negative/rec_bitflip.bin"))
    assert r.status_code == 409
