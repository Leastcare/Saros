"""v0.3 quality / filtering tests (saros.recfile + saros.quality). Uses the real QNX recordings from evidence/v0.2
(run2: 0 drops; run3_stall: 240 real drops) and tampered copies written to tmp_path (sources never modified)."""
import json
import math
import os

import numpy as np
import pytest

from saros import quality
from saros.recfile import RecFile, fix_record_crcs, write_recfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN2 = os.path.join(ROOT, "evidence/v0.2/step4_integration/run2/rec_run2.bin")
RUN3 = os.path.join(ROOT, "evidence/v0.2/step4_integration/run3_stall/rec_run3_stall.bin")
TH = quality.DEFAULT_THRESHOLDS


def reports(path, th=None):
    rf = RecFile(path)
    gate, reps = quality.episode_reports(rf, dict(th or TH), "test")
    return gate, {r["sim_episode_id"]: r for r in reps}


def rewrite(tmp_path, name, fn=None, trailer=None, corrupt_file_crc=False, fix_crc=True):
    """Copy run2 with modified records/trailer into tmp_path; returns the new path."""
    rf = RecFile(RUN2)
    recs = rf.records.copy()
    if fn:
        recs = fn(recs)
    if fix_crc:
        fix_record_crcs(recs)
    t = {k: v for k, v in rf.trailer.items() if k not in ("magic", "version", "file_crc32")}
    t["records_written"] = len(recs)
    t.update(trailer or {})
    p = str(tmp_path / name)
    write_recfile(p, recs, header=dict(capacity=rf.header["capacity"]), trailer=t, corrupt_file_crc=corrupt_file_crc)
    return p


def test_normal_run2():
    gate, r = reports(RUN2)
    assert gate["ok"] and gate["accounting"]["accounting_closes"]
    assert [e for e in r if r[e]["status"] == "ACCEPT"] == [0, 1, 2, 3]
    assert r[4]["status"] == "REJECT" and r[4]["reasons"] == ["incomplete_episode: start=True end=False"]
    for e in range(4):
        m = r[e]["metrics"]
        assert m["frames"]["recorded"] == 1460 and m["missing"]["missing_records"] == 0
        assert m["pairing"]["errors"] == 0 and m["non_finite"]["total"] == 0
        assert m["joint_limits"]["action_violations"] == 0 and m["integrity"]["bad_crc_records"] == 0
    assert sum(r[e]["metrics"]["frames"]["recorded"] for e in r) == 5999


def test_real_dropped_records_run3():
    gate, r = reports(RUN3)
    assert gate["ok"]
    assert r[1]["status"] == "REJECT" and r[1]["metrics"]["missing"]["missing_records"] == 240
    assert r[1]["metrics"]["missing"]["gap_events"] == 1
    assert [e for e in r if r[e]["status"] == "ACCEPT"] == [0, 2, 3]


def test_rewrite_identity_accepts(tmp_path):
    gate, r = reports(rewrite(tmp_path, "same.bin"))
    assert gate["ok"] and [e for e in r if r[e]["status"] == "ACCEPT"] == [0, 1, 2, 3]


def test_corrupt_file_crc_rejects_all(tmp_path):
    gate, r = reports(rewrite(tmp_path, "badcrc.bin", corrupt_file_crc=True))
    assert not gate["ok"] and "file CRC-32 mismatch" in gate["errors"]
    assert all(x["status"] == "REJECT" and x["reasons"][0].startswith("file_integrity") for x in r.values())


def test_corrupt_record_crc(tmp_path):
    def f(recs):
        recs["obs_q"][3000, 1] += np.float32(1e-3)  # record 3000 (episode 2) altered, its CRC left stale
        return recs
    rf = RecFile(RUN2)
    recs = f(rf.records.copy())  # do NOT fix CRCs
    t = {k: v for k, v in rf.trailer.items() if k not in ("magic", "version", "file_crc32")}
    p = str(tmp_path / "recbad.bin")
    write_recfile(p, recs, trailer=t)
    gate, r = reports(p)
    assert gate["ok"]  # file CRC recomputed: only the record CRC catches it
    assert r[2]["status"] == "REJECT" and r[2]["metrics"]["integrity"]["bad_crc_records"] == 1
    assert [e for e in r if r[e]["status"] == "ACCEPT"] == [0, 1, 3]


