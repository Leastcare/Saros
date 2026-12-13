"""Build verify_run inputs for a saros-ctrl (QNX) run, and cross-check the guest summary against the simulator.

saros-ctrl keeps no per-cycle log (that is v0.2 recorder work). So:
  * <out>_ctrl.csv is DERIVED from the SRCM packets the simulator received (cycle, echo_sim_step, t_cycle_ns,
    loop_overrun_us, missed_state_total). It is NOT an independent guest log; verify_run's two-sided
    echo sub-check is therefore not independent for QNX runs (stated in the summary and the report).
  * The independent evidence from the guest is saros-ctrl's own exit summary (key=value lines printed in
    QNX). This tool parses it and cross-checks its counters against the simulator's counters.
Usage: python -m saros.qnx_run_adapter --sim <prefix> --guest-summary <file> --out <prefix>
"""
import argparse
import csv
import json
import re

NOTE = ("derived from SRCM packets received by the simulator (not an independent guest log); "
        "timing = QEMU TCG emulation, guest CLOCK_MONOTONIC t_cycle_ns")


def parse_guest_summary(path):
    text = open(path, errors="replace").read()
    if "saros-ctrl summary:" not in text:
        raise SystemExit("no saros-ctrl summary found in %s" % path)
    block = text[text.index("saros-ctrl summary:"):]
    kv = {}
    # v2: keys may contain digits (e.g. overruns_ge_1ms); v1 used [A-Za-z_]+ and missed them
    for k, v in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s;]+)", block):
        kv.setdefault(k, v)
    return kv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", required=True)
    ap.add_argument("--guest-summary", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    g = parse_guest_summary(a.guest_summary)
    sim = json.load(open(a.sim + "_summary.json"))
    rows = list(csv.DictReader(open(a.sim + "_cmd.csv", newline="")))

    with open(a.out + "_ctrl.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "t_cycle_ns", "loop_overrun_us", "new_state", "used_sim_step", "missed_state_total",
                    "filter_rc", "sent_flags", "bad_rx", "source"])
        for r in rows:
            w.writerow([r["cycle"], r["t_cycle_ns"], r["loop_overrun_us"], "", r["echo_sim_step"],
                        r["missed_state_total"], "", r["flags"], "", "SRCM@sim"])

    gi = lambda k: int(g[k])
    bad_rx = gi("bad_size") + gi("bad_magic") + gi("foreign_rx")
    summ = dict(source="saros-ctrl exit summary (QNX guest) + SRCM-derived per-cycle data",
                ctrl_log_note=NOTE, timing_note="QEMU TCG emulation, guest CLOCK_MONOTONIC",
                bad_rx=bad_rx, missed_state_total=gi("missed_state_total"),
                filter_rejected=gi("filter_rejected"), filter_rejected_c=gi("filter_rejected"),
                guest_summary=g)
    with open(a.out + "_ctrl_summary.json", "x") as f:
        json.dump(summ, f, indent=2)

    checks = [
        ("guest actions_sent == sim applied", gi("actions_sent"), sim["applied"]),
        ("guest hello_sent == sim hello", gi("hello_sent"), sim["hello"]),
        ("guest shutdown_sent == sim shutdown", gi("shutdown_sent"), sim["shutdown"]),
        # v2: the simulator replies to the controller's LAST action after the controller's final cycle, so that
        # one state is never received (seen identically in host-only I1: 5999 of 6000). v1 expected equality.
        ("guest states_rx in [sim states_sent - 1, sim states_sent]",
         gi("states_rx") in (sim["states_sent"] - 1, sim["states_sent"]), True),
        ("guest bad_size + bad_magic + foreign_rx == 0", bad_rx, 0),
        ("guest send_errors == 0", gi("send_errors"), 0),
        ("guest nonfinite_blocked == 0", gi("nonfinite_blocked"), 0),
        ("guest recv_errors == 0", gi("recv_errors"), 0),
        ("guest wrong_pulse == 0", gi("wrong_pulse"), 0),
        ("guest stop reason == duration", g.get("stop"), "duration"),
    ]
    lines = ["# Guest-summary vs simulator cross-check", "", "| Check | guest | expected | result |", "|---|---|---|---|"]
    ok_all = True
    for name, got, exp in checks:
        ok = got == exp
        ok_all &= ok
        lines.append("| %s | %s | %s | %s |" % (name, got, exp, "PASS" if ok else "FAIL"))
    lines += ["", "**Overall: %s**" % ("PASS" if ok_all else "FAIL"), "",
              "Guest timing (QEMU TCG emulation, guest CLOCK_MONOTONIC): period_ms min=%s mean=%s max=%s; overrun_max_us=%s; "
              "overruns_ge_1ms=%s; late_ge_period=%s" % (g.get("min"), g.get("mean"), g.get("max"), g.get("overrun_max_us"),
                                                       g.get("overruns_ge_1ms"), g.get("late_ge_period")), "",
              "Note: %s" % NOTE, ""]
    with open(a.out + "_crosscheck.md", "x") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    raise SystemExit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
