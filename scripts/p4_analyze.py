#!/usr/bin/env python3
"""SAROS v0.4 benchmark analysis (run with ~/bench-venv: numpy + matplotlib). Read-only on run data.

Timing source (both platforms, same method): sim_cmd.csv written by the host simulator, column t_cycle_ns = the
CONTROLLER's own CLOCK_MONOTONIC at cycle start, copied into each SRCM packet. For QNX this is the guest clock (QEMU TCG
emulation under WSL2); for Linux/Python it is the host clock. Periods are differences of timestamps from the SAME
clock within ONE run; the two clocks are never subtracted from each other or combined.

Definitions (P = 10 ms nominal period; period_i = (t_i - t_{i-1}) / 1e6 ms for consecutive controller cycles i-1, i):
  min/mean/median/p95/p99/max/std of period_i  (percentiles: numpy 'linear' interpolation)
  jitter_i      = |period_i - P|            -> mean_abs_jitter, p99_abs_jitter, max_abs_jitter
  gt10          = #{period_i > 10.000 ms}   (strict; about half of cycles are > P by noise alone)
  deadline miss = #{period_i > 1.1 P = 11 ms} (cycle started > 10 % of a period late relative to the previous one)
  lost slot     = #{period_i > 2 P = 20 ms}   (a whole 10 ms control slot passed without a command)
  pct values    = 100 * count / N_periods
  schedule lag  = #{loop_overrun_us >= 10000}: lateness >= 1 P vs the controller's OWN ideal schedule t0 + k P
                  (informational: after one stall a non-catching-up periodic timer (QNX) stays shifted, a catch-up
                  loop (Python) recovers by running short periods; the metric therefore favours catch-up loops)
  CPU %         = 100 * (utime + stime) / wall, as % of ONE CPU: QNX from `pidin times` deltas over the ~50 s window
                  between samples A and B (sleep 50); Python from os.times() over the 60 s loop (ctrl) / whole run (rec)
  QEMU host CPU % = 100 * (utime+stime ticks / CLK_TCK) / wall of the guest session (host cost of the emulator)
  publish cost  = controller-measured time of fill + push + notify per record (summary mean/max; Python also p50/p99)
Run-level metrics are aggregated per (platform, configuration) as mean / std / min / max over the 3 repeats; the
pooled distribution concatenates the periods of the 3 repeats. Comparison QNX vs Python per configuration: exact
two-sided Mann-Whitney U on the 3 + 3 run-level values (smallest attainable p = 0.1 with 3 vs 3).
"""
import csv
import glob
import itertools
import json
import os
import re
import sys

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.expanduser("~/saros/evidence/v0.4")
RUNS = os.path.join(ROOT, "runs")
OUT = os.path.join(ROOT, "analysis")
P = 10.0
CFG = {"c1": "no load, recorder off", "c2": "no load, recorder on", "c3": "CPU load, recorder off",
       "c4": "CPU load, recorder on"}
PLAT = {"qnx": "QNX 8.0 saros-ctrl (QEMU TCG emulation under WSL2)", "py": "Linux/Python py_ctrl (WSL2 host)"}
RX = re.compile(r"^(qnx|py)_(c[1-4])_(rec|norec)_(load|noload)_r([1-3])$")


def kv(text, key):
    m = re.search(r"\b%s=([-0-9.]+)" % re.escape(key), text)
    return float(m.group(1)) if m else None


def pidin_samples(text):
    """{label: {pid: (name, utime+stime)}} for samples A and B."""
    out = {}
    for lab in ("A", "B"):
        m = re.search(r"--- cpu sample %s.*?\n(.*?)\nMKRD" % lab, text, re.S)
        rows = {}
        if m:
            for ln in m.group(1).splitlines():
                f = ln.split()
                if len(f) >= 10 and f[0].isdigit():
                    rows[f[0]] = (f[1], float(f[-4]) + float(f[-3]))
        out[lab] = rows
    return out