def test_truncated_file_rejected(tmp_path):
    p = tmp_path / "trunc.bin"
    p.write_bytes(open(RUN2, "rb").read()[:-200])
    gate, r = reports(str(p))
    assert not gate["ok"] and all(x["status"] == "REJECT" for x in r.values())


def test_producer_not_done_rejected(tmp_path):
    gate, _ = reports(rewrite(tmp_path, "nodone.bin", trailer=dict(producer_done=0)))
    assert not gate["ok"] and any("producer_done" in e for e in gate["errors"])


def _drop(recs, a, b):
    return np.concatenate([recs[:a], recs[b:]])


def test_missing_records_accounted(tmp_path):
    rf = RecFile(RUN2)
    p = rewrite(tmp_path, "drop3.bin", fn=lambda r: _drop(r, 2000, 2003),
                trailer=dict(dropped_full=3, records_written=rf.trailer["records_written"] - 3))
    gate, r = reports(p)
    assert gate["ok"]
    m = r[1]["metrics"]["missing"]
    assert m["missing_records"] == 3 and m["gap_events"] == 1 and r[1]["status"] == "REJECT"
    assert r[1]["metrics"]["frames"]["expected"] == 1460


def test_missing_threshold_boundary(tmp_path):
    rf = RecFile(RUN2)
    p = rewrite(tmp_path, "drop3b.bin", fn=lambda r: _drop(r, 2000, 2003),
                trailer=dict(dropped_full=3, records_written=rf.trailer["records_written"] - 3))
    th = dict(TH, max_missing_records=3, max_missing_fraction=3 / 1460)
    assert reports(p, th)[1][1]["status"] == "ACCEPT"          # exactly at the limit: accepted
    th2 = dict(TH, max_missing_records=2, max_missing_fraction=1.0)
    assert reports(p, th2)[1][1]["status"] == "REJECT"         # one over: rejected
    th3 = dict(TH, max_missing_records=10, max_missing_fraction=2 / 1460)
    rr = reports(p, th3)[1][1]
    assert rr["status"] == "REJECT" and rr["reasons"][0].startswith("missing_fraction")


def test_unaccounted_sequence_gap_fails_gate(tmp_path):
    # records removed but the trailer claims nothing was dropped: loss accounting cannot close
    gate, r = reports(rewrite(tmp_path, "gap.bin", fn=lambda r: _drop(r, 4000, 4005)))
    assert not gate["ok"] and "trailer loss accounting does not close" in gate["errors"]
    assert r[2]["metrics"]["missing"]["missing_records"] == 5


def test_boundary_gap_charged_to_both_episodes(tmp_path):
    rf = RecFile(RUN2)
    p = rewrite(tmp_path, "bgap.bin", fn=lambda r: _drop(r, 1459, 1461),  # last of ep0 + first of ep1
                trailer=dict(dropped_full=2, records_written=rf.trailer["records_written"] - 2))
    gate, r = reports(p)
    assert gate["ok"]
    assert r[0]["metrics"]["missing"]["missing_records"] == 2 and r[1]["metrics"]["missing"]["missing_records"] == 2
    assert r[0]["status"] == r[1]["status"] == "REJECT"


def test_pairing_error_action(tmp_path):
    def f(recs):
        recs["action"][100, 0] = recs["action"][100, 0] + np.float32(0.01)
        return recs
    gate, r = reports(rewrite(tmp_path, "pair.bin", fn=f))
    assert r[0]["status"] == "REJECT" and r[0]["metrics"]["pairing"]["action_ne_clamped_target"] == 1
    assert any(x.startswith("pairing_errors") for x in r[0]["reasons"])


def test_pairing_error_observation_time(tmp_path):
    def f(recs):
        recs["obs_sim_time_ns"][3100] += 10_000_000  # observation no longer belongs to echo_sim_step
        return recs
    gate, r = reports(rewrite(tmp_path, "obst.bin", fn=f))
    assert r[2]["metrics"]["pairing"]["obs_time_vs_echo"] == 1 and r[2]["status"] == "REJECT"


