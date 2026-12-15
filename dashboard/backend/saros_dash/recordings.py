"""Recorder files (saros-rec / py-rec format) via the EXISTING Phase 2/3 code: saros.recfile.RecFile for parsing and
file-level checks, saros.quality.file_gate / clamp_f32 for the gate and the pairing rule. Read-only.

Per-record status (from the record itself; same rules as saros.quality):
  crc_ok       record magic/version/CRC-32 valid
  gap_before   producer sequence numbers missing before this record (= dropped records)
  pair_ok      action == clamp(obs_target) bit-exact for filter_rc 0 (the controller's clamp rule; filter_rc 1 = held)
Independent cross-check (if the run directory has the simulator logs): the simulator's applied command for the cycle
and the state it sent at echo_sim_step, compared with the record.
"""
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import paths as _paths  # noqa: F401  (puts host/ on sys.path before the saros imports)
from saros import quality, verify_rec
from saros.recfile import REC_MAGIC, RecFile
from saros.verify_rec import ulp_diff

from .catalog import scan
from .parse import J, kv_block, load_json, num, read_csv, read_text
from .paths import REPO, rel, safe_path


def is_fault_copy(relpath):
    """Isolated copies written by the fault-injection lab (dashboard/var/faults/); never real experiment data."""
    # dashboard/var/faults (UI), dashboard/var/faults_test (backend tests), generated/faults (pre-generated demo results)
    return relpath.startswith(("dashboard/var/faults", "generated/faults"))


def _bits(a):
    return np.ascontiguousarray(a, dtype=np.float32).view(np.uint32)


@lru_cache(maxsize=24)
def _load(relpath, mtime):
    p = safe_path(relpath)
    rf = RecFile(str(p))
    R = rf.records
    n = len(R)
    crc_ok = rf.rec_crc_ok & (R["magic"] == REC_MAGIC) & (R["version"] == 1) if n else np.zeros(0, bool)
    seq = R["seq"].astype(np.int64)
    gap = np.zeros(n, np.int64)
    if n:
        gap[0] = seq[0]
        gap[1:] = seq[1:] - seq[:-1] - 1
    clamp_ok = ~np.any(_bits(R["action"]) != _bits(quality.clamp_f32(R["obs_target"])), axis=1) if n else np.zeros(0, bool)
    pair_ok = np.where(R["filter_rc"] == 0, clamp_ok, True) if n else np.zeros(0, bool)
    nonfinite = ~np.all(np.isfinite(R["obs_q"]) & np.isfinite(R["obs_qd"]) & np.isfinite(R["obs_target"]) &
                        np.isfinite(R["action"]), axis=1) if n else np.zeros(0, bool)
    return rf, crc_ok, gap, pair_ok, nonfinite


def load(relpath):
    p = safe_path(relpath)
    return _load(relpath, p.stat().st_mtime)


def _sim_dir(relpath):
    d = (REPO / relpath).parent
    return d if (d / "sim_cmd.csv").exists() and (d / "sim_state.csv").exists() else None


@lru_cache(maxsize=8)
def _sim_tables(d, mtime):
    st = {}
    for r in read_csv(Path(d) / "sim_state.csv"):
        st[int(r["sim_step"])] = r
    cm = {int(r["cycle"]): r for r in read_csv(Path(d) / "sim_cmd.csv")}
    return st, cm


def list_recordings():
    _, recs = scan()
    # real recordings first (newest phase first), negative-control copies last
    recs = sorted(recs, key=lambda r: ("/negative/" in r or "/inputs/" in r, not r.startswith("evidence/v0.4"), r))
    out = []
    for r in recs:
        try:
            out.append(summary(r, light=True))
        except Exception as e:
            out.append(dict(id=r, error=str(e)))
    return out


