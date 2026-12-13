"""SAROS run verification (v0.1 acceptance checks). Reads sim_server + controller logs; writes a report.

Pass conditions (approved plan, section 6; thresholds fixed here, change only with approval):
  P1 packets     no bad-size / bad-magic / foreign packets at the simulator; no bad packets at the controller
  P2 commands    every applied command is finite and within the SO-101 ctrlrange (float32), all 6 joints
  P3 pairing     every applied command's echo_sim_step is a sim_step the simulator actually sent, and the
                 command equals that state's (in-limit) target exactly (float32); cycles strictly increasing;
                 echo_sim_step never decreases and never refers to a future state (echo <= sim_step_after - 1);
                 two-sided: the simulator's echo for each cycle == the step the controller logged as used
                 (added after negative control "pairing_broken" passed the first version of this check)
  P4 tracking    in every hold window, after a 0.3 s settle, |q - target| < 0.05 rad for EACH joint
  P5 movement    each joint's observed range >= 50 % of its scripted range
  P6 filter      no command-filter rejections (no non-finite targets were sent in this run)
Timing (loop jitter, overrun, missed states) is REPORTED only, labelled by its source; no pass/fail.
Usage: python -m saros.verify_run --sim runs/i1/sim --ctrl runs/i1/ctrl --label "..." --out runs/i1/verify
"""
import argparse
import csv
import json
import math
import statistics
import struct

from . import demos, wire
from .limits import HI, LO

TRACK_TOL_RAD = 0.05  # requirement 2.5; do not change without approval
SETTLE_S = 0.3
MOVE_FRACTION_MIN = 0.50
J = wire.JOINT_NAMES