def test_pairing_error_episode_and_flags(tmp_path):
    def f(recs):
        recs["obs_flags"][1459] = 0  # EPISODE_END flag removed from ep0's last frame
        return recs
    gate, r = reports(rewrite(tmp_path, "flags.bin", fn=f))
    m = r[0]["metrics"]
    assert m["pairing"]["flags_vs_echo"] == 1 and not m["completeness"]["has_episode_end"]
    assert r[0]["status"] == "REJECT"


def test_joint_limit_violation(tmp_path):
    def f(recs):
        recs["obs_target"][2500, 4] = np.float32(3.5)  # wrist_roll ctrlrange max 2.84121
        recs["action"][2500, 4] = np.float32(3.5)      # an out-of-range action (filter bypassed)
        return recs
    gate, r = reports(rewrite(tmp_path, "lim.bin", fn=f))
    m = r[1]["metrics"]
    assert m["joint_limits"]["action_violations"] == 1 and m["joint_limits"]["action_by_joint"]["wrist_roll"] == 1
    assert m["pairing"]["action_ne_clamped_target"] == 1  # clamp(3.5) = 2.84121 != 3.5
    assert any(x.startswith("action_limit_violations") for x in r[1]["reasons"])


def test_nonfinite_values_and_threshold(tmp_path):
    def f(recs):
        recs["obs_qd"][4500, 2] = np.float32("nan")
        return recs
    p = rewrite(tmp_path, "nan.bin", fn=f)
    gate, r = reports(p)
    assert r[3]["metrics"]["non_finite"]["obs_qd"] == 1 and r[3]["status"] == "REJECT"
    r2 = reports(p, dict(TH, max_nonfinite_values=1))[1]
    assert not any(x.startswith("nonfinite") for x in r2[3]["reasons"]) and r2[3]["status"] == "ACCEPT"


def test_nonfinite_action_inf(tmp_path):
    def f(recs):
        recs["action"][10, 5] = np.float32("inf")
        return recs
    gate, r = reports(rewrite(tmp_path, "inf.bin", fn=f))
    assert r[0]["metrics"]["non_finite"]["action"] == 1 and r[0]["status"] == "REJECT"


def test_timestamp_order_error(tmp_path):
    def f(recs):
        t = recs["t_cycle_ns"].copy()
        recs["t_cycle_ns"][200], recs["t_cycle_ns"][201] = t[201], t[200]
        return recs
    gate, r = reports(rewrite(tmp_path, "ts.bin", fn=f))
    assert r[0]["metrics"]["timestamps"]["order_errors"] >= 1 and r[0]["status"] == "REJECT"


def test_period_outlier_threshold_optional(tmp_path):
    def f(recs):
        recs["t_cycle_ns"][300:] += 50_000_000  # one 60 ms period
        return recs
    p = rewrite(tmp_path, "slow.bin", fn=f)
    r = reports(p)[1]
    assert r[0]["metrics"]["timestamps"]["period_outliers_gt_1_5x"] == 1 and r[0]["status"] == "ACCEPT"  # report only
    assert reports(p, dict(TH, max_period_outliers=0))[1][0]["status"] == "REJECT"


def test_repeatable_reports(tmp_path):
    a = quality.episode_reports(RecFile(RUN2), dict(TH), "x")
    b = quality.episode_reports(RecFile(RUN2), dict(TH), "x")
    assert json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def test_unknown_threshold_key(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"max_missing_recordz": 1}))
    with pytest.raises(SystemExit):
        quality.load_thresholds(str(p))


def test_write_reports_never_overwrites(tmp_path):
    rf = RecFile(RUN2)
    gate, reps = quality.episode_reports(rf, dict(TH), "x")
    quality.write_reports(str(tmp_path / "q"), gate, reps, RUN2, "x", TH)
    assert len(os.listdir(tmp_path / "q")) == 6
    with pytest.raises(FileExistsError):
        quality.write_reports(str(tmp_path / "q"), gate, reps, RUN2, "x", TH)
