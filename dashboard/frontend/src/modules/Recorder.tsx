import { useEffect, useMemo, useState } from "react";
import IntegrityProof from "./IntegrityProof";
import FaultLab from "./FaultLab";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { get, useApi } from "../api";
import { useSys } from "../App";
import { Check, Explain, Field, fmt, KV, Section, Seg, SourceTag, StateBlock } from "../components/ui";
import { integrityOf, useRecSummary } from "../hooks";
import type { RecDetail, RecRow, RecSummary } from "../types";
import { replay } from "../twin/replay";

type Flt = "all" | "issues" | "gaps" | "crc" | "pairing";

type View = "ledger" | "proof" | "faults";
const VIEWS: { v: View; label: string; title: string }[] = [
  { v: "ledger", label: "ledger", title: "data path, counters, sequence and records" },
  { v: "proof", label: "integrity proof", title: "one control cycle: observation, action and every check" },
  { v: "faults", label: "fault lab", title: "inject faults into isolated copies and run the real validators" },
];

export default function Recorder() {
  const { status, query, go } = useSys();
  const list = useApi<{ recordings: { id: string; records: number; producer: string; counts: RecSummary["counts"]; file_crc_ok: boolean; error?: string }[] }>("/recordings");
  const [id, setId] = useState<string | null>(query.get("rec"));
  const [q, setQ] = useState("");
  const qRec = query.get("rec");
  useEffect(() => { if (qRec && qRec !== id) setId(qRec); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [qRec]);
  useEffect(() => { if (!id && status.data?.latest_recorded) setId(status.data.latest_recorded.recording); }, [status.data, id]);
  const view = (VIEWS.find((x) => x.v === query.get("view"))?.v ?? "ledger") as View;
  const num = (k: string) => (query.get(k) != null && query.get(k) !== "" ? Number(query.get(k)) : undefined);
  const start = useMemo(() => ({ i: num("i"), cycle: num("cycle") }), // eslint-disable-next-line react-hooks/exhaustive-deps
    [query.get("i"), query.get("cycle")]);
  // the URL carries recording, view and record, so the selection survives module switches and can be linked to
  const nav = (p: { rec?: string | null; view?: View; i?: number }) => {
    const o: Record<string, string> = {};
    const r = p.rec !== undefined ? p.rec : id;
    if (r) o.rec = r;
    const v = p.view ?? view;
    if (v !== "ledger") o.view = v;
    if (p.i != null) o.i = String(p.i);
    go("recorder", o);
  };
  const rec = useRecSummary(id);
  const R = rec.data;
  const recs = (list.data?.recordings ?? []).filter((r) => !q || r.id.toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="flex flex-col gap-12">
      <header className="grid gap-6 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <span className="eyebrow">03 · shared-memory SPSC ring · non-blocking pulses · lower-priority writer</span>
          <h1 className="display mt-2 text-[56px] leading-none">Recorder</h1>
        </div>
        <div className="flex flex-col items-start gap-3 lg:items-end">
          <Seg value={view} onChange={(v) => nav({ view: v })} options={VIEWS} />
          {R && <SourceTag src={R.producer.startsWith("FAULT") ? "GENERATED" : "RECORDED"} path={R.id} at={R.read_at * 1000} />}
        </div>
      </header>
      {status.data?.mode === "LIVE" && status.data.qemu.running && (
        <p className="mono border-l-2 border-lime pl-3 text-[11.5px] text-mute">A QNX run is live. Its recorder file is written inside the guest and becomes available here after it is downloaded
          (<span className="text-ink">qnx_serial.py get</span>, done by the run scripts). Below: recorded files only.</p>
      )}

      <div className="grid gap-10 xl:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="flex flex-col gap-3">
          <span className="eyebrow">recordings · {list.data?.recordings.length ?? "…"}</span>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="filter by path…" aria-label="filter recordings"
            className="mono border hair bg-bg2 px-2 py-1.5 text-[11.5px] placeholder:text-dim" />
          <ul className="scroll-thin max-h-[560px] overflow-auto border-t hair">
            {list.error && <StateBlock kind="error" title="cannot list recordings">{list.error}</StateBlock>}
            {recs.map((r) => {
              const bad = r.error || !r.file_crc_ok || r.counts?.crc_fail || r.counts?.pairing_fail, gap = r.counts?.missing;
              return (
                <li key={r.id}>
                  <button onClick={() => { setId(r.id); nav({ rec: r.id }); }} aria-current={r.id === id}
                    className={"mono grid w-full grid-cols-[8px_1fr] gap-2 border-b hair px-1 py-2 text-left text-[11px] " + (r.id === id ? "bg-bg2 text-ink" : "text-mute hover:text-ink")}>
                    <span className={"mt-1 h-1.5 w-1.5 " + (bad ? "bg-red" : gap ? "bg-amber" : "bg-ice")} />
                    <span className="min-w-0"><span className="block truncate">{r.id.split("/").slice(-2).join("/")}</span>
                      <span className="text-dim">{r.error ? "ERROR" : `${fmt.n(r.records)} rec · ${r.producer}`}</span></span>
                  </button>
                </li>
              );
            })}
          </ul>
        </aside>

        <div className="flex min-w-0 flex-col gap-10">
          {view === "faults" ? <FaultLab source={id} onInspect={(rid, i) => nav({ rec: rid, view: "proof", i })} />
            : view === "proof" && id ? <IntegrityProof id={id} start={start} onSelect={(i) => nav({ i })} />
            : rec.error ? <StateBlock kind="error" title="recording could not be read">{rec.error}</StateBlock>
            : !R ? <StateBlock kind="loading" title="reading recorder file" />
            : <>
              <Architecture R={R} />
              <Telemetry R={R} />
              <Timeline R={R} onPick={(i) => document.dispatchEvent(new CustomEvent("saros-jump", { detail: i }))} />
              <Ledger id={R.id} onProof={(i) => nav({ view: "proof", i })} />
            </>}
        </div>
      </div>
    </div>
  );
}

function Architecture({ R }: { R: RecSummary }) {
  const reduce = useReducedMotion();
  const t = R.trailer as Record<string, number>, cp = R.controller_publish ?? {}, rs = R.recorder_console?.summary ?? {};
  const cap = Number(R.header.capacity), qnx = R.producer.startsWith("saros-rec");
  const stages = [
    { x: 30, w: 150, title: qnx ? "saros-ctrl" : "py_ctrl", sub: qnx ? "SCHED_FIFO 50 · control loop" : "SCHED_OTHER · baseline", rows: [["pushed", cp.rec_pushed ?? t.attempts - t.dropped_full], ["dropped (ring full)", t.dropped_full], ["pair guard", t.pair_errors]] },
    { x: 230, w: 170, title: "SPSC ring", sub: `shared memory · ${cap} × 168 B`, rows: [["attempts (seq)", t.attempts], ["capacity", cap], ["max batch drained", t.max_batch]] },
    { x: 450, w: 150, title: qnx ? "MsgSendPulse" : "Unix dgram notify", sub: "non-blocking wake-up", rows: [["notify ok", t.notify_ok], ["notify fail", t.notify_fail], ["timer wakes", t.pulses_timer]] },
    { x: 650, w: 160, title: qnx ? "saros-rec" : "py_rec", sub: qnx ? `SCHED_FIFO ${rs.expected ?? 20} · writer` : "nice +10 · writer", rows: [["written", t.records_written], ["bad / order", `${t.bad_records} / ${t.order_errors}`], ["write errors", t.write_errors]] },
    { x: 860, w: 130, title: "file", sub: fmt.bytes(R.bytes), rows: [["file CRC-32", R.file_crc_ok ? "valid" : "MISMATCH"], ["producer_done", t.producer_done], ["fsync", rs.fsync_ok ?? "—"]] },
  ];
  return (
    <Section index="03.1" title="Data path" kicker="actual counters from this file's trailer and the processes' summaries">
      <div className="overflow-x-auto">
        <svg viewBox="0 0 1000 210" className="min-w-[860px] w-full">
          <path id="rec-flow" d="M 180 64 L 860 64" fill="none" stroke="var(--color-line2)" />
          {stages.map((s, i) => (
            <g key={i}>
              <line x1={s.x} x2={s.x + s.w} y1={30} y2={30} stroke={i === 0 ? "var(--color-lime)" : i === 3 ? "var(--color-ice)" : "var(--color-mute)"} strokeWidth={i === 0 || i === 3 ? 2 : 1} />
              <text x={s.x} y={22} className="display" fontSize={20} fill="var(--color-ink)">{s.title}</text>
              <text x={s.x} y={48} className="mono" fontSize={9.5} fill="var(--color-mute)">{s.sub}</text>
              {s.rows.map(([k, v], j) => (
                <g key={j}>
                  <text x={s.x} y={100 + j * 22} className="mono" fontSize={9.5} fill="var(--color-mute)">{k}</text>
                  <text x={s.x + s.w} y={100 + j * 22} textAnchor="end" className="mono" fontSize={11}
                    fill={(k === "dropped (ring full)" || k === "notify fail") && Number(v) > 0 ? "var(--color-amber)" : v === "MISMATCH" ? "var(--color-red)" : "var(--color-ink)"}>{typeof v === "number" ? fmt.n(v) : String(v ?? "—")}</text>
                </g>
              ))}
            </g>
          ))}
          {!reduce && Number(t.records_written) > 0 && <text x={500} y={200} textAnchor="middle" className="mono" fontSize={9.5} fill="var(--color-dim)">
            producer never waits: when the ring is full the record is dropped and counted (gaps in seq == dropped_full)</text>}
        </svg>
      </div>
      <Explain>
        The controller copies each record into the ring and sends a pulse — both return immediately, so a slow or stopped recorder can never stall the
        priority-50 loop. The recorder, at a lower priority, drains the ring and does all file I/O. Every push gets a sequence number, so losses are
        provable: missing sequence numbers must add up to the producer's dropped counter.
      </Explain>
    </Section>
  );
}

function Telemetry({ R }: { R: RecSummary }) {
  const t = R.trailer as Record<string, number>, ig = integrityOf(R);
  return (
    <div className="grid grid-cols-2 gap-x-8 gap-y-5 border-t hair pt-6 sm:grid-cols-4 lg:grid-cols-6">
      <Field k="Produced" v={fmt.n(t.attempts)} hint="push attempts (= next sequence number)" />
      <Field k="Consumed" v={fmt.n(t.records_written)} hint="records written to the file" />
      <Field k="Dropped" v={fmt.n(t.dropped_full)} tone={t.dropped_full ? "warn" : undefined} hint="refused: ring full" />
      <Field k="Notify fail" v={fmt.n(t.notify_fail)} tone={t.notify_fail ? "warn" : undefined} hint="failed wake-ups (record still in the ring)" />
      <Field k="CRC failures" v={fmt.n(R.counts.crc_fail)} tone={R.counts.crc_fail ? "bad" : undefined} hint="records failing CRC-32 / magic" />
      <Field k="Sequence gaps" v={`${R.counts.gap_events} · ${R.counts.missing}`} tone={R.counts.missing ? "warn" : undefined} hint="gap events · missing records" />
      <Field k="Whole-file CRC" v={R.file_crc_ok ? "VALID" : "MISMATCH"} tone={R.file_crc_ok ? "ok" : "bad"} hint="CRC-32 over every byte before the trailer field" />
      <Field k="Completion" v={Number(t.producer_done) === 1 ? "DONE" : "INCOMPLETE"} tone={Number(t.producer_done) === 1 ? "ok" : "bad"} hint="controller set producer_done before the recorder stopped" />
      <Field k="Accounting" v={R.file_gate.accounting?.accounting_closes ? "CLOSES" : "OPEN"} tone={R.file_gate.accounting?.accounting_closes ? "ok" : "bad"} hint="written + dropped == attempts and attempts + pair_errors == actions" />
      <Field k="Pairing" v={R.counts.pairing_fail ? `${R.counts.pairing_fail} FAIL` : "EXACT"} tone={R.counts.pairing_fail ? "bad" : "ok"} hint="action == clamp(target) bit-exact" />
      <Field k="verify_rec" v={R.verify_rec ? (R.verify_rec.PASS ? "PASS" : "FAIL") : "n/a"} tone={R.verify_rec ? (R.verify_rec.PASS ? "ok" : "bad") : "mute"} hint="independent check vs simulator logs (Phase 2)" />
      <Field k="Integrity" v={ig.toUpperCase()} tone={ig === "pass" ? "ok" : ig === "gaps" ? "warn" : "bad"} />
    </div>
  );
}

function Timeline({ R, onPick }: { R: RecSummary; onPick: (i: number) => void }) {
  const [hover, setHover] = useState<number | null>(null);
  const bins = R.timeline, b = hover != null ? bins[hover] : null;
  return (
    <Section index="03.2" title="Sequence" kicker={`${fmt.n(R.records)} records · ${bins.length} bins · click to inspect`}>
      <div className="relative">
        <div className="flex h-14 w-full items-stretch gap-px" onMouseLeave={() => setHover(null)} role="list" aria-label="record sequence timeline">
          {bins.map((x, i) => {
            const c = x.crc || x.nonfinite ? "bg-red" : x.pair ? "bg-red" : x.gap ? "bg-amber" : "bg-ice/70";
            const tall = x.crc || x.pair || x.gap || x.nonfinite;
            return <button key={i} role="listitem" onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} onClick={() => onPick(x.i0)}
              aria-label={`records ${x.i0}-${x.i1}, cycles ${x.cycle0}-${x.cycle1}`} className={"flex-1 self-end " + c} style={{ height: tall ? "100%" : "45%" }} />;
          })}
        </div>
        <div className="mono mt-1 flex justify-between text-[10px] text-dim"><span>cycle {R.cycle_range?.[0]}</span><span>episodes {R.episodes.join(" · ")}</span><span>cycle {R.cycle_range?.[1]}</span></div>
        {b && (
          <div className="mono pointer-events-none absolute -top-16 left-0 border hair bg-bg2 px-2 py-1 text-[10.5px]" style={{ left: `min(calc(${(hover! / bins.length) * 100}% ), calc(100% - 260px))` }}>
            records {b.i0}–{b.i1} · cycles {b.cycle0}–{b.cycle1}<br />
            <span className="text-ice">ok {b.ok}</span> · <span className={b.gap ? "text-amber" : "text-dim"}>missing {b.gap}</span> · <span className={b.crc ? "text-red" : "text-dim"}>crc {b.crc}</span> · <span className={b.pair ? "text-red" : "text-dim"}>pairing {b.pair}</span>
          </div>
        )}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {R.episode_status.map((e) => (
          <span key={e.sim_episode_id} className={"mono border px-2 py-1 text-[10.5px] " + (e.status === "ACCEPT" ? "border-lime/40 text-lime" : "border-amber/50 text-amber")}
            title={e.reasons.join("; ") || "all checks pass"}>EP {e.sim_episode_id} · {e.status} · {e.frames}/{e.expected}</span>
        ))}
        <span className="mono self-center text-[10px] text-dim">episode decisions by saros.quality (default thresholds)</span>
      </div>
    </Section>
  );
}

