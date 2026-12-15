// 05 · Benchmark › Recorder isolation. Recorder off vs on for the same platform and load, from Phase 4 evidence
// (periods_raw.csv, per_run.json, recorder file trailers). Unmeasured quantities are labelled unavailable.
import { useState } from "react";
import { useApi } from "../api";
import { Field, fmt, KV, Section, Seg, SourceTag, StateBlock } from "../components/ui";
import { Strip } from "../components/charts";
import { Limitations } from "./Bench";

interface Rng { mean: number; min: number; max: number; values: number[] }
interface Run { run_id: string; rep: number; n: number; mean_ms: number; max_ms: number; p99_ms: number; deadline_miss_pct: number; publish_mean_us: number | null; publish_p99_us: number | null; rec_cpu_pct: number | null;
  ring: { file: string; capacity: number; max_batch: number; written: number; dropped_full: number; notify_fail: number } | null }
interface Grp { platform: "qnx" | "py"; load: "quiet" | "busy"; recorder: boolean; config: string; label: string; runs: Run[]; n_runs: number; n_samples: number;
  run_mean: Record<"mean_ms" | "max_ms" | "p99_ms" | "deadline_miss_pct", Rng>; publish_mean_us: Rng | null; publish_p99_us: Rng | null; rec_cpu_pct: Rng | null;
  dropped: number | null; notify_fail: number | null; written: number | null; max_batch: number | null; capacity: number | null }
type MK = "deadline_miss_pct" | "mean_ms" | "max_ms" | "p99_ms";
interface Ov { platform: "qnx" | "py"; load: string; off: string; on: string } 
interface Iso { source: "RECORDED"; files: Record<string, string>; n_runs: number; n_samples: number; configs: Record<string, string>; groups: Grp[];
  overhead: (Ov & Record<MK, { off: number; on: number; delta: number; overlap: boolean }>)[];
  unavailable: Record<string, string>; definitions: Record<string, string>; limitations: string[]; clock_note: string }

const PL = { qnx: { name: "QNX · saros-ctrl + saros-rec", short: "QNX (QEMU TCG)", c: "var(--color-lime)", t: "text-lime" },
             py: { name: "Linux · py_ctrl + py_rec", short: "Linux / Python", c: "var(--color-ice)", t: "text-ice" } } as const;
const M: Record<MK, { label: string; unit: string; d: number; dd: number }> = {
  deadline_miss_pct: { label: "missed cycles", unit: "%", d: 3, dd: 3 },
  mean_ms: { label: "average period", unit: "ms", d: 4, dd: 4 },
  max_ms: { label: "maximum period", unit: "ms", d: 2, dd: 2 },
  p99_ms: { label: "p99 period", unit: "ms", d: 3, dd: 3 },
};

