"""SAROS v0.3: per-episode quality reports and threshold-based acceptance for saros-rec recordings.

Every metric is computed from the recording itself (records, record CRCs, trailer counters) or from metadata
named explicitly in the report ("metadata" block: SO-101 ctrlrange from saros.limits, episode length and control
period from saros.demos). Episodes are the simulator's episodes: records are grouped by obs_episode_id.

File-level gate (applies to every episode): structure, trailer, file CRC-32, producer_done, recorder error counters.
If the file gate fails, every episode is REJECTED (reason "file_integrity").

Per-episode metrics
  frames            records in the episode; expected_frames (frames + missing); sim_step range
  missing           records dropped by the producer, from sequence-number gaps (gap before a record is charged to
                    that record's episode; a gap at an episode boundary is charged to BOTH episodes)
  integrity         records failing magic/version/CRC-32
  pairing           echo/obs consistency (obs_sim_time_ns == echo_sim_step * period, episode id and START/END flags
                    agree with echo_sim_step), action == clamp(target) bit-exact for filter_rc 0, action == previous
                    action for filter_rc 1 (hold), echo_sim_step non-decreasing, cycle strictly increasing
  non_finite        NaN/Inf in observation (q, qd, target) or action
  joint_limits      action outside the SO-101 ctrlrange (float32), observed q outside the ctrlrange (reported)
  timestamps        t_cycle_ns strictly increasing; period statistics [QEMU TCG emulation for guest runs]
  completeness      EPISODE_START frame at the first sim step, EPISODE_END frame at the last sim step of the episode
Thresholds are configurable (JSON); a metric passes if value <= threshold. Rejected episodes are kept (never deleted).
"""
import argparse
import hashlib
import json
import math
import os

import numpy as np

from . import demos, limits, wire
from .recfile import REC_MAGIC, RecFile

J = wire.JOINT_NAMES
F32_LO = np.array(limits.LO, dtype=np.float32)
F32_HI = np.array(limits.HI, dtype=np.float32)
PERIOD_NS = int(round(demos.STEP_S * 1e9))

DEFAULT_THRESHOLDS = {
    "max_missing_records": 0,          # dropped records charged to the episode
    "max_missing_fraction": 0.0,       # missing / expected_frames
    "max_bad_crc_records": 0,
    "max_pairing_errors": 0,
    "max_nonfinite_values": 0,
    "max_action_limit_violations": 0,
    "max_obs_q_limit_violations": 0,
    "max_timestamp_order_errors": 0,
    "require_complete_episode": True,  # EPISODE_START and EPISODE_END present at the right sim steps
    "min_frames": 1,
    "max_period_outliers": None,       # periods > 1.5 x nominal; None = report only (TCG timing is not a gate)
}


def load_thresholds(path=None):
    t = dict(DEFAULT_THRESHOLDS)
    if path:
        user = json.load(open(path))
        unknown = set(user) - set(t)
        if unknown:
            raise SystemExit("unknown threshold keys: %s" % sorted(unknown))
        t.update(user)
    return t


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _bits(a):
    return np.ascontiguousarray(a, dtype=np.float32).view(np.uint32)


def clamp_f32(x):
    """Same rule as qnx/common/saros_clamp.c: x < lo ? lo : (x > hi ? hi : x), in float32."""
    x = np.asarray(x, dtype=np.float32)
    return np.where(x < F32_LO, F32_LO, np.where(x > F32_HI, F32_HI, x)).astype(np.float32)


def file_gate(rf):
    t = rf.trailer
    acc = {}
    if t:
        acc = dict(attempts=t["attempts"], written=t["records_written"], dropped_full=t["dropped_full"],
                   pair_errors=t["pair_errors"], final_actions=t["final_actions"], notify_fail=t["notify_fail"],
                   accounting_closes=t["records_written"] + t["dropped_full"] == t["attempts"]
                   and t["attempts"] + t["pair_errors"] == t["final_actions"])
    errors = list(rf.errors)
    if acc and not acc["accounting_closes"]:
        errors.append("trailer loss accounting does not close")
    return dict(ok=not errors, errors=errors, file_crc_ok=rf.file_crc_ok, header=rf.header,
                trailer=rf.trailer, accounting=acc)


