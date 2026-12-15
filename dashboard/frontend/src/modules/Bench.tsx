import { useMemo, useState } from "react";
import { motion } from "motion/react";
import { fileUrl, useApi } from "../api";
import { Check, Explain, Field, fmt, Section, Seg, SourceTag, StateBlock } from "../components/ui";
import { Hist, Lines, Strip } from "../components/charts";
import type { Bench as B, BenchRun } from "../types";
import { useSys } from "../App";
import Isolation from "./Isolation";

const QNX = "var(--color-lime)", PY = "var(--color-ice)";
const METRICS: { k: string; label: string; unit: string; d: number; hint: string }[] = [
  { k: "deadline_miss_pct", label: "deadline miss", unit: "%", d: 3, hint: "% of loop periods > 11 ms (1.1 × nominal)" },
  { k: "period_p99_ms", label: "p99 period", unit: "ms", d: 3, hint: "99th percentile of the loop period" },
  { k: "period_max_ms", label: "max period", unit: "ms", d: 2, hint: "longest single period in the run" },
  { k: "period_median_ms", label: "median period", unit: "ms", d: 3, hint: "median loop period" },
  { k: "jitter_mean_abs_ms", label: "mean |jitter|", unit: "ms", d: 3, hint: "mean |period − 10 ms|" },
  { k: "jitter_p99_abs_ms", label: "p99 |jitter|", unit: "ms", d: 3, hint: "99th percentile of |period − 10 ms|" },
  { k: "lost_slot_pct", label: "lost slot", unit: "%", d: 3, hint: "% of periods > 20 ms (a whole control slot passed)" },
  { k: "ctrl_cpu_pct", label: "controller CPU", unit: "% of 1 CPU", d: 2, hint: "QNX: pidin times (NOT reliable, see report); Python: os.times()" },
];

export default function Bench() {
  const { query, go } = useSys();
  const view = query.get("view") === "isolation" ? "isolation" : "laboratory";
  return (
    <div className="flex flex-col gap-6">
      <div className="flex justify-end">
        <Seg value={view} onChange={(v) => go("lab", v === "isolation" ? { view: v } : undefined)}
          options={[{ v: "laboratory", label: "laboratory", title: "QNX vs Linux/Python, all configurations" },
                    { v: "isolation", label: "recorder isolation", title: "recorder off vs on: timing change, publish cost, drops" }]} />
      </div>
      {view === "isolation" ? <Isolation /> : <Laboratory />}
    </div>
  );
}

