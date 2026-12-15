"""Recorder isolation monitor: every number must come from the Phase 4 evidence (checked here against the raw CSV,
read independently with the csv module, and against p4_analyze's per_run.json)."""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402
from saros_dash.app import app  # noqa: E402
from saros_dash.paths import REPO  # noqa: E402

C = TestClient(app)
A = REPO / "evidence" / "v0.4" / "analysis"


def raw():
    by = {}
    with open(A / "periods_raw.csv", newline="") as f:
        for r in csv.DictReader(f):
            by.setdefault(r["run_id"], []).append(float(r["period_ms"]))
    return by


def test_counts_and_values_match_raw_and_report():
    D = C.get("/api/benchmark/isolation").json()
    R = raw()
    rep = {m["run_id"]: m for m in json.load(open(A / "per_run.json"))["runs"]}
    assert D["source"] == "RECORDED" and D["n_runs"] == 24 == len(R)
    assert D["n_samples"] == sum(len(v) for v in R.values())
    seen = set()
    for g in D["groups"]:
        assert g["n_runs"] == 3 and g["n_samples"] == sum(len(R[r["run_id"]]) for r in g["runs"])
        for r in g["runs"]:
            p = R[r["run_id"]]
            seen.add(r["run_id"])
            assert abs(r["mean_ms"] - sum(p) / len(p)) < 1e-9 and r["max_ms"] == max(p)
            assert abs(r["mean_ms"] - rep[r["run_id"]]["period_mean_ms"]) < 1e-6
            assert abs(r["deadline_miss_pct"] - rep[r["run_id"]]["deadline_miss_pct"]) < 1e-9
            assert abs(r["deadline_miss_pct"] - 100 * sum(x > 11.0 for x in p) / len(p)) < 1e-9
            assert rep[r["run_id"]]["recorder"] == g["recorder"] and rep[r["run_id"]]["config"] == g["config"]
        if g["recorder"]:
            assert g["dropped"] == sum(int(rep[r["run_id"]]["rec_dropped_full"]) for r in g["runs"]) == 0
            assert g["written"] == sum(int(rep[r["run_id"]]["rec_written"]) for r in g["runs"])
            assert 1 <= g["max_batch"] <= g["capacity"]
            assert g["publish_mean_us"]["mean"] > 0
        else:
            assert g["dropped"] is None and g["publish_mean_us"] is None and g["max_batch"] is None
            assert all(r["ring"] is None for r in g["runs"])
    assert len(seen) == 24
    # headline consistency with the benchmark page: QNX c4 run-mean deadline miss
    c4q = next(g for g in D["groups"] if g["platform"] == "qnx" and g["config"] == "c4")
    assert abs(c4q["run_mean"]["deadline_miss_pct"]["mean"] - C.get("/api/benchmark").json()["raw_verification"]["headline_c4"]["run_mean_pct"]["qnx"]) < 1e-9


def test_overhead_only_compares_equivalent_configurations():
    D = C.get("/api/benchmark/isolation").json()
    assert {(d["platform"], d["load"], d["off"], d["on"]) for d in D["overhead"]} == {
        ("qnx", "quiet", "c1", "c2"), ("qnx", "busy", "c3", "c4"), ("py", "quiet", "c1", "c2"), ("py", "busy", "c3", "c4")}
    G = {(g["platform"], g["config"]): g for g in D["groups"]}
    for d in D["overhead"]:
        for k in ("mean_ms", "max_ms", "p99_ms", "deadline_miss_pct"):
            off = G[(d["platform"], d["off"])]["run_mean"][k]
            on = G[(d["platform"], d["on"])]["run_mean"][k]
            assert abs(d[k]["delta"] - (on["mean"] - off["mean"])) < 1e-12
            assert d[k]["overlap"] == (not (on["min"] > off["max"] or on["max"] < off["min"]))
    for k in ("ring_occupancy", "total_system_overhead"):
        assert "not measured" in D["unavailable"][k]
