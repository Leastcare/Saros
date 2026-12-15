"""Integrity proof viewer: per-record verdicts must be the per-record form of the EXISTING validators.
Real evidence and the rec_tamper negative controls (evidence/v0.2/.../negative) are only read."""
import hashlib
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402
from saros import quality  # noqa: E402
from saros_dash import integrity  # noqa: E402
from saros_dash.app import app  # noqa: E402
from saros_dash.paths import REPO  # noqa: E402

C = TestClient(app)
RUN2 = "evidence/v0.2/step4_integration/run2/rec_run2.bin"
STALL = "evidence/v0.2/step4_integration/run3_stall/rec_run3_stall.bin"
NEG = "evidence/v0.2/step4_integration/run2/negative/rec_%s.bin"
QNX4 = "evidence/v0.4/runs/qnx_c4_rec_load_r1/rec_qnx_c4_rec_load_r1.bin"
ALL = [RUN2, STALL, QNX4] + [NEG % k for k in ("bitflip", "swap_action", "obs_shift", "drop_record")]


def sha(p):
    return hashlib.sha256(open(REPO / p, "rb").read()).hexdigest()


def test_per_record_rules_equal_quality_counts_per_episode():
    for rec in ALL:
        K = integrity.checks(rec)
        rf = K["rf"]
        R = rf.records
        _, reps = quality.episode_reports(rf, dict(quality.DEFAULT_THRESHOLDS), "t")
        fr = R["filter_rc"]
        for rep in reps:
            idx = np.nonzero(R["obs_episode_id"] == rep["sim_episode_id"])[0]
            P = rep["metrics"]["pairing"]
            assert rep["metrics"]["integrity"]["bad_crc_records"] == int((~K["crc_ok"][idx]).sum()), rec
            assert P["obs_time_vs_echo"] == int((~K["t_ok"][idx]).sum()), rec
            assert P["episode_id_vs_echo"] == int((~K["ep_ok"][idx]).sum()), rec
            assert P["flags_vs_echo"] == int((~K["flags_ok"][idx]).sum()), rec
            assert P["action_ne_clamped_target"] == int(((fr[idx] == 0) & ~K["clamp_ok"][idx]).sum()), rec
            assert P["held_action_changed"] == sum(K["hold"][k] is False for k in idx), rec
            assert P["cycle_not_increasing"] == int((~K["cyc_ok"][idx] & K["same_ep_prev"][idx]).sum()), rec
            assert P["echo_decreasing"] == int((~K["echo_ok"][idx] & K["same_ep_prev"][idx]).sum()), rec
            assert rep["metrics"]["missing"]["seq_order_errors"] == int((K["gap"][idx] < 0).sum()), rec
        # sequence gaps in the file == the producer's dropped counter for unmodified recordings (verify_rec R3 rule)
        if "/negative/" not in rec:
            assert int(K["gap"][K["gap"] > 0].sum()) == int(rf.trailer["dropped_full"]), rec


def test_clean_cycle_passes_with_independent_simulator_check():
    before = sha(RUN2)
    p = C.get("/api/integrity/proof", params=dict(id=RUN2, cycle=3001)).json()
    assert p["verdict"] == "PASS" and p["cycle"] == 3001 and p["requested_found"]
    keys = {c["key"]: c["ok"] for c in p["checks"]}
    assert keys == dict(crc=True, sequence=True, step=True, pairing=True, order=True, finite=True, file=True, sim_action=True, sim_obs=True)
    assert p["explanation"].startswith("PASS: CRC valid, sequence continuous")
    assert p["source"] == "RECORDED" and not p["test_copy"]
    assert p["episode_verdict"]["status"] == "ACCEPT" and p["file_gate"]["ok"] and p["failing_records"]["count"] == 0
    assert p["prev"]["cycle"] == 3000 and p["next"]["cycle"] == 3002
    assert sha(RUN2) == before


def test_sequence_gap_is_reported_at_the_first_record_after_the_stall():
    p = integrity.proof(STALL, i=2091)
    assert p["verdict"] == "FAIL" and p["gap_before"] == 240
    seq = next(c for c in p["checks"] if c["key"] == "sequence")
    assert not seq["ok"] and "240 record(s) missing" in seq["detail"]
    assert "Sequence gap" in p["explanation"]
    assert p["episode_verdict"]["status"] == "REJECT"
    # a cycle inside the gap is not in the file: the viewer says so and shows the next recorded cycle
    c = integrity.proof(STALL, cycle=int(p["cycle"]) - 5)
    assert c["requested_found"] is False and c["cycle"] == p["cycle"]


def test_negative_controls_fail_for_the_injected_reason():
    b = integrity.proof(NEG % "bitflip", i=10)
    assert b["verdict"] == "FAIL" and "CRC mismatch" in b["explanation"]
    assert b["crosscheck_source"]["dir"].endswith("step4_integration/run2")
    assert not b["file_gate"]["ok"]
    s = integrity.proof(NEG % "swap_action", i=100)
    ks = {c["key"]: c["ok"] for c in s["checks"]}
    assert not ks["pairing"] and not ks["sim_action"] and ks["crc"]
    o = integrity.proof(NEG % "obs_shift", i=200)
    ko = {c["key"]: c["ok"] for c in o["checks"]}
    assert not ko["step"] and not ko["sim_obs"] and "Simulator step ID mismatch" in o["explanation"]
    d = integrity.proof(NEG % "drop_record", i=50)
    assert "Sequence gap: 1 record(s) missing" in d["explanation"]
    for k in ("bitflip", "swap_action", "obs_shift", "drop_record"):
        assert integrity.proof(NEG % k, i=0)["failing_records"]["count"] >= 1


def test_bad_requests_are_explicit_errors():
    assert C.get("/api/integrity/proof", params=dict(id=RUN2, i=10 ** 6)).status_code == 404
    assert C.get("/api/integrity/proof", params=dict(id="../../etc/passwd")).status_code in (403, 404)