function Laboratory() {
  const q = useApi<B>("/benchmark");
  const [cfg, setCfg] = useState("c4");
  const [metric, setMetric] = useState("deadline_miss_pct");
  const [dist, setDist] = useState<"ccdf" | "hist">("ccdf");
  const D = q.data;
  const runs = useMemo(() => (D?.runs ?? []).filter((r) => r.config === cfg).sort((a, b) => a.platform.localeCompare(b.platform) || a.rep - b.rep), [D, cfg]);
  if (q.error) return <StateBlock kind="error" title="benchmark data could not be read">{q.error}</StateBlock>;
  if (!D) return <StateBlock kind="loading" title="reading Phase 4 evidence (periods_raw.csv)" />;
  const h = D.raw_verification.headline_c4;
  const M = METRICS.find((m) => m.k === metric)!;
  const agg = (pl: string, k: string) => D.aggregate[`${pl}_${cfg}`]?.[k] as { mean: number; min: number; max: number } | undefined;
  return (
    <div className="flex flex-col gap-14">
      <header className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] xl:items-end">
        <div>
          <span className="eyebrow">05 · Phase 4 · QNX saros-ctrl vs Linux/Python baseline · 24 runs</span>
          <h1 className="display mt-2 text-[56px] leading-none">Benchmark<br />laboratory</h1>
          <SourceTag src="RECORDED" path={D.files.raw} className="mt-4" />
        </div>
        {/* headline: CPU load + recorder, recomputed from raw periods */}
        <div className="grid grid-cols-[1fr_1fr] border-t hair pt-5">
          <div>
            <span className="eyebrow">QNX · QEMU TCG emulation</span>
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="display mt-1 text-[72px] leading-none text-lime">{h.run_mean_pct.qnx.toFixed(2)}<span className="text-[28px]"> %</span></motion.div>
          </div>
          <div>
            <span className="eyebrow">Linux / Python · WSL2 host</span>
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }} className="display mt-1 text-[72px] leading-none text-ice">{h.run_mean_pct.py.toFixed(2)}<span className="text-[28px]"> %</span></motion.div>
          </div>
          <p className="col-span-2 mt-3 text-[12.5px] leading-relaxed text-mute">
            Missed cycles under CPU load with the recorder on (c4): {h.definition}, mean of 3 runs each — QNX {h.run_mean_pct.qnx.toFixed(3)} %, Python {h.run_mean_pct.py.toFixed(3)} %.
            <span className="ml-1 inline-flex items-center gap-1"><Check ok={D.raw_verification.all_ok} label={D.raw_verification.all_ok ? `recomputed from raw periods: all ${D.raw_verification.runs.length} runs match the report` : "raw recomputation differs from the report"} /></span>
          </p>
        </div>
      </header>

      <Limitations items={D.limitations} note={D.clock_note} />

      <Section index="05.1" title="Configuration" kicker={D.configs[cfg]}
        right={<Seg value={cfg} onChange={setCfg} options={Object.entries(D.configs).map(([k, v]) => ({ v: k, label: k.toUpperCase(), title: v }))} />}>
        <div className="grid grid-cols-2 gap-x-8 gap-y-5 sm:grid-cols-4 xl:grid-cols-8">
          {METRICS.slice(0, 7).map((m) => {
            const a = agg("qnx", m.k), b = agg("py", m.k);
            return (
              <button key={m.k} onClick={() => setMetric(m.k)} aria-pressed={metric === m.k} title={m.hint}
                className={"flex flex-col gap-1.5 border-t-2 pt-2 text-left transition-colors " + (metric === m.k ? "border-ink" : "border-transparent hover:border-line2")}>
                <span className="eyebrow">{m.label}</span>
                <span className="mono text-[15px] text-lime">{a ? a.mean.toFixed(m.d) : "—"}<span className="ml-1 text-[10px] text-mute">{m.unit}</span></span>
                <span className="mono text-[15px] text-ice">{b ? b.mean.toFixed(m.d) : "—"}<span className="ml-1 text-[10px] text-mute">{m.unit}</span></span>
              </button>
            );
          })}
          <div className="flex flex-col justify-end gap-1 text-[10.5px]"><span className="mono text-lime">■ QNX</span><span className="mono text-ice">■ Python</span><span className="mono text-dim">mean of 3 runs</span></div>
        </div>
        <div className="mt-8 grid gap-10 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <div>
            <div className="mb-2 flex items-center justify-between"><span className="eyebrow">repeatability · {M.label} · each dot one 60 s run</span>
              <select value={metric} onChange={(e) => setMetric(e.target.value)} className="mono border hair bg-bg2 px-2 py-0.5 text-[10.5px]" aria-label="metric">
                {METRICS.map((m) => <option key={m.k} value={m.k}>{m.label}</option>)}
              </select></div>
            <Strip unit={M.unit} fmt={(v) => v.toFixed(M.d)} height={170}
              groups={Object.keys(D.configs).flatMap((c) => (["qnx", "py"] as const).map((pl) => ({
                id: c + pl, label: `${c.toUpperCase()} ${pl === "qnx" ? "QNX" : "PY"}`, color: pl === "qnx" ? QNX : PY,
                values: D.runs.filter((r) => r.config === c && r.platform === pl).map((r) => ({ v: Number(r[metric]), title: r.run_id })),
              })))} />
            {(() => { const c = D.comparison[`${cfg}.${metric}`]; return c ? (
              <p className="mono mt-2 text-[11px] text-mute">{cfg.toUpperCase()}: QNX lower in {c.qnx_lower_in_pairs} run pairs · exact two-sided Mann-Whitney U p = {c.exact_two_sided_p.toFixed(2)} (3 vs 3: smallest attainable p = 0.10)</p>
            ) : <p className="mono mt-2 text-[11px] text-dim">no paired test for this metric</p>; })()}
            {metric === "ctrl_cpu_pct" && <p className="mono mt-1 text-[11px] text-amber">QNX CPU from pidin times is not reliable (tick-sampled accounting); no conclusion is drawn from it.</p>}
          </div>
          <div>
            <div className="mb-2 flex items-center justify-between"><span className="eyebrow">loop-period distribution · {cfg.toUpperCase()} · 6 runs</span>
              <Seg value={dist} onChange={setDist} options={[{ v: "ccdf", label: "tail (CCDF)" }, { v: "hist", label: "histogram" }]} /></div>
            {dist === "ccdf" ? (
              <Lines x={D.ccdf_x_ms} xMax={30} logY yMin={1e-5} xLabel="loop period (ms)" yLabel="P(period > x)"
                refs={[{ x: 11, label: "11 ms miss", color: "var(--color-amber)" }, { x: 20, label: "20 ms lost slot", color: "var(--color-red)" }]}
                series={runs.map((r) => ({ id: r.run_id, label: `${r.platform} r${r.rep}`, color: r.platform === "qnx" ? QNX : PY, values: r.ccdf, dash: r.rep === 2 ? "4 3" : r.rep === 3 ? "1 3" : undefined }))} />
            ) : (
              <Hist bins={D.hist_bins_ms} series={(["qnx", "py"] as const).map((pl) => ({
                id: pl, color: pl === "qnx" ? QNX : PY,
                counts: runs.filter((r) => r.platform === pl).reduce<number[]>((acc, r) => r.hist.map((c, i) => c + (acc[i] ?? 0)), []),
              }))} />
            )}
          </div>
        </div>
      </Section>

      <Section index="05.2" title="Runs" kicker="individual runs, raw-derived values">
        <RunTable runs={runs} />
      </Section>

      <Section index="05.3" title="Matrix" kicker="all configurations · mean (min–max) of 3 runs">
        <Matrix D={D} />
      </Section>

      <Section index="05.4" title="Recorder overhead" kicker="cost of publishing one record per cycle, measured by each controller">
        <div className="grid grid-cols-2 gap-x-8 gap-y-6 lg:grid-cols-4">
          {(["c2", "c4"] as const).map((c) => (["qnx", "py"] as const).map((pl) => {
            const a = D.aggregate[`${pl}_${c}`];
            return (
              <div key={c + pl} className="flex flex-col gap-3 border-t hair pt-3">
                <span className="eyebrow">{c.toUpperCase()} · {pl === "qnx" ? "QNX (TCG)" : "Python"}</span>
                <Field k="publish mean" v={a.publish_mean_us ? a.publish_mean_us.mean.toFixed(1) : "—"} unit="µs" tone={pl === "qnx" ? "ok" : "ice"} hint="fill + push + notify, controller clock" />
                <Field k="publish max" v={a.publish_max_us ? a.publish_max_us.mean.toFixed(0) : "—"} unit="µs" hint="mean over runs of the per-run maximum" />
                <Field k="recorder CPU" v={a.rec_cpu_pct ? a.rec_cpu_pct.mean.toFixed(2) : "—"} unit="%" hint={pl === "qnx" ? "pidin times (not reliable)" : "os.times()"} />
                <Field k="dropped · notify fail" v={`${a.rec_dropped_full?.mean ?? "—"} · ${a.notify_fail?.mean ?? "—"}`} />
              </div>
            );
          }))}
        </div>
        <Explain>With the recorder enabled, QNX p99 stayed flat (c1→c2, c3→c4) while the Python baseline's tail grew under load (c3→c4). Publishing never blocked either controller and no record was dropped in any of the 12 recorder runs.</Explain>
      </Section>

      <div className="mono flex flex-wrap gap-4 text-[11px]">
        {Object.entries(D.files).map(([k, p]) => <a key={k} href={fileUrl(p)} className="text-mute hover:text-ice">{k} · {p}</a>)}
      </div>
    </div>
  );
}