export default function Isolation() {
  const q = useApi<Iso>("/benchmark/isolation");
  const [mk, setMk] = useState<MK>("deadline_miss_pct");
  const D = q.data;
  if (q.error) return <StateBlock kind="error" title="isolation data could not be read">{q.error}</StateBlock>;
  if (!D) return <StateBlock kind="loading" title="reading Phase 4 evidence" />;
  const G = (pl: string, c: string) => D.groups.find((g) => g.platform === pl && g.config === c)!;
  const on = D.groups.filter((g) => g.recorder);
  return (
    <div className="flex flex-col gap-14" data-testid="isolation">
      <header className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] xl:items-end">
        <div>
          <span className="eyebrow">05 · Phase 4 · shared-memory ring · non-blocking notify · lower-priority writer</span>
          <h1 className="display mt-2 text-[56px] leading-none">Recorder<br />isolation</h1>
          <SourceTag src="RECORDED" path={D.files.raw} className="mt-4" />
        </div>
        <div className="grid grid-cols-3 gap-6 border-t hair pt-5">
          <Field k="Benchmark runs" v={`${D.n_runs} runs`} big hint="60 s each, 3 repeats per configuration and platform" />
          <Field k="Loop periods" v={fmt.n(D.n_samples)} big hint="every consecutive-cycle period in periods_raw.csv" />
          <Field k="Configurations" v="2 × 4" big hint="QNX and Linux/Python × quiet/busy × recorder off/on (c1–c4)" />
          <p className="col-span-3 text-[12.5px] leading-relaxed text-mute">
            Each comparison holds the platform and the load fixed and changes only the recorder: c1 → c2 (quiet) and c3 → c4 (CPU load).
            QNX and Linux are never compared inside these deltas.
          </p>
        </div>
      </header>

      <Limitations items={D.limitations} note={D.clock_note} />

      <Section index="05.5" title="Recorder off vs on" kicker="same platform · same load · each dot one 60 s run"
        right={<Seg value={mk} onChange={setMk} options={(Object.keys(M) as MK[]).map((k) => ({ v: k, label: M[k].label }))} />}>
        <div className="grid gap-x-10 gap-y-10 lg:grid-cols-2">
          {D.overhead.map((o) => {
            const a = G(o.platform, o.off), b = G(o.platform, o.on), d = o[mk], m = M[mk];
            return (
              <div key={o.platform + o.load} className="flex flex-col gap-3 border-t hair pt-4" data-testid={`iso-${o.platform}-${o.load}`}>
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className={"eyebrow " + PL[o.platform].t}>{PL[o.platform].short} · {o.load === "quiet" ? "quiet" : "CPU load"}</span>
                  <span className="mono text-[10.5px] text-dim">{o.off} → {o.on} · {a.n_runs}+{b.n_runs} runs · {fmt.n(a.n_samples + b.n_samples)} periods</span>
                </div>
                <div className="grid grid-cols-3 gap-4">
                  <Field k="recorder off" v={d.off.toFixed(m.d)} unit={m.unit} hint={`${a.label}: mean of ${a.n_runs} runs`} />
                  <Field k="recorder on" v={d.on.toFixed(m.d)} unit={m.unit} tone={o.platform === "qnx" ? "ok" : "ice"} hint={`${b.label}: mean of ${b.n_runs} runs`} />
                  <Field k="change" v={(d.delta >= 0 ? "+" : "") + d.delta.toFixed(m.dd)} unit={m.unit}
                    tone={d.overlap ? "mute" : d.delta > 0 ? "warn" : "ok"}
                    hint={d.overlap ? "the off and on run ranges overlap: the change is within run-to-run spread" : "the on runs lie entirely outside the off runs' range"} />
                </div>
                <Strip unit={m.unit} fmt={(v) => v.toFixed(m.d)} height={130}
                  groups={[{ id: "off", label: "off", color: "var(--color-mute)", values: a.runs.map((r) => ({ v: r[mk], title: r.run_id })) },
                           { id: "on", label: "on", color: PL[o.platform].c, values: b.runs.map((r) => ({ v: r[mk], title: r.run_id })) }]} />
                <p className={"mono text-[10.5px] " + (d.overlap ? "text-dim" : d.delta > 0 ? "text-amber" : "text-mute")}>
                  {d.overlap ? "within run-to-run spread (off and on ranges overlap)" : d.delta > 0 ? "outside run-to-run spread: worse with the recorder on" : "outside run-to-run spread: lower with the recorder on"}
                  {" "}· off {a.run_mean[mk].min.toFixed(m.d)}–{a.run_mean[mk].max.toFixed(m.d)} · on {b.run_mean[mk].min.toFixed(m.d)}–{b.run_mean[mk].max.toFixed(m.d)} {m.unit}
                </p>
              </div>
            );
          })}
        </div>
        <p className="mono mt-6 text-[10.5px] leading-relaxed text-dim">3 runs per configuration: a change is reported as outside the spread only when the ranges do not overlap. That is a description of these runs, not a statistical test.</p>
      </Section>

      <Section index="05.6" title="Cost inside the loop" kicker="measured by each controller while publishing one record per cycle">
        <div className="overflow-x-auto">
          <table className="mono w-full min-w-[760px] text-[11.5px]">
            <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair">
              <th className="py-1.5 font-normal">configuration</th><th className="font-normal">publish mean</th><th className="font-normal">publish p99</th>
              <th className="font-normal">share of 10 ms period</th><th className="font-normal">recorder CPU</th><th className="font-normal">total system overhead</th></tr></thead>
            <tbody>{on.map((g) => (
              <tr key={g.platform + g.config} className="border-b hair">
                <td className={"py-1.5 " + PL[g.platform].t}>{PL[g.platform].short} · {g.config} · {g.load === "quiet" ? "quiet" : "load"}</td>
                <td className="text-ink">{g.publish_mean_us ? g.publish_mean_us.mean.toFixed(1) + " µs" : "unavailable"}</td>
                <td className="text-mute">{g.publish_p99_us ? g.publish_p99_us.mean.toFixed(1) + " µs" : "unavailable"}</td>
                <td className="text-mute" title="publish mean / 10 000 µs">{g.publish_mean_us ? (g.publish_mean_us.mean / 100).toFixed(2) + " %" : "—"}</td>
                <td className={g.platform === "qnx" ? "text-amber" : "text-mute"} title={g.platform === "qnx" ? D.unavailable.qnx_recorder_cpu : "os.times() of py_rec"}>
                  {g.rec_cpu_pct ? g.rec_cpu_pct.mean.toFixed(2) + " %" + (g.platform === "qnx" ? " (unreliable)" : "") : "unavailable"}</td>
                <td className="text-dim">unavailable</td>
              </tr>))}</tbody>
          </table>
        </div>
        <p className="mono mt-2 text-[10.5px] text-dim">publish = fill + ring push + notify, timed on the controller's own clock (QNX: QEMU TCG guest clock). Total system overhead: {D.unavailable.total_system_overhead}.</p>
      </Section>

      <Section index="05.7" title="Ring buffer" kicker="from the recorder files' trailers (12 recorder-on runs)">
        <div className="grid gap-10 xl:grid-cols-[minmax(0,1fr)_340px]">
          <div className="overflow-x-auto">
            <table className="mono w-full min-w-[520px] text-[11.5px]">
              <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair">
                <th className="py-1.5 font-normal">run</th><th className="font-normal">capacity</th><th className="font-normal">written</th><th className="font-normal">dropped</th>
                <th className="font-normal">notify fail</th><th className="font-normal" title="most records drained in one wake-up">max batch</th></tr></thead>
              <tbody>{on.flatMap((g) => g.runs).map((r) => r.ring && (
                <tr key={r.run_id} className="border-b hair">
                  <td className={"py-1.5 " + (r.run_id.startsWith("qnx") ? "text-lime" : "text-ice")}>{r.run_id}</td>
                  <td className="text-mute">{fmt.n(r.ring.capacity)}</td><td className="text-ink">{fmt.n(r.ring.written)}</td>
                  <td className={r.ring.dropped_full ? "text-amber" : "text-mute"}>{fmt.n(r.ring.dropped_full)}</td>
                  <td className={r.ring.notify_fail ? "text-amber" : "text-mute"}>{fmt.n(r.ring.notify_fail)}</td>
                  <td className="text-ink">{r.ring.max_batch}</td>
                </tr>))}</tbody>
            </table>
          </div>
          <div className="flex flex-col gap-4">
            <Field k="Records dropped (all 12 runs)" v={fmt.n(on.reduce((a, g) => a + (g.dropped ?? 0), 0))} big tone={on.some((g) => g.dropped) ? "warn" : "ok"} hint="pushes refused because the ring was full" />
            <div>
              <span className="eyebrow">ring occupancy</span>
              <p className="mt-1 text-[12.5px] leading-relaxed text-mute"><span className="text-amber">Unavailable:</span> {D.unavailable.ring_occupancy}. Largest batch in any run: {Math.max(...on.map((g) => g.max_batch ?? 0))} of {Math.max(...on.map((g) => g.capacity ?? 0))} slots.</p>
            </div>
          </div>
        </div>
      </Section>

      <Section index="05.8" title="Definitions" kicker="what each number means">
        <KV rows={Object.entries(D.definitions).map(([k, v]) => [k, <span key={k} className="text-mute">{v}</span>])} />
      </Section>
    </div>
  );
}