def run_metrics(d):
    rid = os.path.basename(d)
    plat, cfg, rec, load, rep = RX.match(rid).groups()
    rows = list(csv.DictReader(open(os.path.join(d, "sim_cmd.csv"), newline="")))
    cyc = np.array([int(r["cycle"]) for r in rows])
    t = np.array([int(r["t_cycle_ns"]) for r in rows], dtype=np.int64)
    ov = np.array([int(r["loop_overrun_us"]) for r in rows])
    consec = np.diff(cyc) == 1
    per = (np.diff(t)[consec]) / 1e6
    n = len(per)
    j = np.abs(per - P)
    M = dict(run_id=rid, platform=plat, config=cfg, rep=int(rep), recorder=rec == "rec", load=load == "load",
             n_cycles_logged=int(len(cyc)), n_periods=n,
             period_min_ms=float(per.min()), period_mean_ms=float(per.mean()), period_median_ms=float(np.median(per)),
             period_p95_ms=float(np.percentile(per, 95)), period_p99_ms=float(np.percentile(per, 99)),
             period_max_ms=float(per.max()), period_std_ms=float(per.std()),
             jitter_mean_abs_ms=float(j.mean()), jitter_p99_abs_ms=float(np.percentile(j, 99)),
             jitter_max_abs_ms=float(j.max()),
             gt10_count=int((per > P).sum()), gt11_deadline_miss_count=int((per > 1.1 * P).sum()),
             gt20_lost_slot_count=int((per > 2 * P).sum()))
    M["gt10_pct"] = 100.0 * M["gt10_count"] / n
    M["deadline_miss_pct"] = 100.0 * M["gt11_deadline_miss_count"] / n
    M["lost_slot_pct"] = 100.0 * M["gt20_lost_slot_count"] / n
    M["schedule_lag_ge_P_count"] = int((ov >= 10000).sum())
    M["schedule_lag_ge_P_pct"] = 100.0 * M["schedule_lag_ge_P_count"] / len(ov)
    cc = open(os.path.join(d, "ctrl_console.log"), errors="replace").read()
    rc = open(os.path.join(d, "rec_console.log"), errors="replace").read() if os.path.exists(os.path.join(d, "rec_console.log")) else ""
    blk = cc[cc.rfind("saros-ctrl summary:"):] if "saros-ctrl summary:" in cc else ""
    M["missed_state_total"] = kv(blk, "missed_state_total")
    M["actions_sent"] = kv(blk, "actions_sent")
    if plat == "qnx":
        S = pidin_samples(cc)
        win = 50.0
        def cpu(sub):
            v = [(S["B"][p][1] - S["A"][p][1]) for p in S["B"] if p in S["A"] and sub in S["B"][p][0]]
            return v
        c = cpu("saros-ctrl")
        M["ctrl_cpu_pct"] = 100.0 * c[0] / win if c else None
        r = cpu("saros-rec")
        M["rec_cpu_pct"] = 100.0 * r[0] / win if r else None
        lw = [x for x in cpu("saros-load") if x > 1.0]  # workers (the parent only waits)
        M["load_achieved_busy_fraction"] = float(np.mean(lw) / win) if lw else None
        M["cpu_window"] = "pidin times delta, samples A (~5 s) and B (~55 s), window taken as 50 s (sleep 50)"
        q = json.load(open(os.path.join(d, "qemu_host_cpu.json")))
        M["qemu_host_cpu_pct_of_one_cpu"] = 100.0 * (q["qemu_utime_ticks"] + q["qemu_stime_ticks"]) / q["clk_tck"] / q["wall_s"]
        M["prio_checks_passed"] = kv(blk, "checks_passed")
    else:
        u, s_, w = kv(blk, "user_s"), kv(blk, "sys_s"), kv(blk, "wall_s")
        M["ctrl_cpu_pct"] = 100.0 * (u + s_) / w if w else None
        m = re.search(r"rec_cpu: user_s=([0-9.]+) sys_s=([0-9.]+) wall_s=([0-9.]+)", rc)
        M["rec_cpu_pct"] = 100.0 * (float(m.group(1)) + float(m.group(2))) / float(m.group(3)) if m else None
        M["load_achieved_busy_fraction"] = None  # not captured in matrix runs (harness bug); see load_calibration
        M["cpu_window"] = "os.times() over the 60 s loop (ctrl) / whole recorder run (rec)"
        M["qemu_host_cpu_pct_of_one_cpu"] = None
        M["prio_checks_passed"] = None
    m = re.search(r"publish cost.*?n=(\d+) mean_us=([0-9.]+) max_us=([0-9.]+)", cc)
    M["publish_n"], M["publish_mean_us"], M["publish_max_us"] = (int(m.group(1)), float(m.group(2)), float(m.group(3))) if m else (None, None, None)
    M["publish_p50_us"] = M["publish_p99_us"] = None
    cy = os.path.join(d, "ctrl_cycles.csv")
    if plat == "py" and rec == "rec" and os.path.exists(cy):
        pub = np.array([int(r["publish_ns"]) for r in csv.DictReader(open(cy)) if int(r["publish_ns"]) >= 0]) / 1e3
        M["publish_p50_us"], M["publish_p99_us"] = float(np.median(pub)), float(np.percentile(pub, 99))
    M["rec_written"], M["rec_dropped_full"], M["notify_fail"] = kv(rc, "rec_written"), kv(rc, "rec_dropped_full"), kv(rc, "notify_fail")
    M["rec_integrity"] = (re.search(r"integrity=(PASS|FAIL)", rc).group(1) if "integrity=" in rc else None)
    st = dict(ln.strip().split("=") for ln in open(os.path.join(d, "post_status.txt")) if "=" in ln)
    M["post_status"] = st
    vr = json.load(open(os.path.join(d, "verify_run.json")))
    M["verify_run_PASS"] = vr["PASS"]
    M["P3_pairing_ok"] = vr["checks"]["P3_pairing"]["ok"]
    if os.path.exists(os.path.join(d, "rec_verify_rec.json")):
        v = json.load(open(os.path.join(d, "rec_verify_rec.json")))
        M["verify_rec_PASS"] = v["PASS"]
        M["R5_R6_pairing_ok"] = v["checks"]["R5_action_pairing"]["ok"] and v["checks"]["R6_observation_pairing"]["ok"]
        q = json.load(open(os.path.join(d, "quality", "summary.json")))
        M["quality_accepted_episodes"] = len(q["accepted"])
        M["quality_rejected"] = {str(k): v for k, v in q["rejected"].items()}
    return M, per


