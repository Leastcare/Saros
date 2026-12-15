"""Phase 4 benchmark data (evidence/v0.4/analysis, written by scripts/p4_analyze.py; definitions in REPORT.md).

Raw per-period data: analysis/periods_raw.csv (run_id, platform, config, rep, cycle, period_ms). The reported per-run
metrics (per_run.json) are RE-COMPUTED here from the raw periods with the same formulas and the two are compared,
so the dashboard only shows benchmark numbers that agree with raw evidence.
"""
import csv
import json
from functools import lru_cache

import numpy as np

from .paths import EVIDENCE, rel

A = EVIDENCE / "v0.4" / "analysis"
P = 10.0
CFG = {"c1": "Quiet · recorder off", "c2": "Quiet · recorder on", "c3": "CPU load · recorder off",
       "c4": "CPU load · recorder on"}
LIMITS = [
    "QNX ran inside QEMU TCG software emulation under WSL2 (guest CLOCK_MONOTONIC), not on physical hardware.",
    "The Linux/Python baseline had no real-time scheduling privileges (SCHED_OTHER, no root); QNX used SCHED_FIFO 50.",
    "Loads differ: 2 guest workers (~65 % busy) vs 12 host workers (~74 % busy).",
    "3 repeats per configuration on one machine; exact Mann-Whitney U with 3 vs 3 cannot go below p = 0.10.",
    "These results compare the tested configurations only; they do not establish general or hardware QNX performance.",
]


@lru_cache(maxsize=1)
def _periods():
    by = {}
    with open(A / "periods_raw.csv", newline="") as f:
        for r in csv.DictReader(f):
            by.setdefault(r["run_id"], []).append(float(r["period_ms"]))
    return {k: np.array(v) for k, v in by.items()}


@lru_cache(maxsize=1)
def data():
    per_run = json.load(open(A / "per_run.json"))
    agg = json.load(open(A / "aggregate.json"))
    pr = _periods()
    bins = np.arange(0, 30.25, 0.25)
    xs = np.round(np.arange(0, 30.05, 0.1), 2)
    runs = []
    verify = []
    for m in per_run["runs"]:
        p = pr[m["run_id"]]
        h, _ = np.histogram(np.clip(p, 0, 30), bins=bins)
        ccdf = [float((p > x).mean()) for x in xs]
        rc = dict(deadline_miss_pct=float(100 * (p > 1.1 * P).mean()), lost_slot_pct=float(100 * (p > 2 * P).mean()),
                  period_p99_ms=float(np.percentile(p, 99)), period_max_ms=float(p.max()),
                  period_median_ms=float(np.median(p)), n_periods=int(len(p)))
        ok = all(abs(rc[k] - m[k]) < 1e-6 for k in rc)
        verify.append(dict(run_id=m["run_id"], ok=ok, recomputed=rc, reported={k: m[k] for k in rc}))
        runs.append(dict(m, hist=h.tolist(), ccdf=ccdf))
    pooled = {}
    for key, a in agg["aggregate"].items():
        pooled[key] = a.get("pooled")
    c4 = {pl: float(100 * (np.concatenate([pr[r] for r in pr if r.startswith(pl + "_c4_")]) > 1.1 * P).mean())
          for pl in ("qnx", "py")}
    c4_runmean = {pl: float(np.mean([100 * (pr[r] > 1.1 * P).mean() for r in pr if r.startswith(pl + "_c4_")]))
                  for pl in ("qnx", "py")}
    return dict(
        source="RECORDED", files=dict(per_run=rel(A / "per_run.json"), aggregate=rel(A / "aggregate.json"),
                                      raw=rel(A / "periods_raw.csv"), report=rel(EVIDENCE / "v0.4" / "REPORT.md")),
        configs=CFG, hist_bins_ms=bins.tolist(), ccdf_x_ms=xs.tolist(), runs=runs,
        aggregate=agg["aggregate"], comparison=agg["qnx_vs_py"], pooled=pooled,
        raw_verification=dict(all_ok=all(v["ok"] for v in verify), runs=verify,
                              headline_c4=dict(definition="% of loop periods > 11 ms (1.1 x 10 ms)",
                                               run_mean_pct=c4_runmean, pooled_pct=c4)),
        limitations=LIMITS, clock_note=("Each platform is timed on its own controller's CLOCK_MONOTONIC (QNX: guest clock "
                                        "under QEMU TCG; Python: WSL2 host clock). Periods are differences within one run "
                                        "on one clock; the clocks are never combined."))


# ---------------------------------------------------------------- recorder isolation (Phase 4 evidence, nothing new)
LOADS = {"quiet": ("c1", "c2"), "busy": ("c3", "c4")}  # (recorder off, recorder on), same load
ISO_LIMITS = [
    "Recorder overhead here is two different things, never mixed: (1) the cost the controller itself measured for "
    "publishing one record (fill + push + notify, µs per cycle), and (2) the change in control-loop timing between "
    "recorder-off and recorder-on runs of the SAME platform under the SAME load. Neither is total system overhead.",
    "Total system CPU / memory / bandwidth / storage overhead was not measured in Phase 4 and is shown as unavailable.",
    "Ring-buffer occupancy over time was not logged by either recorder. The only related measurement is max_batch "
    "(most records drained in one wake-up), a lower bound on peak occupancy.",
    "QNX recorder CPU comes from pidin times, which is tick-sampled and not reliable; Python uses os.times().",
    "The QNX pair is saros-ctrl SCHED_FIFO 50 + saros-rec FIFO 20 (MsgSendPulse); the Linux pair is py_ctrl + py_rec "
    "nice +10 (Unix datagram notify) without real-time privileges. Same design, different implementations.",
]


