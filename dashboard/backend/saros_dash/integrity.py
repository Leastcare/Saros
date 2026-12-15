"""Action-observation integrity proof for ONE control cycle of a recorder file.

No new validation rules: every per-record check below is the per-record form of a rule the existing validators
already apply, with their own constants and functions:
  saros.quality.episode_reports  integrity (magic/version/CRC-32), missing (sequence gaps), pairing (obs_sim_time ==
                                 echo * period, episode id and START/END flags vs echo, action == clamp(target) for
                                 filter_rc 0, held action == previous action for filter_rc 1, filter_rc <= 1, echo
                                 non-decreasing, cycle strictly increasing), non-finite
  saros.verify_rec R5 / R6       (independent) record vs the simulator's own logs, via recordings.record()
tests/test_integrity.py proves that, per episode, these per-record counts equal saros.quality's own counts on real
and tampered recordings. The episode verdict and the file gate shown with the proof come from saros.quality itself.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import paths as _paths  # noqa: F401  (puts host/ on sys.path before the saros imports)
from saros import demos, quality, wire

from . import recordings
from .paths import REPO, safe_path

EP = demos.EPISODE_STEPS
PERIOD_NS = quality.PERIOD_NS


@lru_cache(maxsize=12)
def _checks(relpath, mtime):
    rf, crc_ok, gap, pair_ok, nonfinite = recordings.load(relpath)
    R = rf.records
    n = len(R)
    echo = R["echo_sim_step"].astype(np.int64)
    ep = R["obs_episode_id"].astype(np.int64)
    local = echo % EP
    fl = R["obs_flags"]
    t_ok = R["obs_sim_time_ns"].astype(np.int64) == echo * PERIOD_NS
    ep_ok = echo // EP == ep
    flags_ok = ~((((fl & wire.ST_EPISODE_START) != 0) != (local == 0)) | (((fl & wire.ST_EPISODE_END) != 0) != (local == EP - 1)))
    fr = R["filter_rc"]
    bits = recordings._bits
    clamp_ok = ~np.any(bits(R["action"]) != bits(quality.clamp_f32(R["obs_target"])), axis=1) if n else np.zeros(0, bool)
    # filter_rc 1 (non-finite target rejected): the controller holds its previous command (verifiable only when the
    # previous record is the previous cycle); same rule as quality's held_action_changed / held_unverifiable
    hold = np.full(n, None, dtype=object)
    for k in np.nonzero(fr == 1)[0]:
        if k == 0 or R["cycle"][k - 1] + 1 != R["cycle"][k]:
            hold[k] = None
        else:
            hold[k] = bool(np.all(bits(R["action"][k]) == bits(R["action"][k - 1])))
    cyc = R["cycle"].astype(np.int64)
    same_ep_prev = np.zeros(n, bool)
    cyc_ok = np.ones(n, bool)
    echo_ok = np.ones(n, bool)
    if n > 1:
        same_ep_prev[1:] = ep[1:] == ep[:-1]
        cyc_ok[1:] = cyc[1:] > cyc[:-1]
        echo_ok[1:] = echo[1:] >= echo[:-1]
    hold_bad = np.array([h is False for h in hold], dtype=bool)
    pair_bad = ((fr == 0) & ~clamp_ok) | ((fr == 1) & hold_bad) | (fr > 1)
    bad = ~crc_ok | (gap != 0) | ~(t_ok & ep_ok & flags_ok) | ~(cyc_ok & echo_ok) | pair_bad | nonfinite
    return dict(rf=rf, crc_ok=crc_ok, gap=gap, nonfinite=nonfinite, t_ok=t_ok, ep_ok=ep_ok, flags_ok=flags_ok,
                clamp_ok=clamp_ok, hold=hold, fr_ok=fr <= 1, cyc_ok=cyc_ok, echo_ok=echo_ok, same_ep_prev=same_ep_prev,
                pair_bad=pair_bad, bad_idx=np.nonzero(bad)[0])


def checks(relpath):
    return _checks(relpath, safe_path(relpath).stat().st_mtime)


def failing(C, i):
    """Names of the per-record rules record i fails."""
    f = []
    if not C["crc_ok"][i]:
        f.append("crc")
    if C["gap"][i] != 0:
        f.append("sequence")
    if not (C["t_ok"][i] and C["ep_ok"][i] and C["flags_ok"][i]):
        f.append("step")
    if not (C["cyc_ok"][i] and C["echo_ok"][i]):
        f.append("order")
    if C["pair_bad"][i]:
        f.append("pairing")
    if C["nonfinite"][i]:
        f.append("nonfinite")
    return f


@lru_cache(maxsize=12)
def _episodes(relpath, mtime):
    rf = checks(relpath)["rf"]
    gate, reps = quality.episode_reports(rf, dict(quality.DEFAULT_THRESHOLDS), "dashboard")
    return gate, {r["sim_episode_id"]: r for r in reps}


def _source_run(relpath):
    """Simulator logs for the independent cross-check: next to the file, or the source run of a copy
    (fault-lab copies record it in fault.json; rec_tamper negative controls sit in <run>/negative/)."""
    d = (REPO / relpath).parent
    meta = d / "fault.json"
    if recordings.is_fault_copy(relpath) and meta.exists():
        src = json.load(open(meta)).get("source_run")
        if src and (REPO / src / "sim_cmd.csv").exists():
            return REPO / src, "source run of this test copy"
    if (d / "sim_cmd.csv").exists() and (d / "sim_state.csv").exists():
        return d, "same run directory"
    if d.name in ("negative",) and (d.parent / "sim_cmd.csv").exists():
        return d.parent, "run the negative-control copy was made from"
    return None, None


def proof(relpath, i=None, cycle=None):
    C = checks(relpath)
    rf = C["rf"]
    R = rf.records
    n = len(R)
    if not n:
        raise IndexError("recording has no records")
    requested = None
    if cycle is not None:
        requested = int(cycle)
        i = int(np.searchsorted(R["cycle"], requested))
        i = min(max(i, 0), n - 1)
    i = int(i or 0)
    if not 0 <= i < n:
        raise IndexError(i)
    sd, sd_note = _source_run(relpath)
    D = recordings.record(relpath, i, sim_dir=sd)
    r = R[i]
    seq, cyc, echo = int(r["seq"]), int(r["cycle"]), int(r["echo_sim_step"])
    prev = R[i - 1] if i else None
    gap = int(C["gap"][i])
    fr = int(r["filter_rc"])
    items = []

    def item(key, label, ok, detail, rule):
        items.append(dict(key=key, label=label, ok=ok, detail=detail, rule=rule))

    item("crc", "Record integrity", bool(C["crc_ok"][i]),
         "CRC-32 %s over bytes 0..163 is valid" % D["crc32"] if C["crc_ok"][i]
         else "CRC mismatch: the stored CRC-32 %s does not match the record's bytes (or bad magic/version)" % D["crc32"],
         "saros.quality integrity · verify_rec R2")
    if gap == 0:
        sd_txt = "seq %d directly follows seq %d" % (seq, int(prev["seq"])) if prev is not None else "seq 0 is the first record"
    elif gap > 0:
        sd_txt = "Sequence gap: %d record(s) missing before seq %d (previous record in the file is seq %d)" % (
            gap, seq, int(prev["seq"]) if prev is not None else -1) if prev is not None else "Sequence gap: file starts at seq %d" % seq
    else:
        sd_txt = "Sequence order error: seq %d does not increase after seq %d" % (seq, int(prev["seq"]))
    item("sequence", "Sequence continuity", gap == 0, sd_txt, "saros.quality missing / seq_order · verify_rec R3")
    step_ok = bool(C["t_ok"][i] and C["ep_ok"][i] and C["flags_ok"][i])
    why = []
    if not C["t_ok"][i]:
        why.append("observation sim time %.3f s is not sim step %d × 10 ms" % (int(r["obs_sim_time_ns"]) / 1e9, echo))
    if not C["ep_ok"][i]:
        why.append("episode %d does not contain sim step %d" % (int(r["obs_episode_id"]), echo))
    if not C["flags_ok"][i]:
        why.append("episode START/END flags disagree with sim step %d" % echo)
    item("step", "Observation ↔ simulator step", step_ok,
         "observation is labelled sim step %d; its sim time, episode and flags agree with that step" % echo if step_ok
         else "Simulator step ID mismatch: " + "; ".join(why), "saros.quality pairing (obs_time / episode / flags vs echo)")
    pair_ok = "pairing" not in failing(C, i)
    if fr == 0:
        ptxt = ("action == clamp(observation target) bit-exact on all 6 joints" if pair_ok
                else "Pairing mismatch: action differs from clamp(target) on %s" % ", ".join(
                    j["name"] for j in D["joints"] if not j["action_eq_clamp"]))
    elif fr == 1:
        h = C["hold"][i]
        ptxt = ("target rejected (non-finite); action == previous action (held), as the controller specifies" if h
                else "held action cannot be verified: previous record is not the previous cycle" if h is None
                else "Pairing mismatch: target was rejected but the action changed")
    else:
        ptxt = "filter_rc %d is not a valid controller result" % fr
    item("pairing", "Action ↔ observation pairing", pair_ok, ptxt, "saros.quality pairing (clamp / hold rule)")
    ord_ok = bool(C["cyc_ok"][i] and C["echo_ok"][i])
    item("order", "Ordering", ord_ok,
         "cycle %d follows cycle %d; echo step does not go backwards" % (cyc, int(prev["cycle"])) if prev is not None and ord_ok
         else "first record" if ord_ok else "cycle or echo step goes backwards relative to the previous record",
         "saros.quality pairing (cycle / echo order) · verify_rec R7")
    item("finite", "Finite values", not C["nonfinite"][i],
         "observation and action are finite" if not C["nonfinite"][i] else "NaN/Inf in observation or action",
         "saros.quality non_finite")
    # the file this record comes from: saros.quality's file gate (a failing file rejects every episode in it)
    gate, eps = _episodes(relpath, safe_path(relpath).stat().st_mtime)
    item("file", "Recording file integrity", bool(gate["ok"]),
         "file structure, trailer, whole-file CRC-32, completion and loss accounting are valid" if gate["ok"]
         else "File integrity failure: " + "; ".join(gate["errors"][:3]), "saros.quality file gate · verify_rec R1/R3")
    X = D.get("simulator_crosscheck")
    if X:
        if X.get("cmd_found"):
            ok = X["action_matches_applied"]
            item("sim_action", "Simulator applied this action", ok,
                 "the simulator's log shows cycle %d applied with echo step %d and the identical command" % (cyc, X["applied_cmd"]["echo_sim_step"])
                 if ok else "Simulator log disagrees: " + "; ".join(X["action_mismatch"]),
                 "verify_rec R5 (independent: %s)" % X["sim_logs"])
        else:
            item("sim_action", "Simulator applied this action", False,
                 "the simulator never applied a command for cycle %d" % cyc, "verify_rec R4/R5 (%s)" % X["sim_logs"])
        if X.get("state_found"):
            ok = X["obs_matches_sim_state"]
            item("sim_obs", "Simulator sent this observation", ok,
                 "the state the simulator sent at sim step %d equals the recorded observation (q, qd ≤ 1 float32 ulp; rest exact)" % echo
                 if ok else "Simulator log disagrees: " + "; ".join(X["obs_mismatch"]),
                 "verify_rec R6 (independent: %s)" % X["sim_logs"])
        else:
            item("sim_obs", "Simulator sent this observation", False,
                 "the simulator never sent a state with sim step %d" % echo, "verify_rec R6 (%s)" % X["sim_logs"])
    fails = [x for x in items if not x["ok"]]
    if fails:
        explanation = "FAIL: " + " · ".join(x["detail"] for x in fails)
    else:
        parts = ["CRC valid", "sequence continuous", "action associated with the expected simulator step %d" % echo]
        if X:
            parts.append("confirmed by the simulator's own log")
        explanation = "PASS: " + ", ".join(parts) + "."
    e = eps.get(int(r["obs_episode_id"]))
    vr = recordings.summary(relpath, light=True).get("verify_rec")
    bad_idx = C["bad_idx"].tolist()
    return dict(
        source="GENERATED" if recordings.is_fault_copy(relpath) else "RECORDED",
        test_copy=recordings.is_fault_copy(relpath), recording=relpath, n=n, i=i, requested_cycle=requested,
        requested_found=None if requested is None else bool(cyc == requested),
        cycle=cyc, seq=seq, echo_sim_step=echo, lag=cyc - echo, t_cycle_ns=int(r["t_cycle_ns"]),
        obs_sim_time_ns=int(r["obs_sim_time_ns"]), episode=int(r["obs_episode_id"]), filter_rc=fr,
        joints=D["joints"], qd=[float(x) for x in r["obs_qd"]], crc32=D["crc32"], gap_before=max(gap, 0),
        prev=dict(i=i - 1, cycle=int(prev["cycle"]), seq=int(prev["seq"])) if prev is not None else None,
        next=dict(i=i + 1, cycle=int(R["cycle"][i + 1]), seq=int(R["seq"][i + 1])) if i + 1 < n else None,
        checks=items, verdict="PASS" if not fails else "FAIL", explanation=explanation,
        crosscheck_source=dict(dir=X["sim_logs"], note=sd_note) if X else None,
        episode_verdict=dict(id=e["sim_episode_id"], status=e["status"], reasons=e["reasons"],
                             frames=e["metrics"]["frames"]["recorded"], expected=e["metrics"]["frames"]["expected"]) if e else None,
        file_gate=dict(ok=gate["ok"], errors=gate["errors"]), verify_rec=vr,
        failing_records=dict(count=len(bad_idx), first=bad_idx[:400]),
        lag_note=("lag = cycle − observation step. 1: the action was computed from the state of the previous step. "
                  ">1: the controller used an older state (a late packet); it is still correctly labelled, so it is not a fault."),
    )