def episode_reports(rf, thresholds, source_sha256, external=None):
    """Return (gate, [report per episode, ordered by sim episode id]). Pure function of the recording + metadata."""
    gate = file_gate(rf)
    R = rf.records
    n = len(R)
    ok_crc = rf.rec_crc_ok & (R["magic"] == REC_MAGIC) & (R["version"] == 1) if n else np.zeros(0, bool)
    seq = R["seq"].astype(np.int64)
    # gap before each record (record 0: gap from seq 0)
    gap_before = np.empty(n, dtype=np.int64)
    if n:
        gap_before[0] = seq[0]
        gap_before[1:] = seq[1:] - seq[:-1] - 1
    ep_of = R["obs_episode_id"].astype(np.int64)
    trailing_missing = max(0, int(rf.trailer.get("attempts", 0)) - (int(seq[-1]) + 1 if n else 0))
    EP = demos.EPISODE_STEPS
    reports = []
    for ep in sorted(set(ep_of.tolist())):
        idx = np.nonzero(ep_of == ep)[0]
        r = R[idx]
        first, last = int(idx[0]), int(idx[-1])
        # missing: gaps before records of this episode; a boundary gap (previous record in another episode) is
        # charged to both episodes; records dropped after the last record are charged to the last episode
        g = gap_before[idx].copy()
        g[g < 0] = 0
        missing = int(g.sum())
        gap_events = int((g > 0).sum())
        if last + 1 < n and gap_before[last + 1] > 0:
            missing += int(gap_before[last + 1])
            gap_events += 1
        if last == n - 1 and trailing_missing:
            missing += trailing_missing
            gap_events += 1
        seq_order_errors = int((gap_before[idx] < 0).sum())
        bad_crc = int((~ok_crc[idx]).sum())
        echo = r["echo_sim_step"].astype(np.int64)
        # pairing (internal, from the record contents)
        e_time = int((r["obs_sim_time_ns"].astype(np.int64) != echo * PERIOD_NS).sum())
        e_ep = int((echo // EP != ep).sum())
        local = echo % EP
        e_flags = int(((((r["obs_flags"] & wire.ST_EPISODE_START) != 0) != (local == 0)) |
                       (((r["obs_flags"] & wire.ST_EPISODE_END) != 0) != (local == EP - 1))).sum())
        fr0 = r["filter_rc"] == 0
        e_clamp = int((np.any(_bits(r["action"]) != _bits(clamp_f32(r["obs_target"])), axis=1) & fr0).sum())
        held = np.nonzero(r["filter_rc"] == 1)[0]
        e_hold = 0
        hold_unverifiable = 0
        for k in held:
            gi = idx[k]
            if gi == 0 or R["cycle"][gi - 1] + 1 != R["cycle"][gi]:
                hold_unverifiable += 1
            elif np.any(_bits(R["action"][gi]) != _bits(R["action"][gi - 1])):
                e_hold += 1
        e_fr = int((r["filter_rc"] > 1).sum())
        e_echo_dec = int((np.diff(echo) < 0).sum()) if len(r) > 1 else 0
        cyc = r["cycle"].astype(np.int64)
        e_cyc = int((np.diff(cyc) <= 0).sum()) if len(r) > 1 else 0
        pairing_errors = e_time + e_ep + e_flags + e_clamp + e_hold + e_fr + e_echo_dec + e_cyc
        echo_reused = int((np.diff(echo) == 0).sum()) if len(r) > 1 else 0
        # non-finite
        nf = {k: int((~np.isfinite(r[k])).sum()) for k in ("obs_q", "obs_qd", "obs_target", "action")}
        # joint limits (finite values only; non-finite counted above)
        a = r["action"]
        q = r["obs_q"]
        a_viol = {J[j]: int(((a[:, j] < F32_LO[j]) | (a[:, j] > F32_HI[j])).sum()) for j in range(6)}
        q_viol = {J[j]: int(((q[:, j] < F32_LO[j]) | (q[:, j] > F32_HI[j])).sum()) for j in range(6)}
        # timestamps [guest CLOCK_MONOTONIC; QEMU TCG emulation for guest recordings]
        t = r["t_cycle_ns"].astype(np.int64)
        d = np.diff(t) if len(t) > 1 else np.zeros(0, np.int64)
        ts_order = int((d <= 0).sum())
        contiguous = np.diff(cyc) == 1 if len(cyc) > 1 else np.zeros(0, bool)
        dc = d[contiguous] if len(d) else d
        outliers = int((dc > 1.5 * PERIOD_NS).sum())
        expected = len(r) + missing
        has_start = bool(np.any((local == 0) & ((r["obs_flags"] & wire.ST_EPISODE_START) != 0)))
        has_end = bool(np.any((local == EP - 1) & ((r["obs_flags"] & wire.ST_EPISODE_END) != 0)))
        m = dict(
            frames=dict(recorded=int(len(r)), expected=int(expected), first_record_index=first, last_record_index=last,
                        sim_step_first=int(echo.min()), sim_step_last=int(echo.max()),
                        cycle_first=int(cyc[0]), cycle_last=int(cyc[-1])),
            missing=dict(missing_records=missing, gap_events=gap_events,
                         missing_fraction=missing / expected if expected else 0.0, seq_order_errors=seq_order_errors),
            integrity=dict(bad_crc_records=bad_crc, file_gate_ok=gate["ok"], file_crc_ok=rf.file_crc_ok),
            pairing=dict(errors=pairing_errors, obs_time_vs_echo=e_time, episode_id_vs_echo=e_ep, flags_vs_echo=e_flags,
                         action_ne_clamped_target=e_clamp, held_action_changed=e_hold,
                         held_unverifiable=hold_unverifiable, bad_filter_rc=e_fr, echo_decreasing=e_echo_dec,
                         cycle_not_increasing=e_cyc, info_echo_reused_frames=echo_reused,
                         info_target_rejected_frames=int(len(held))),
            non_finite=dict(total=sum(nf.values()), **nf),
            joint_limits=dict(action_violations=sum(a_viol.values()), action_by_joint=a_viol,
                              obs_q_violations=sum(q_viol.values()), obs_q_by_joint=q_viol),
            timestamps=dict(source="guest CLOCK_MONOTONIC t_cycle_ns (QEMU TCG emulation for QEMU recordings)",
                            order_errors=ts_order,
                            period_ms_min=float(dc.min() / 1e6) if len(dc) else None,
                            period_ms_mean=float(dc.mean() / 1e6) if len(dc) else None,
                            period_ms_max=float(dc.max() / 1e6) if len(dc) else None,
                            period_outliers_gt_1_5x=outliers,
                            obs_sim_time_monotonic=bool(np.all(np.diff(r["obs_sim_time_ns"].astype(np.int64)) >= 0))),
            completeness=dict(has_episode_start=has_start, has_episode_end=has_end,
                              complete=has_start and has_end),
        )
        reasons = []
        T = thresholds

        def chk(name, value, limit):
            if limit is not None and value > limit:
                reasons.append("%s=%s > %s" % (name, value, limit))

        if not gate["ok"]:
            reasons.append("file_integrity: " + "; ".join(gate["errors"]))
        chk("missing_records", missing, T["max_missing_records"])
        chk("missing_fraction", m["missing"]["missing_fraction"], T["max_missing_fraction"])  # exact value, no rounding
        chk("bad_crc_records", bad_crc, T["max_bad_crc_records"])
        chk("pairing_errors", pairing_errors, T["max_pairing_errors"])
        chk("nonfinite_values", m["non_finite"]["total"], T["max_nonfinite_values"])
        chk("action_limit_violations", m["joint_limits"]["action_violations"], T["max_action_limit_violations"])
        chk("obs_q_limit_violations", m["joint_limits"]["obs_q_violations"], T["max_obs_q_limit_violations"])
        chk("timestamp_order_errors", ts_order, T["max_timestamp_order_errors"])
        chk("period_outliers", outliers, T["max_period_outliers"])
        if T["require_complete_episode"] and not m["completeness"]["complete"]:
            reasons.append("incomplete_episode: start=%s end=%s" % (has_start, has_end))
        if len(r) < T["min_frames"]:
            reasons.append("frames=%d < min_frames %d" % (len(r), T["min_frames"]))
        rep = dict(schema="saros.episode_quality/1", source_file_sha256=source_sha256, sim_episode_id=int(ep),
                   status="ACCEPT" if not reasons else "REJECT", reasons=reasons, metrics=m, thresholds=T,
                   metadata=dict(ctrlrange_lo=list(map(float, F32_LO)), ctrlrange_hi=list(map(float, F32_HI)),
                                 ctrlrange_source="saros.limits (SO-101 MJCF actuator ctrlrange)",
                                 episode_steps=EP, control_period_ns=PERIOD_NS,
                                 episode_source="saros.demos.EPISODE_STEPS / STEP_S", joint_names=list(J),
                                 external_verification=external))
        reports.append(rep)
    return gate, reports


def write_reports(out_dir, gate, reports, src, src_sha, thresholds):
    os.makedirs(out_dir, exist_ok=True)
    for rep in reports:
        with open(os.path.join(out_dir, "episode_%04d.json" % rep["sim_episode_id"]), "x") as f:
            json.dump(rep, f, indent=2, sort_keys=True)
    summ = dict(schema="saros.recording_quality/1", source_file=os.path.basename(src), source_file_sha256=src_sha,
                file_gate=gate, thresholds=thresholds, episodes=len(reports),
                accepted=[r["sim_episode_id"] for r in reports if r["status"] == "ACCEPT"],
                rejected={r["sim_episode_id"]: r["reasons"] for r in reports if r["status"] == "REJECT"})
    with open(os.path.join(out_dir, "summary.json"), "x") as f:
        json.dump(summ, f, indent=2, sort_keys=True, default=str)
    return summ


def load_external(path):
    """Optional: verify_rec JSON (Phase 2 independent check vs the simulator logs), recorded as metadata."""
    if not path:
        return None
    d = json.load(open(path))
    return dict(tool="saros.verify_rec", file=os.path.basename(path), PASS=d.get("PASS"),
                checks={k: v.get("ok") for k, v in d.get("checks", {}).items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rec", required=True)
    ap.add_argument("--out", required=True, help="output directory for episode_XXXX.json + summary.json")
    ap.add_argument("--thresholds", help="JSON file overriding DEFAULT_THRESHOLDS")
    ap.add_argument("--verify-rec-json", help="optional verify_rec result (recorded as external metadata)")
    a = ap.parse_args()
    th = load_thresholds(a.thresholds)
    rf = RecFile(a.rec)
    sha = sha256_file(a.rec)
    gate, reps = episode_reports(rf, th, sha, load_external(a.verify_rec_json))
    s = write_reports(a.out, gate, reps, a.rec, sha, th)
    print(json.dumps(dict(file_gate_ok=gate["ok"], episodes=s["episodes"], accepted=s["accepted"],
                          rejected=s["rejected"]), indent=1, default=str))


if __name__ == "__main__":
    main()