def _stats(p):
    return dict(n=int(len(p)), mean_ms=float(p.mean()), max_ms=float(p.max()), p99_ms=float(np.percentile(p, 99)),
                deadline_miss_pct=float(100 * (p > 1.1 * P).mean()))


def _rng(v):
    v = [x for x in v if x is not None]
    return dict(mean=float(np.mean(v)), min=float(min(v)), max=float(max(v)), values=v) if v else None


@lru_cache(maxsize=1)
def isolation():
    from . import recordings  # local import: recordings pulls in the saros package
    per_run = json.load(open(A / "per_run.json"))
    pr = _periods()
    by = {(m["platform"], m["config"]): [] for m in per_run["runs"]}
    for m in per_run["runs"]:
        by[(m["platform"], m["config"])].append(m)
    groups, deltas = [], []
    for pl in ("qnx", "py"):
        for load, (c_off, c_on) in LOADS.items():
            g = {}
            for rec_on, c in ((False, c_off), (True, c_on)):
                runs = sorted(by[(pl, c)], key=lambda m: m["rep"])
                per = []
                for m in runs:
                    s = _stats(pr[m["run_id"]])
                    rb = None
                    if rec_on:
                        f = _rec_of_run(m["run_id"])
                        if f:
                            rf = recordings.load(f)[0]
                            rb = dict(file=f, capacity=int(rf.header.get("capacity", 0)), max_batch=int(rf.trailer.get("max_batch", 0)),
                                      written=int(rf.trailer.get("records_written", 0)), dropped_full=int(rf.trailer.get("dropped_full", 0)),
                                      notify_fail=int(rf.trailer.get("notify_fail", 0)))
                    per.append(dict(run_id=m["run_id"], rep=m["rep"], **s, publish_mean_us=m.get("publish_mean_us"),
                                    publish_p99_us=m.get("publish_p99_us"), publish_max_us=m.get("publish_max_us"),
                                    rec_cpu_pct=m.get("rec_cpu_pct"), ring=rb))
                pooled = _stats(np.concatenate([pr[m["run_id"]] for m in runs]))
                g[rec_on] = dict(platform=pl, load=load, recorder=rec_on, config=c, label=CFG[c], runs=per, n_runs=len(per),
                                 n_samples=pooled["n"], pooled=pooled,
                                 run_mean={k: _rng([r[k] for r in per]) for k in ("mean_ms", "max_ms", "p99_ms", "deadline_miss_pct")},
                                 publish_mean_us=_rng([r["publish_mean_us"] for r in per]) if rec_on else None,
                                 publish_p99_us=_rng([r["publish_p99_us"] for r in per]) if rec_on else None,
                                 rec_cpu_pct=_rng([r["rec_cpu_pct"] for r in per]) if rec_on else None,
                                 dropped=sum(r["ring"]["dropped_full"] for r in per if r["ring"]) if rec_on else None,
                                 notify_fail=sum(r["ring"]["notify_fail"] for r in per if r["ring"]) if rec_on else None,
                                 written=sum(r["ring"]["written"] for r in per if r["ring"]) if rec_on else None,
                                 max_batch=max((r["ring"]["max_batch"] for r in per if r["ring"]), default=None) if rec_on else None,
                                 capacity=max((r["ring"]["capacity"] for r in per if r["ring"]), default=None) if rec_on else None)
                groups.append(g[rec_on])
            d = dict(platform=pl, load=load, off=c_off, on=c_on)
            for k in ("mean_ms", "max_ms", "p99_ms", "deadline_miss_pct"):
                a, b = g[False]["run_mean"][k], g[True]["run_mean"][k]
                # difference of the 3-run means; "within spread" when the off and on run ranges overlap
                d[k] = dict(off=a["mean"], on=b["mean"], delta=b["mean"] - a["mean"],
                            overlap=not (b["min"] > a["max"] or b["max"] < a["min"]))
            deltas.append(d)
    return dict(
        source="RECORDED", files=dict(raw=rel(A / "periods_raw.csv"), per_run=rel(A / "per_run.json"), report=rel(EVIDENCE / "v0.4" / "REPORT.md")),
        n_runs=sum(g["n_runs"] for g in groups), n_samples=sum(g["n_samples"] for g in groups), configs=CFG,
        groups=groups, overhead=deltas,
        unavailable=dict(ring_occupancy="not measured (no fill-level log); max_batch shown as a lower bound on peak occupancy",
                         total_system_overhead="not measured in Phase 4 (CPU, memory, bandwidth, storage of the whole system)",
                         qnx_recorder_cpu="pidin times: tick-sampled, not reliable"),
        definitions={
            "period": "t(cycle i) − t(cycle i−1) on the controller's own CLOCK_MONOTONIC (sim_cmd.csv t_cycle_ns), consecutive cycles",
            "missed cycle": "% of periods > 11 ms (1.1 × the 10 ms nominal period)",
            "average period": "mean period; shown as the mean of the 3 run means",
            "maximum period": "longest single period in a run; mean of the 3 run maxima (and the range)",
            "publish cost": "time the controller spent publishing one record (fill + ring push + notify), its own clock",
            "dropped": "records refused because the ring was full (producer counter in the file trailer)",
            "timing change": "recorder-on minus recorder-off, same platform and load, difference of 3-run means",
        },
        limitations=LIMITS + ISO_LIMITS, clock_note=data()["clock_note"])


def _rec_of_run(run_id):
    d = EVIDENCE / "v0.4" / "runs" / run_id
    f = next(iter(sorted(d.glob("rec_*.bin"))), None)
    return rel(f) if f else None