def mwu_exact(a, b):
    """exact two-sided Mann-Whitney U p-value for small samples (enumerate all group assignments)."""
    x = list(a) + list(b)
    n = len(a)
    def U(idx):
        g = [x[i] for i in idx]
        h = [x[i] for i in range(len(x)) if i not in idx]
        return sum((gi > hj) + 0.5 * (gi == hj) for gi in g for hj in h)
    u0 = U(range(n))
    us = [U(c) for c in itertools.combinations(range(len(x)), n)]
    mu = n * (len(x) - n) / 2
    return float(np.mean([abs(u - mu) >= abs(u0 - mu) - 1e-9 for u in us])), u0


def main():
    os.makedirs(OUT, exist_ok=True)
    dirs = sorted(d for d in glob.glob(os.path.join(RUNS, "*")) if os.path.isdir(d) and RX.match(os.path.basename(d)))
    excluded = sorted(os.path.basename(d) for d in glob.glob(os.path.join(RUNS, "*")) if os.path.isdir(d) and not RX.match(os.path.basename(d)))
    per_run, periods = [], {}
    raw = open(os.path.join(OUT, "periods_raw.csv"), "x")
    raw.write("run_id,platform,config,rep,cycle,period_ms\n")
    for d in dirs:
        M, per = run_metrics(d)
        per_run.append(M)
        periods[M["run_id"]] = per
        rows = list(csv.DictReader(open(os.path.join(d, "sim_cmd.csv"))))
        cyc = [int(r["cycle"]) for r in rows]
        k = 0
        for a, b in zip(cyc, cyc[1:]):
            if b == a + 1:
                raw.write("%s,%s,%s,%d,%d,%.6f\n" % (M["run_id"], M["platform"], M["config"], M["rep"], b, per[k]))
                k += 1
    raw.close()
    keys = [k for k in per_run[0] if isinstance(per_run[0][k], (int, float)) and not isinstance(per_run[0][k], bool)
            and k not in ("rep",)]
    allkeys = sorted({k for m in per_run for k in m})
    with open(os.path.join(OUT, "per_run.csv"), "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=allkeys)
        w.writeheader()
        for m in per_run:
            w.writerow({k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in m.items()})
    json.dump(dict(definitions=__doc__, runs=per_run, excluded_from_matrix=excluded), open(os.path.join(OUT, "per_run.json"), "x"), indent=2)
    agg = {}
    numk = sorted({k for m in per_run for k, v in m.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and v is not None} - {"rep"})
    for plat in ("qnx", "py"):
        for cfg in CFG:
            ms = [m for m in per_run if m["platform"] == plat and m["config"] == cfg]
            if not ms:
                continue
            A = dict(platform=plat, config=cfg, runs=[m["run_id"] for m in ms])
            for k in numk:
                v = [m[k] for m in ms if m.get(k) is not None]
                if v:
                    A[k] = dict(mean=float(np.mean(v)), std=float(np.std(v, ddof=1)) if len(v) > 1 else 0.0,
                                min=float(np.min(v)), max=float(np.max(v)), values=v)
            pooled = np.concatenate([periods[m["run_id"]] for m in ms])
            A["pooled"] = dict(n=int(len(pooled)), p50=float(np.median(pooled)), p99=float(np.percentile(pooled, 99)),
                               p999=float(np.percentile(pooled, 99.9)), max=float(pooled.max()),
                               deadline_miss_pct=float(100 * (pooled > 1.1 * P).mean()),
                               lost_slot_pct=float(100 * (pooled > 2 * P).mean()))
            A["all_verify_run_PASS"] = all(m["verify_run_PASS"] for m in ms)
            A["all_P3_pairing_ok"] = all(m["P3_pairing_ok"] for m in ms)
            if ms[0]["recorder"]:
                A["all_verify_rec_PASS"] = all(m.get("verify_rec_PASS") for m in ms)
                A["all_rec_integrity_PASS"] = all(m.get("rec_integrity") == "PASS" for m in ms)
            agg["%s_%s" % (plat, cfg)] = A
    cmp_ = {}
    for cfg in CFG:
        for k in ("period_p99_ms", "period_max_ms", "jitter_mean_abs_ms", "jitter_p99_abs_ms", "period_std_ms",
                  "deadline_miss_pct", "lost_slot_pct", "ctrl_cpu_pct"):
            a = agg["qnx_%s" % cfg][k]["values"]
            b = agg["py_%s" % cfg][k]["values"]
            p, u = mwu_exact(a, b)
            cmp_["%s.%s" % (cfg, k)] = dict(qnx=a, py=b, qnx_mean=float(np.mean(a)), py_mean=float(np.mean(b)),
                                            qnx_lower_in_pairs="%d/9" % sum(x < y for x in a for y in b),
                                            mann_whitney_U_qnx=u, exact_two_sided_p=p)
    json.dump(dict(definitions=__doc__, aggregate=agg, qnx_vs_py=cmp_), open(os.path.join(OUT, "aggregate.json"), "x"), indent=2)
    # tables
    L = ["# SAROS v0.4 benchmark: aggregate results", "",
         "QNX numbers: **QEMU TCG emulation under WSL2** (guest CLOCK_MONOTONIC). Python numbers: Linux process on the "
         "WSL2 host (host CLOCK_MONOTONIC). Each cell: mean over 3 repeats (min..max). Definitions: see per_run.json.", ""]
    hdr = ["metric"] + ["%s %s" % (pl, c) for c in CFG for pl in ("qnx", "py")]
    L.append("| " + " | ".join(hdr) + " |")
    L.append("|" + "---|" * len(hdr))
    rowsk = [("period_mean_ms", "%.4f"), ("period_median_ms", "%.3f"), ("period_min_ms", "%.3f"), ("period_p95_ms", "%.3f"),
             ("period_p99_ms", "%.3f"), ("period_max_ms", "%.2f"), ("period_std_ms", "%.3f"), ("jitter_mean_abs_ms", "%.3f"),
             ("jitter_p99_abs_ms", "%.3f"), ("gt10_pct", "%.1f"), ("deadline_miss_pct", "%.3f"), ("lost_slot_pct", "%.3f"),
             ("schedule_lag_ge_P_pct", "%.1f"), ("missed_state_total", "%.1f"), ("ctrl_cpu_pct", "%.2f"), ("rec_cpu_pct", "%.2f"),
             ("publish_mean_us", "%.1f"), ("publish_max_us", "%.0f"), ("rec_written", "%.0f"), ("rec_dropped_full", "%.0f"),
             ("notify_fail", "%.0f"), ("load_achieved_busy_fraction", "%.3f"), ("qemu_host_cpu_pct_of_one_cpu", "%.1f")]
    for k, fm in rowsk:
        cells = []
        for c in CFG:
            for pl in ("qnx", "py"):
                a = agg["%s_%s" % (pl, c)].get(k)
                cells.append("—" if a is None else (fm % a["mean"]) + " (" + (fm % a["min"]) + "–" + (fm % a["max"]) + ")")
        L.append("| %s | %s |" % (k, " | ".join(cells)))
    L += ["", "Pooled periods (3 repeats concatenated):", "", "| platform/config | N | p50 | p99 | p99.9 | max | >11 ms % | >20 ms % |",
          "|---|---|---|---|---|---|---|---|"]
    for key, A in agg.items():
        p = A["pooled"]
        L.append("| %s | %d | %.3f | %.3f | %.3f | %.2f | %.3f | %.3f |" % (key, p["n"], p["p50"], p["p99"], p["p999"], p["max"],
                                                                          p["deadline_miss_pct"], p["lost_slot_pct"]))
    L += ["", "Correctness:", "", "| platform/config | verify_run P1-P6 all PASS | P3 pairing all OK | verify_rec all PASS | recorder integrity all PASS |",
          "|---|---|---|---|---|"]
    for key, A in agg.items():
        L.append("| %s | %s | %s | %s | %s |" % (key, A["all_verify_run_PASS"], A["all_P3_pairing_ok"], A.get("all_verify_rec_PASS", "n/a"),
                                              A.get("all_rec_integrity_PASS", "n/a")))
    L += ["", "QNX vs Python per configuration (run-level values; exact two-sided Mann-Whitney U, 3 vs 3; smallest attainable p = 0.1):", "",
          "| config.metric | QNX mean | Python mean | QNX lower in pairs | exact p |", "|---|---|---|---|---|"]
    for k, v in cmp_.items():
        L.append("| %s | %.3f | %.3f | %s | %.2f |" % (k, v["qnx_mean"], v["py_mean"], v["qnx_lower_in_pairs"], v["exact_two_sided_p"]))
    L += ["", "Excluded from the matrix statistics (smoke tests): " + ", ".join(excluded)]
    open(os.path.join(OUT, "comparison.md"), "x").write("\n".join(L) + "\n")
    # plots
    fig, axs = plt.subplots(2, 2, figsize=(12, 8), sharex=True, sharey=True)
    for ax, c in zip(axs.flat, CFG):
        for pl, col in (("qnx", "tab:blue"), ("py", "tab:orange")):
            for m in [m for m in per_run if m["platform"] == pl and m["config"] == c]:
                x = np.sort(periods[m["run_id"]])
                ccdf = 1.0 - np.arange(len(x)) / len(x)
                ax.semilogy(x, ccdf, color=col, alpha=0.7, lw=1, label="%s r%d" % (pl, m["rep"]))
        ax.axvline(11, color="k", ls=":", lw=0.8)
        ax.axvline(20, color="r", ls=":", lw=0.8)
        ax.set_title("%s: %s" % (c, CFG[c]))
        ax.set_xlabel("loop period (ms)")
        ax.set_ylabel("P(period > x)")
        ax.legend(fontsize=7)
        ax.set_xlim(0, 30)
    fig.suptitle("Loop-period tail (CCDF). QNX = QEMU TCG emulation under WSL2 (guest clock); Python = WSL2 host clock")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "period_ccdf.png"), dpi=110)
    fig, axs = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
    bins = np.arange(0, 30.25, 0.25)
    for ax, c in zip(axs.flat, CFG):
        for pl, col in (("qnx", "tab:blue"), ("py", "tab:orange")):
            pooled = np.concatenate([periods[m["run_id"]] for m in per_run if m["platform"] == pl and m["config"] == c])
            ax.hist(np.clip(pooled, 0, 30), bins=bins, histtype="step", color=col, label=pl, log=True)
        ax.set_title("%s: %s (3 repeats pooled)" % (c, CFG[c]))
        ax.set_xlabel("loop period (ms)")
        ax.legend()
    fig.suptitle("Loop-period distribution. QNX = QEMU TCG emulation under WSL2")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "period_hist.png"), dpi=110)
    for metric, fn, ttl in (("deadline_miss_pct", "deadline_miss.png", "Deadline misses: % of periods > 11 ms"),
                            ("period_p99_ms", "p99_period.png", "p99 loop period (ms)"),
                            ("publish_mean_us", "publish_cost.png", "Recorder publish cost per cycle, mean (us)")):
        fig, ax = plt.subplots(figsize=(9, 4.5))
        xs = np.arange(4)
        for off, pl, col in ((-0.2, "qnx", "tab:blue"), (0.2, "py", "tab:orange")):
            means, lo, hi = [], [], []
            for c in CFG:
                a = agg["%s_%s" % (pl, c)].get(metric)
                means.append(a["mean"] if a else 0)
                lo.append(a["mean"] - a["min"] if a else 0)
                hi.append(a["max"] - a["mean"] if a else 0)
            ax.bar(xs + off, means, 0.4, yerr=[lo, hi], capsize=3, color=col, label=PLAT[pl])
        ax.set_xticks(xs)
        ax.set_xticklabels(["%s\n%s" % (c, CFG[c]) for c in CFG], fontsize=8)
        ax.set_title(ttl + " (bars: mean of 3 repeats, whiskers: min..max)")
        ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, fn), dpi=110)
    print(open(os.path.join(OUT, "comparison.md")).read())


if __name__ == "__main__":
    sys.exit(main())