function Ledger({ id, onProof }: { id: string; onProof: (i: number) => void }) {
  const [flt, setFlt] = useState<Flt>("all");
  const [off, setOff] = useState(0);
  const [sel, setSel] = useState<number | null>(null);
  const [cyc, setCyc] = useState("");
  const page = useApi<{ total: number; rows: RecRow[] }>("/recordings/records", { id, offset: off, limit: 40, filter: flt });
  useEffect(() => { setOff(0); setSel(null); }, [id]);
  const changeFlt = (f: Flt) => { setFlt(f); setOff(0); setSel(null); };
  useEffect(() => {
    const f = (e: Event) => { const i = (e as CustomEvent).detail as number; setFlt("all"); setOff(Math.floor(i / 40) * 40); setSel(i); };
    document.addEventListener("saros-jump", f);
    return () => document.removeEventListener("saros-jump", f);
  }, []);
  const total = page.data?.total ?? 0;
  return (
    <Section index="03.3" title="Records" kicker="each action with the observation it was computed from"
      right={<div className="flex flex-wrap items-center gap-3">
        <Seg value={flt} onChange={changeFlt} options={[{ v: "all", label: "all" }, { v: "issues", label: "issues" }, { v: "gaps", label: "missing" }, { v: "crc", label: "crc" }, { v: "pairing", label: "pairing" }]} />
        <form onSubmit={(e) => { e.preventDefault(); get<{ index: number }>("/recordings/find", { id, cycle: Number(cyc) }).then((r) => { setFlt("all"); setOff(Math.floor(r.index / 40) * 40); setSel(r.index); }); }}>
          <input value={cyc} onChange={(e) => setCyc(e.target.value.replace(/\D/g, ""))} placeholder="go to cycle" aria-label="go to cycle" className="mono w-28 border hair bg-bg2 px-2 py-1 text-[11px] placeholder:text-dim" />
        </form>
      </div>}>
      <div className="grid gap-8 2xl:grid-cols-[minmax(0,1fr)_520px]">
        <div className="min-w-0">
          {page.error ? <StateBlock kind="error" title="records unavailable">{page.error}</StateBlock> : (
            <>
              <table className="mono w-full text-[11.5px]">
                <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute">
                  <tr className="border-b hair"><th className="py-1.5 font-normal">#</th><th className="font-normal">seq</th><th className="font-normal">cycle</th><th className="font-normal" title="sim step of the observation used">echo</th>
                    <th className="font-normal" title="cycle − echo">lag</th><th className="font-normal">t_cycle (s)</th><th className="font-normal">ep</th><th className="font-normal">crc</th><th className="font-normal">pair</th><th className="font-normal">gap before</th></tr>
                </thead>
                <tbody>
                  {(page.data?.rows ?? []).map((r) => (
                    <tr key={r.i} onClick={() => setSel(r.i)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(r.i)}
                      className={"cursor-pointer border-b hair " + (sel === r.i ? "bg-bg3" : "hover:bg-bg2")}>
                      <td className="py-1.5 text-dim">{r.i}</td><td>{r.seq}</td><td className="text-lime">{r.cycle}</td><td className="text-ice">{r.echo_sim_step}</td>
                      <td className={r.lag !== 1 ? "text-amber" : "text-mute"}>{r.lag}</td><td className="text-mute">{(r.t_cycle_ns / 1e9).toFixed(3)}</td><td className="text-mute">{r.episode}</td>
                      <td><Check ok={r.crc_ok} label={r.crc_ok ? "ok" : "bad"} /></td><td><Check ok={r.pair_ok} label={r.pair_ok ? "ok" : "bad"} /></td>
                      <td className={r.gap_before ? "text-amber" : "text-dim"}>{r.gap_before ? `−${r.gap_before} missing` : "·"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="mono mt-3 flex items-center gap-3 text-[11px] text-mute">
                <button disabled={off === 0} onClick={() => setOff(Math.max(0, off - 40))} className="disabled:opacity-30 hover:text-ink">← prev</button>
                <span>{total ? `${off + 1}–${Math.min(off + 40, total)} of ${fmt.n(total)}` : "no records match"}</span>
                <button disabled={off + 40 >= total} onClick={() => setOff(off + 40)} className="disabled:opacity-30 hover:text-ink">next →</button>
              </div>
            </>
          )}
        </div>
        <AnimatePresence mode="wait">
          {sel != null ? <Detail key={sel} id={id} i={sel} onClose={() => setSel(null)} onProof={() => onProof(sel)} />
            : <motion.div key="none" initial={{ opacity: 0 }} animate={{ opacity: 1 }}><StateBlock kind="empty" title="select a record">Each row is one control cycle. Open one to see the observation, the action computed from it and every integrity check.</StateBlock></motion.div>}
        </AnimatePresence>
      </div>
    </Section>
  );
}

function Detail({ id, i, onClose, onProof }: { id: string; i: number; onClose: () => void; onProof: () => void }) {
  const d = useApi<RecDetail>("/recordings/record", { id, i });
  const D = d.data, X = D?.simulator_crosscheck;
  return (
    <motion.aside initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 8 }} transition={{ type: "spring", stiffness: 260, damping: 30 }}
      className="border-l hair pl-6" aria-label={"record " + i}>
      <div className="flex items-center justify-between">
        <span className="eyebrow text-ink">record {i}</span>
        <span className="flex items-center gap-4">
          <button onClick={() => { replay.pause(); replay.load("rec", id, { at: i }); }} className="eyebrow text-ice hover:text-ink" title="pose the 3D twin at this record's observation (obs_q)">pose twin here ◆</button>
          <button onClick={onProof} className="eyebrow text-lime hover:text-ink" title="open the integrity proof for this cycle">integrity proof →</button>
          <button onClick={onClose} className="eyebrow hover:text-ink" aria-label="close">close ×</button>
        </span>
      </div>
      {d.error ? <StateBlock kind="error" title="record unavailable">{d.error}</StateBlock> : !D ? <StateBlock kind="loading" title="reading" /> : (
        <div className="mt-4 flex flex-col gap-5">
          {/* the pairing, made visible */}
          <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
            <div className="border hair p-3"><span className="eyebrow text-ice">observation</span><div className="mono mt-1 text-[22px] text-ice">step {D.echo_sim_step}</div>
              <div className="mono text-[10.5px] text-mute">sim t {(D.obs_sim_time_ns / 1e9).toFixed(2)} s · ep {D.episode}</div></div>
            <svg width="54" height="20" aria-hidden><path d="M2 10 H48 M40 4 L48 10 L40 16" stroke="var(--color-mute)" fill="none" /></svg>
            <div className="border border-lime/40 p-3"><span className="eyebrow text-lime">action</span><div className="mono mt-1 text-[22px] text-lime">cycle {D.cycle}</div>
              <div className="mono text-[10.5px] text-mute">t {(D.t_cycle_ns / 1e9).toFixed(4)} s · lag {D.cycle - D.echo_sim_step}</div></div>
          </div>
          <p className="text-[12px] leading-relaxed text-mute">The record stores the exact observation the controller used, not merely the latest one. If a state packet is late, the action is still paired
            with what it was computed from (lag &gt; 1), so a dataset never teaches a policy a wrong observation → action mapping.</p>
          <table className="mono w-full text-[11px]">
            <thead className="text-left text-[9.5px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1 font-normal">joint</th><th className="font-normal">q</th><th className="font-normal">target</th><th className="font-normal">clamp(target)</th><th className="font-normal">action</th><th className="font-normal">=</th></tr></thead>
            <tbody>{D.joints.map((j) => (
              <tr key={j.name} className="border-b hair"><td className="py-1 text-ink">{j.name}</td><td className="text-ice">{fmt.rad(j.q)}</td><td className="text-mute">{fmt.rad(j.target)}</td>
                <td className="text-mute">{fmt.rad(j.clamp_target)}</td><td className="text-lime">{fmt.rad(j.action)}</td><td><Check ok={j.action_eq_clamp} label=" " /></td></tr>
            ))}</tbody>
          </table>
          <KV rows={[
            ["seq", D.seq], ["CRC-32", <span key="c">{D.crc32} <Check ok={D.crc_ok} label={D.crc_ok ? "valid" : "INVALID"} /></span>],
            ["gap before", D.gap_before ? <span key="g" className="text-amber">{D.gap_before} records missing</span> : "none"],
            ["filter_rc", D.filter_rc === 0 ? "0 · target accepted (clamped)" : "1 · non-finite target rejected, command held"],
            ["loop overrun", D.loop_overrun_us + " µs"], ["missed states", D.missed_state_total],
          ]} />
          <div className="border-t hair pt-4">
            <span className="eyebrow">independent cross-check · simulator's own log</span>
            {!X ? <p className="mono mt-2 text-[11px] text-dim">no simulator logs next to this recording</p> : (
              <div className="mt-2 flex flex-col gap-1.5">
                <span className="flex items-center gap-2 text-[12px]"><Check ok={X.action_matches_applied} /> action == command the simulator applied for cycle {D.cycle}</span>
                <span className="flex items-center gap-2 text-[12px]"><Check ok={X.obs_matches_sim_state} /> observation == state the simulator sent at step {D.echo_sim_step} (q ≤ 1 ulp)</span>
                <span className="mono text-[10px] text-dim">{X.sim_logs}</span>
              </div>
            )}
          </div>
        </div>
      )}
    </motion.aside>
  );
}