export function Limitations({ items, note }: { items: string[]; note: string }) {
  return (
    <aside className="grid gap-4 border-y border-amber/30 py-4 lg:grid-cols-[160px_1fr]" aria-label="benchmark limitations">
      <span className="eyebrow text-amber">read before comparing</span>
      <ul className="grid gap-x-10 gap-y-1.5 text-[12.5px] leading-relaxed text-mute md:grid-cols-2">
        {items.map((t, i) => <li key={i}><span className="mono mr-2 text-dim">{String(i + 1).padStart(2, "0")}</span>{t}</li>)}
        <li className="md:col-span-2"><span className="mono mr-2 text-dim">{String(items.length + 1).padStart(2, "0")}</span>{note}</li>
      </ul>
    </aside>
  );
}

function RunTable({ runs }: { runs: BenchRun[] }) {
  const cols: [string, string, number][] = [["period_median_ms", "median", 3], ["period_p95_ms", "p95", 3], ["period_p99_ms", "p99", 3], ["period_max_ms", "max", 2],
    ["jitter_mean_abs_ms", "|jit| mean", 3], ["gt10_pct", "> 10 ms %", 1], ["deadline_miss_pct", "> 11 ms %", 3], ["lost_slot_pct", "> 20 ms %", 3], ["missed_state_total", "missed states", 0], ["rec_written", "records", 0], ["rec_dropped_full", "dropped", 0]];
  return (
    <div className="overflow-x-auto">
      <table className="mono w-full min-w-[980px] text-[11.5px]">
        <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1.5 font-normal">run</th>{cols.map(([, l]) => <th key={l} className="font-normal">{l}</th>)}<th className="font-normal">P1–P6</th><th className="font-normal">verify_rec</th></tr></thead>
        <tbody>{runs.map((r) => (
          <tr key={r.run_id} className="border-b hair hover:bg-bg2">
            <td className={"py-1.5 " + (r.platform === "qnx" ? "text-lime" : "text-ice")}>{r.run_id}</td>
            {cols.map(([k, , d]) => <td key={k} className={k === "deadline_miss_pct" ? "text-ink" : "text-mute"}>{r[k] == null ? "—" : fmt.n(Number(r[k]), d)}</td>)}
            <td><Check ok={r.verify_run_PASS as boolean} /></td><td><Check ok={r.verify_rec_PASS as boolean | undefined} /></td>
          </tr>))}</tbody>
      </table>
      <p className="mono mt-2 text-[10.5px] text-dim">periods from each controller's own CLOCK_MONOTONIC (sim_cmd.csv t_cycle_ns); QNX values are QEMU TCG emulation under WSL2.</p>
    </div>
  );
}