def summary(relpath, light=False):
    rf, crc_ok, gap, pair_ok, nonfinite = load(relpath)
    gate = quality.file_gate(rf)
    R = rf.records
    n = len(R)
    d = (REPO / relpath).parent
    rcon = next((d / c for c in ("rec_console.log", "guest_rec_console.log") if (d / c).exists()), None)
    rtext = read_text(rcon) if rcon else None
    rsum = kv_block(rtext, "saros-rec summary:")
    ctext = next((read_text(d / c) for c in ("ctrl_console.log", "guest_ctrl_console.log") if (d / c).exists()), None)
    csum = kv_block(ctext, "saros-ctrl summary:")
    vrec = load_json(d / "rec_verify_rec.json")
    tampered = "/negative/" in relpath or "/inputs/" in relpath  # copies made by tools/rec_tamper.py for negative controls
    fault = is_fault_copy(relpath)
    producer = ("FAULT-INJECTED TEST COPY (fault lab)" if fault else "tampered copy (negative control)" if tampered else
                "py-rec (Linux baseline)" if rtext and "py-rec" in rtext else ("saros-rec (QNX)" if rtext else "unknown"))
    S = dict(
        id=relpath, file=relpath, bytes=rf.nbytes, header=rf.header, trailer=rf.trailer, file_gate=gate,
        file_crc_ok=rf.file_crc_ok, records=n, producer=producer,
        counts=dict(crc_fail=int((~crc_ok).sum()), gap_events=int((gap > 0).sum()), missing=int(gap[gap > 0].sum()),
                    pairing_fail=int((~pair_ok).sum()), nonfinite=int(nonfinite.sum()),
                    filter_rejected=int((R["filter_rc"] == 1).sum()) if n else 0),
        cycle_range=[int(R["cycle"][0]), int(R["cycle"][-1])] if n else None,
        sim_step_range=[int(R["echo_sim_step"].min()), int(R["echo_sim_step"].max())] if n else None,
        episodes=sorted(set(R["obs_episode_id"].tolist())) if n else [],
        recorder_console=dict(file=rel(rcon), summary={k: num(v) for k, v in rsum.items()}) if rsum else None,
        controller_publish=({k: num(v) for k, v in csum.items() if k in ("rec_pushed", "rec_dropped_full", "rec_pair_errors",
                                                                            "notify_ok", "notify_fail", "first_notify_errno",
                                                                            "final_wake_pulse", "prio", "checks_passed")}
                            if csum else None),
        verify_rec=dict(PASS=vrec.get("PASS"), checks={k: v.get("ok") for k, v in vrec.get("checks", {}).items()},
                        file=rel(d / "rec_verify_rec.json")) if vrec else None,
        sim_logs=rel(_sim_dir(relpath)) if _sim_dir(relpath) else None,
        source="RECORDED", read_at=time.time(),
    )
    if light:
        return {k: S[k] for k in ("id", "bytes", "records", "producer", "file_crc_ok", "counts", "file_gate",
                                  "trailer", "verify_rec", "header")}
    # timeline: NB bins over record index; worst status per bin
    NB = min(720, max(1, n))
    edges = np.linspace(0, n, NB + 1).astype(int)
    tl = []
    for i in range(NB):
        a, b = edges[i], edges[i + 1]
        if b <= a:
            continue
        tl.append(dict(i0=int(a), i1=int(b - 1), cycle0=int(R["cycle"][a]), cycle1=int(R["cycle"][b - 1]),
                       ok=int((crc_ok[a:b] & pair_ok[a:b] & (gap[a:b] == 0) & ~nonfinite[a:b]).sum()),
                       crc=int((~crc_ok[a:b]).sum()), gap=int(gap[a:b][gap[a:b] > 0].sum()),
                       pair=int((~pair_ok[a:b]).sum()), nonfinite=int(nonfinite[a:b].sum())))
    S["timeline"] = tl
    # episodes from the existing quality module (same thresholds as Phase 3 defaults)
    g, reps = quality.episode_reports(rf, dict(quality.DEFAULT_THRESHOLDS), "dashboard")
    S["episode_status"] = [dict(sim_episode_id=r["sim_episode_id"], status=r["status"], reasons=r["reasons"],
                                frames=r["metrics"]["frames"]["recorded"], expected=r["metrics"]["frames"]["expected"],
                                first=r["metrics"]["frames"]["first_record_index"],
                                last=r["metrics"]["frames"]["last_record_index"]) for r in reps]
    return S