def f32(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


FLO = [f32(x) for x in LO]
FHI = [f32(x) for x in HI]


def load_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", required=True)
    ap.add_argument("--ctrl", required=True)
    ap.add_argument("--label", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    cmds = load_csv(a.sim + "_cmd.csv")
    states = load_csv(a.sim + "_state.csv")
    ctrl = load_csv(a.ctrl + "_ctrl.csv")
    simsum = json.load(open(a.sim + "_summary.json"))
    ctlsum = json.load(open(a.ctrl + "_ctrl_summary.json"))
    EP = demos.EPISODE_STEPS
    R = {"label": a.label, "thresholds": dict(track_tol_rad=TRACK_TOL_RAD, settle_s=SETTLE_S,
                                               move_fraction_min=MOVE_FRACTION_MIN)}
    checks = {}

    # P1 packets
    p1 = dict(sim_bad_size=simsum["bad_size"], sim_bad_magic=simsum["bad_magic"], sim_foreign=simsum["foreign_src"],
              ctrl_bad_rx=ctlsum["bad_rx"], sim_stale=simsum["stale"])
    checks["P1_packets"] = dict(p1, ok=p1["sim_bad_size"] == 0 and p1["sim_bad_magic"] == 0 and p1["sim_foreign"] == 0
                                and p1["ctrl_bad_rx"] == 0)

    # state table: sim_step -> target (float32 as sent)
    st_target = {}
    for s in states:
        k = int(s["sim_step"])
        t = tuple(f32(s["target_" + n]) for n in J)
        if k in st_target and st_target[k] != t:
            raise SystemExit("inconsistent target for sim_step %d" % k)
        st_target[k] = t

    # P2 commands + P3 pairing
    out_of_limits = [0] * 6
    nonfinite = 0
    pair_missing = pair_mismatch = 0
    fresh = reused = 0
    echo_decreasing = echo_future = 0
    ctrl_used = {int(r["cycle"]): int(r["used_sim_step"]) for r in ctrl if r["used_sim_step"] != ""}
    two_sided_mismatch = two_sided_missing = 0
    prev_echo = -1
    cycles = [int(r["cycle"]) for r in cmds]
    increasing = all(b > a_ for a_, b in zip(cycles, cycles[1:]))
    cycle_gaps = sum(b - a_ - 1 for a_, b in zip(cycles, cycles[1:]))
    for r in cmds:
        c = [f32(r["cmd_" + n]) for n in J]
        if not all(math.isfinite(x) for x in c):
            nonfinite += 1
        for j in range(6):
            if not (FLO[j] <= c[j] <= FHI[j]):
                out_of_limits[j] += 1
        e = int(r["echo_sim_step"])
        if e not in st_target:
            pair_missing += 1
        elif tuple(c) != st_target[e]:
            pair_mismatch += 1
        if e == int(r["sim_step_after"]) - 1:
            fresh += 1
        else:
            reused += 1
        if e < prev_echo:
            echo_decreasing += 1
        prev_echo = e
        if e > int(r["sim_step_after"]) - 1:
            echo_future += 1
        cy = int(r["cycle"])
        if cy not in ctrl_used:
            two_sided_missing += 1
        elif ctrl_used[cy] != e:
            two_sided_mismatch += 1
    checks["P2_commands"] = dict(applied=len(cmds), nonfinite=nonfinite,
                                 out_of_limits={J[j]: out_of_limits[j] for j in range(6)},
                                 ok=nonfinite == 0 and sum(out_of_limits) == 0 and len(cmds) > 0)
    checks["P3_pairing"] = dict(echo_not_a_sent_state=pair_missing, cmd_not_equal_paired_target=pair_mismatch,
                                cycles_strictly_increasing=increasing, cycle_gaps=cycle_gaps,
                                echo_is_latest_state=fresh, echo_is_older_state=reused,
                                echo_decreasing=echo_decreasing, echo_refers_to_future=echo_future,
                                sim_vs_ctrl_echo_mismatch=two_sided_mismatch, cycle_missing_in_ctrl_log=two_sided_missing,
                                ok=pair_missing == 0 and pair_mismatch == 0 and increasing and echo_decreasing == 0
                                and echo_future == 0 and two_sided_mismatch == 0 and two_sided_missing == 0)

    # P4 tracking per joint, per hold window
    settle = int(round(SETTLE_S / demos.STEP_S))
    windows = demos.hold_windows()
    per_win = []  # (episode, window index, n, max err per joint)
    allerr = [[] for _ in range(6)]
    moverr = [0.0] * 6
    by_ep_win = {}
    for r in cmds:
        e = int(r["echo_sim_step"])
        ep, s = divmod(e, EP)
        tgt = demos.target_at(s)
        q = [float(r["q_after_" + n]) for n in J]
        err = [abs(q[j] - tgt[j]) for j in range(6)]
        inwin = None
        for wi, (first, last, _) in enumerate(windows):
            if first + settle <= s <= last:
                inwin = wi
                break
        if inwin is None:
            for j in range(6):
                moverr[j] = max(moverr[j], err[j])
            continue
        key = (ep, inwin)
        d = by_ep_win.setdefault(key, [0, [0.0] * 6])
        d[0] += 1
        for j in range(6):
            d[1][j] = max(d[1][j], err[j])
            allerr[j].append(err[j])
    for (ep, wi), (n, mx) in sorted(by_ep_win.items()):
        per_win.append(dict(episode=ep, window=wi, samples=n, max_err={J[j]: mx[j] for j in range(6)},
                            ok=all(mx[j] < TRACK_TOL_RAD for j in range(6))))
    joint_track = {}
    for j in range(6):
        v = allerr[j]
        joint_track[J[j]] = dict(samples=len(v), max_err=max(v) if v else None, mean_err=statistics.fmean(v) if v else None,
                                 p99_err=sorted(v)[int(0.99 * (len(v) - 1))] if v else None,
                                 ok=bool(v) and max(v) < TRACK_TOL_RAD, max_err_during_motion=moverr[j])
    checks["P4_tracking"] = dict(per_joint=joint_track, windows_checked=len(per_win),
                                 windows_failed=sum(not w["ok"] for w in per_win),
                                 ok=all(x["ok"] for x in joint_track.values()) and len(per_win) > 0)
    R["hold_windows"] = per_win

    # P5 movement
    mv = {}
    scripted = [(min(w[j] for w in demos.WAYPOINTS), max(w[j] for w in demos.WAYPOINTS)) for j in range(6)]
    for j in range(6):
        qs = [float(r["q_after_" + J[j]]) for r in cmds]
        obs = (min(qs), max(qs)) if qs else (0.0, 0.0)
        span_s = scripted[j][1] - scripted[j][0]
        frac = (obs[1] - obs[0]) / span_s if span_s > 0 else None
        mv[J[j]] = dict(scripted_min=scripted[j][0], scripted_max=scripted[j][1], observed_min=obs[0],
                        observed_max=obs[1], fraction=frac, ok=frac is not None and frac >= MOVE_FRACTION_MIN)
    checks["P5_movement"] = dict(per_joint=mv, ok=all(x["ok"] for x in mv.values()))

    # P6 filter
    checks["P6_filter"] = dict(rejected=ctlsum["filter_rejected"], rejected_c_counter=ctlsum["filter_rejected_c"],
                               ok=ctlsum["filter_rejected"] == 0 and ctlsum["filter_rejected_c"] == 0)

    # timing (report only)
    ts = [int(r["t_cycle_ns"]) for r in ctrl]
    d = [(b - a_) / 1e6 for a_, b in zip(ts, ts[1:])]
    ov = [int(r["loop_overrun_us"]) for r in ctrl]
    R["timing_report_only"] = dict(
        source=ctlsum.get("timing_note", ""), cycles=len(ctrl), period_ms_min=min(d), period_ms_mean=statistics.fmean(d),
        period_ms_max=max(d), period_ms_stdev=statistics.pstdev(d), overrun_us_max=max(ov),
        overruns_ge_1ms=sum(x >= 1000 for x in ov), missed_state_total=ctlsum["missed_state_total"],
        sim_steps=simsum["final_sim_step"], sim_time_s=simsum["final_sim_time_s"],
        episodes_started=simsum["final_sim_step"] // EP + 1)
    R["checks"] = checks
    R["simulator"] = simsum
    R["controller"] = ctlsum
    R["PASS"] = all(v["ok"] for v in checks.values())
    with open(a.out + ".json", "x") as f:
        json.dump(R, f, indent=2)
    with open(a.out + ".md", "x") as f:
        f.write(render(R))
    print(render(R))
    raise SystemExit(0 if R["PASS"] else 1)


def render(R):
    c = R["checks"]
    L = ["# SAROS run verification: %s" % R["label"], "", "**Overall: %s**" % ("PASS" if R["PASS"] else "FAIL"), ""]
    L += ["| Check | Result | Details |", "|---|---|---|"]
    L.append("| P1 packets | %s | sim bad_size %d, bad_magic %d, foreign %d, stale %d; ctrl bad_rx %d |" % (
        ok(c["P1_packets"]), c["P1_packets"]["sim_bad_size"], c["P1_packets"]["sim_bad_magic"],
        c["P1_packets"]["sim_foreign"], c["P1_packets"]["sim_stale"], c["P1_packets"]["ctrl_bad_rx"]))
    L.append("| P2 commands finite + within ctrlrange | %s | %d applied; non-finite %d; out of limits %s |" % (
        ok(c["P2_commands"]), c["P2_commands"]["applied"], c["P2_commands"]["nonfinite"], c["P2_commands"]["out_of_limits"]))
    p3 = c["P3_pairing"]
    L.append("| P3 pairing | %s | echo not a sent state %d; cmd != paired target %d; cycles increasing %s; cycle gaps %d; "
             "echo decreasing %d; echo refers to future %d; sim vs ctrl echo mismatch %d (missing %d); "
             "echo = latest state %d, older state %d |" % (
                 ok(p3), p3["echo_not_a_sent_state"], p3["cmd_not_equal_paired_target"], p3["cycles_strictly_increasing"],
                 p3["cycle_gaps"], p3["echo_decreasing"], p3["echo_refers_to_future"], p3["sim_vs_ctrl_echo_mismatch"],
                 p3["cycle_missing_in_ctrl_log"], p3["echo_is_latest_state"], p3["echo_is_older_state"]))
    p4 = c["P4_tracking"]
    L.append("| P4 tracking < %.3f rad (hold windows, %.1f s settle) | %s | %d windows checked, %d failed |" % (
        R["thresholds"]["track_tol_rad"], R["thresholds"]["settle_s"], ok(p4), p4["windows_checked"], p4["windows_failed"]))
    L.append("| P5 movement >= %d %% of scripted range | %s | see table |" % (int(R["thresholds"]["move_fraction_min"] * 100), ok(c["P5_movement"])))
    L.append("| P6 filter rejections = 0 | %s | %d (C counter %d) |" % (ok(c["P6_filter"]), c["P6_filter"]["rejected"],
                                                                         c["P6_filter"]["rejected_c_counter"]))
    L += ["", "## Per-joint tracking (hold windows after settle) and movement", "",
          "| Joint | samples | max err (rad) | mean err | p99 err | tracking | max err during motion (info) | scripted range | observed range | fraction | movement |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in J:
        t, m = p4["per_joint"][n], c["P5_movement"]["per_joint"][n]
        L.append("| %s | %d | %.5f | %.5f | %.5f | %s | %.4f | [%.3f, %.3f] | [%.4f, %.4f] | %.3f | %s |" % (
            n, t["samples"], t["max_err"], t["mean_err"], t["p99_err"], "PASS" if t["ok"] else "FAIL",
            t["max_err_during_motion"], m["scripted_min"], m["scripted_max"], m["observed_min"], m["observed_max"],
            m["fraction"], "PASS" if m["ok"] else "FAIL"))
    note = R["controller"].get("ctrl_log_note")
    if note:
        L += ["", "**Controller log source:** %s. The P3 sub-check 'sim vs ctrl echo mismatch' is therefore not "
              "independent for this run; see the guest-summary cross-check." % note]
    t = R["timing_report_only"]
    L += ["", "## Timing (report only; source: %s)" % t["source"], "",
          "cycles %d; period ms min %.3f / mean %.4f / max %.3f / stdev %.4f; overrun max %d us; overruns >= 1 ms: %d; "
          "missed states %d; sim steps %d (%.2f s sim time, %d episodes started)" % (
              t["cycles"], t["period_ms_min"], t["period_ms_mean"], t["period_ms_max"], t["period_ms_stdev"],
              t["overrun_us_max"], t["overruns_ge_1ms"], t["missed_state_total"], t["sim_steps"], t["sim_time_s"],
              t["episodes_started"]), ""]
    failed = [w for w in R["hold_windows"] if not w["ok"]]
    if failed:
        L += ["## Failed hold windows", "", "| episode | window | samples | max err per joint |", "|---|---|---|---|"]
        for w in failed:
            L.append("| %d | %d | %d | %s |" % (w["episode"], w["window"], w["samples"],
                                                ", ".join("%s %.4f" % (k, v) for k, v in w["max_err"].items())))
    return "\n".join(L) + "\n"


def ok(d):
    return "PASS" if d["ok"] else "FAIL"


if __name__ == "__main__":
    main()