function Matrix({ D }: { D: B }) {
  const keys: [string, string, number][] = [["period_p99_ms", "p99 period ms", 3], ["period_max_ms", "max period ms", 2], ["jitter_p99_abs_ms", "p99 |jitter| ms", 3], ["deadline_miss_pct", "deadline miss %", 3], ["lost_slot_pct", "lost slot %", 3], ["publish_mean_us", "publish mean µs", 1]];
  return (
    <div className="overflow-x-auto">
      <table className="mono w-full min-w-[900px] text-[11.5px]">
        <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1.5 font-normal">metric</th>
          {Object.keys(D.configs).flatMap((c) => [<th key={c + "q"} className="font-normal text-lime">{c} qnx</th>, <th key={c + "p"} className="font-normal text-ice">{c} py</th>])}</tr></thead>
        <tbody>{keys.map(([k, l, d]) => (
          <tr key={k} className="border-b hair"><td className="py-1.5 text-ink">{l}</td>
            {Object.keys(D.configs).flatMap((c) => (["qnx", "py"] as const).map((pl) => {
              const a = D.aggregate[`${pl}_${c}`]?.[k] as { mean: number; min: number; max: number } | undefined;
              return <td key={c + pl} className="text-mute">{a ? <><span className="text-ink">{a.mean.toFixed(d)}</span> <span className="text-dim">({a.min.toFixed(d)}–{a.max.toFixed(d)})</span></> : "—"}</td>;
            }))}</tr>))}</tbody>
      </table>
    </div>
  );
}