def records(relpath, offset=0, limit=50, flt="all"):
    rf, crc_ok, gap, pair_ok, nonfinite = load(relpath)
    R = rf.records
    idx = np.arange(len(R))
    if flt == "issues":
        idx = idx[~crc_ok | ~pair_ok | (gap > 0) | nonfinite]
    elif flt == "crc":
        idx = idx[~crc_ok]
    elif flt == "gaps":
        idx = idx[gap > 0]
    elif flt == "pairing":
        idx = idx[~pair_ok]
    total = int(len(idx))
    sel = idx[offset:offset + limit]
    rows = [dict(i=int(i), seq=int(R["seq"][i]), cycle=int(R["cycle"][i]), echo_sim_step=int(R["echo_sim_step"][i]),
                 t_cycle_ns=int(R["t_cycle_ns"][i]), episode=int(R["obs_episode_id"][i]), filter_rc=int(R["filter_rc"][i]),
                 crc_ok=bool(crc_ok[i]), gap_before=int(max(gap[i], 0)), pair_ok=bool(pair_ok[i]),
                 nonfinite=bool(nonfinite[i]), lag=int(R["cycle"][i]) - int(R["echo_sim_step"][i]),
                 q0=float(R["obs_q"][i][0]), a0=float(R["action"][i][0])) for i in sel]
    return dict(total=total, offset=offset, limit=limit, filter=flt, rows=rows)


def trajectory(relpath):
    """Every record of a recorder file, for 3D replay: the observation the controller USED (obs_q is the pose),
    the action it sent, and per-record integrity. Missing records stay missing (gap_before > 0); nothing is filled in."""
    rf, crc_ok, gap, pair_ok, nonfinite = load(relpath)
    R = rf.records
    r6 = lambda a: [[round(float(v), 6) for v in a[:, j]] for j in range(6)]  # noqa: E731
    return dict(
        n=int(len(R)), joints=J, seq=R["seq"].astype(int).tolist(), cycle=R["cycle"].astype(int).tolist(),
        echo_sim_step=R["echo_sim_step"].astype(int).tolist(), t_cycle_ns=R["t_cycle_ns"].astype(int).tolist(),
        obs_sim_time_ns=R["obs_sim_time_ns"].astype(int).tolist(), episode_id=R["obs_episode_id"].astype(int).tolist(),
        q=r6(R["obs_q"]), qd=r6(R["obs_qd"]), target=r6(R["obs_target"]), action=r6(R["action"]),
        crc_ok=crc_ok.tolist(), gap_before=[int(max(g, 0)) for g in gap], pair_ok=pair_ok.tolist(),
        filter_rc=R["filter_rc"].astype(int).tolist(), capacity=int(rf.header.get("capacity", 0) or 0),
        note="pose = obs_q of each record (the observation the controller used for that action); values exactly as "
             "recorded (float32 -> 6 decimals); records missing from the file are not interpolated",
    )


def find_cycle(relpath, cycle):
    rf, *_ = load(relpath)
    c = rf.records["cycle"]
    i = int(np.searchsorted(c, cycle))
    return min(max(i, 0), len(c) - 1) if len(c) else None


def record(relpath, i, sim_dir=None):
    """One record with its per-record status and, if simulator logs exist (next to the file, or `sim_dir` for copies
    whose source run is known), the independent per-record version of verify_rec R5 / R6."""
    rf, crc_ok, gap, pair_ok, nonfinite = load(relpath)
    R = rf.records
    if not 0 <= i < len(R):
        raise IndexError(i)
    r = R[i]
    clamp = quality.clamp_f32(r["obs_target"])
    D = dict(i=i, seq=int(r["seq"]), cycle=int(r["cycle"]), echo_sim_step=int(r["echo_sim_step"]),
             t_cycle_ns=int(r["t_cycle_ns"]), obs_sim_time_ns=int(r["obs_sim_time_ns"]), episode=int(r["obs_episode_id"]),
             flags=int(r["obs_flags"]), filter_rc=int(r["filter_rc"]), loop_overrun_us=int(r["loop_overrun_us"]),
             missed_state_total=int(r["missed_state_total"]), crc32="%08x" % int(r["crc32"]), crc_ok=bool(crc_ok[i]),
             gap_before=int(max(gap[i], 0)), pair_ok=bool(pair_ok[i]), nonfinite=bool(nonfinite[i]),
             joints=[dict(name=J[j], q=float(r["obs_q"][j]), qd=float(r["obs_qd"][j]), target=float(r["obs_target"][j]),
                          clamp_target=float(clamp[j]), action=float(r["action"][j]),
                          lo=float(quality.F32_LO[j]), hi=float(quality.F32_HI[j]),
                          action_eq_clamp=bool(_bits(r["action"][j]) == _bits(clamp[j]))) for j in range(6)],
             prev_cycle=int(R["cycle"][i - 1]) if i else None, next_cycle=int(R["cycle"][i + 1]) if i + 1 < len(R) else None)
    sd = Path(sim_dir) if sim_dir else _sim_dir(relpath)
    if sd:
        st, cm = _sim_tables(str(sd), (sd / "sim_cmd.csv").stat().st_mtime)
        s = st.get(D["echo_sim_step"])
        c = cm.get(D["cycle"])
        X = dict(sim_logs=rel(sd), state_found=s is not None, cmd_found=c is not None)
        if s:
            X["state_at_echo"] = dict(sim_step=int(s["sim_step"]), sim_time_ns=int(s["sim_time_ns"]),
                                      episode_id=int(s["episode_id"]), flags=int(s["flags"]),
                                      q=[float(s["q_" + n]) for n in J], target=[float(s["target_" + n]) for n in J])
            # per-record form of Phase 2 verify_rec R6: target bit-exact, sim time / episode / flags exact,
            # q and qd within 1 float32 ulp (the simulator logs %.9g of float64; the packet carries the float32 rounding)
            mis = []
            if any(verify_rec.f32_bits(verify_rec.f32(s["target_" + n])) != verify_rec.f32_bits(float(r["obs_target"][j]))
                   for j, n in enumerate(J)):
                mis.append("target not bit-exact")
            if int(s["sim_time_ns"]) != D["obs_sim_time_ns"]:
                mis.append("sim_time_ns %s != %s" % (s["sim_time_ns"], D["obs_sim_time_ns"]))
            if int(s["episode_id"]) != D["episode"] or int(s["flags"]) != D["flags"]:
                mis.append("episode/flags differ")
            for key, fld in (("q_", "obs_q"), ("qd_", "obs_qd")):
                if any(ulp_diff(verify_rec.f32(s[key + n]), float(r[fld][j])) > 1 for j, n in enumerate(J)):
                    mis.append(key[:-1] + " differs by more than 1 float32 ulp")
            X["obs_mismatch"] = mis
            X["obs_matches_sim_state"] = not mis
        if c:
            X["applied_cmd"] = dict(cycle=int(c["cycle"]), echo_sim_step=int(c["echo_sim_step"]),
                                    cmd=[float(c["cmd_" + n]) for n in J], sim_step_after=int(c["sim_step_after"]),
                                    t_cycle_ns=int(c["t_cycle_ns"]))
            # per-record form of verify_rec R5: same echo step, action bit-exact, same cycle metadata
            mis = []
            if int(c["echo_sim_step"]) != D["echo_sim_step"]:
                mis.append("simulator echo_sim_step %s != record %s" % (c["echo_sim_step"], D["echo_sim_step"]))
            if any(_bits(np.float32(float(c["cmd_" + n]))) != _bits(r["action"][j]) for j, n in enumerate(J)):
                mis.append("applied command not bit-exact")
            if (int(c["t_cycle_ns"]) != D["t_cycle_ns"] or int(c["loop_overrun_us"]) != D["loop_overrun_us"]
                    or int(c["missed_state_total"]) != D["missed_state_total"]):
                mis.append("cycle metadata differs")
            X["action_mismatch"] = mis
            X["action_matches_applied"] = not mis
        D["simulator_crosscheck"] = X
    return D
