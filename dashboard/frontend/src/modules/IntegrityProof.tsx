// 03 · Recorder › Integrity proof. One control cycle, every check the existing validators apply to it, and the
// independent simulator-log comparison. The selected record also poses the 3D twin (its obs_q).
import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { useApi } from "../api";
import { Check, fmt, KV, SourceTag, StateBlock } from "../components/ui";
import type { Proof } from "../types";
import { replay } from "../twin/replay";

export default function IntegrityProof({ id, start, onSelect }: { id: string; start: { i?: number; cycle?: number }; onSelect: (i: number) => void }) {
  const [sel, setSel] = useState<{ i?: number; cycle?: number }>(start);
  const [cyc, setCyc] = useState("");
  const [sync, setSync] = useState(true);
  useEffect(() => { setSel(start); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [id, start.i, start.cycle]);
  const q = useApi<Proof>("/integrity/proof", { id, i: sel.i, cycle: sel.cycle });
  const P = q.data;
  // keep the twin on the record under inspection (paused: the proof is about one cycle)
  useEffect(() => {
    if (!P || !sync) return;
    replay.pause();
    replay.load("rec", id, { at: P.i });
  }, [P, id, sync]);
  const go = (i: number) => { setSel({ i }); onSelect(i); };
  const nextBad = P ? P.failing_records.first.find((k) => k > P.i) ?? P.failing_records.first[0] : undefined;

  if (q.error) return <StateBlock kind="error" title="integrity proof unavailable">{q.error}</StateBlock>;
  if (!P) return <StateBlock kind="loading" title="checking the record" />;
  const pass = P.verdict === "PASS";
  return (
    <div className="flex flex-col gap-8" aria-label="integrity proof">
      {P.test_copy && (
        <p className="mono border-l-2 border-amber pl-3 text-[11.5px] text-amber" role="note">
          TEST COPY — this file was written by the fault-injection lab in dashboard/var/faults/. It is not experiment data.
        </p>
      )}
      {/* navigation */}
      <div className="flex flex-wrap items-center gap-3">
        <button className="mono border border-line2 px-2.5 py-1.5 text-[11px] text-ink hover:border-ink disabled:opacity-30" disabled={!P.prev} onClick={() => P.prev && go(P.prev.i)}>
          ← cycle {P.prev?.cycle ?? "—"}</button>
        <form className="flex items-center gap-1.5" onSubmit={(e) => { e.preventDefault(); if (cyc) { setSel({ cycle: Number(cyc) }); } }}>
          <input value={cyc} onChange={(e) => setCyc(e.target.value.replace(/\D/g, ""))} placeholder="cycle…" aria-label="go to cycle"
            className="mono w-24 border hair bg-bg2 px-2 py-1.5 text-[11px] placeholder:text-dim" />
          <button className="mono border border-line2 px-2.5 py-1.5 text-[11px] text-ink hover:border-ink">go</button>
        </form>
        <button className="mono border border-line2 px-2.5 py-1.5 text-[11px] text-ink hover:border-ink disabled:opacity-30" disabled={!P.next} onClick={() => P.next && go(P.next.i)}>
          cycle {P.next?.cycle ?? "—"} →</button>
        {P.failing_records.count > 0 && nextBad != null && (
          <button className="mono border border-red/60 px-2.5 py-1.5 text-[11px] text-red hover:bg-red/10" onClick={() => go(nextBad)}>
            next failing record ({fmt.n(P.failing_records.count)} in file)</button>
        )}
        <label className="mono ml-auto flex items-center gap-1.5 text-[10.5px] text-mute" title="pose the 3D twin at the observation of this record">
          <input type="checkbox" checked={sync} onChange={(e) => setSync(e.target.checked)} className="accent-[var(--color-ice)]" /> sync 3D twin
        </label>
        <button className="mono text-[10.5px] text-mute hover:text-ink" title="inspect the record the twin is showing"
          onClick={() => { const r = replay.get(); if (r.src?.kind === "rec" && r.src.id === id) go(r.k); }}>use twin position</button>
      </div>
      {P.requested_found === false && (
        <p className="mono text-[11.5px] text-amber">cycle {P.requested_cycle} is not in this file; showing the next recorded cycle {P.cycle}{P.gap_before ? ` (it follows a gap of ${P.gap_before} missing records)` : ""}.</p>
      )}

      {/* verdict */}
      <motion.div key={P.i + P.recording} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}
        className={"grid gap-6 border-y py-6 lg:grid-cols-[240px_minmax(0,1fr)] " + (pass ? "border-lime/30" : "border-red/40")}>
        <div>
          <span className="eyebrow">cycle {P.cycle} · record {P.i} of {fmt.n(P.n - 1)}</span>
          <div className={"display mt-1 text-[76px] leading-none " + (pass ? "text-lime" : "text-red")} data-testid="proof-verdict">{P.verdict}</div>
          <SourceTag src={P.source} path={P.recording} className="mt-2" />
        </div>
        <div className="flex flex-col gap-4">
          <p className={"text-[15px] leading-relaxed " + (pass ? "text-ink" : "text-red")} data-testid="proof-explanation">{P.explanation}</p>
          <div className="grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-4">
            <Cell k="cycle id" v={P.cycle} c="text-lime" />
            <Cell k="sim step id" v={P.echo_sim_step} c="text-ice" />
            <Cell k="sequence" v={P.seq} />
            <Cell k="lag" v={P.lag} c={P.lag !== 1 ? "text-amber" : undefined} title={P.lag_note} />
            <Cell k="controller time" v={(P.t_cycle_ns / 1e9).toFixed(4) + " s"} title="t_cycle_ns, controller CLOCK_MONOTONIC (QEMU TCG guest clock for QNX runs)" />
            <Cell k="observation sim time" v={(P.obs_sim_time_ns / 1e9).toFixed(2) + " s"} />
            <Cell k="episode" v={P.episode} />
            <Cell k="CRC-32" v={P.crc32} />
          </div>
        </div>
      </motion.div>

      {/* the pair */}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="border hair p-4">
          <span className="eyebrow text-ice">observation received · sim step {P.echo_sim_step}</span>
          <table className="mono mt-3 w-full text-[11.5px]">
            <thead className="text-left text-[9.5px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1 font-normal">joint</th><th className="font-normal">q</th><th className="font-normal">qd</th><th className="font-normal">target</th></tr></thead>
            <tbody>{P.joints.map((j, k) => (
              <tr key={j.name} className="border-b hair"><td className="py-1 text-ink">{j.name}</td><td className="text-ice">{fmt.rad(j.q)}</td><td className="text-mute">{fmt.rad(P.qd[k])}</td><td className="text-mute">{fmt.rad(j.target)}</td></tr>
            ))}</tbody>
          </table>
        </div>
        <div className="border border-lime/30 p-4">
          <span className="eyebrow text-lime">action generated · cycle {P.cycle}</span>
          <table className="mono mt-3 w-full text-[11.5px]">
            <thead className="text-left text-[9.5px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1 font-normal">joint</th><th className="font-normal">clamp(target)</th><th className="font-normal">action</th><th className="font-normal">bit-exact</th></tr></thead>
            <tbody>{P.joints.map((j) => (
              <tr key={j.name} className="border-b hair"><td className="py-1 text-ink">{j.name}</td><td className="text-mute">{fmt.rad(j.clamp_target)}</td><td className="text-lime">{fmt.rad(j.action)}</td>
                <td>{P.filter_rc === 0 ? <Check ok={j.action_eq_clamp} label={j.action_eq_clamp ? "=" : "≠"} /> : <span className="text-dim">held</span>}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </div>

      {/* every check */}
      <div>
        <span className="eyebrow">checks on this record</span>
        <ul className="mt-3 flex flex-col">
          {P.checks.map((c) => (
            <li key={c.key} className="grid grid-cols-[86px_200px_minmax(0,1fr)] items-baseline gap-4 border-b hair py-2.5 max-lg:grid-cols-[86px_minmax(0,1fr)]" data-check={c.key}>
              <Check ok={c.ok} />
              <span className="text-[13px] text-ink">{c.label}</span>
              <span className="max-lg:col-start-2">
                <span className={"block text-[12.5px] " + (c.ok ? "text-mute" : "text-red")}>{c.detail}</span>
                <span className="mono block text-[10px] text-dim">{c.rule}</span>
              </span>
            </li>
          ))}
        </ul>
        {!P.crosscheck_source && <p className="mono mt-2 text-[10.5px] text-dim">no simulator logs are available for this file, so the independent simulator comparison is not shown (not assumed to pass).</p>}
      </div>

      <div className="grid gap-8 lg:grid-cols-3">
        <div>
          <span className="eyebrow">episode {P.episode_verdict?.id ?? "—"} · saros.quality</span>
          {P.episode_verdict ? (
            <div className="mt-2 flex flex-col gap-1">
              <span className={"mono text-[15px] " + (P.episode_verdict.status === "ACCEPT" ? "text-lime" : "text-amber")}>{P.episode_verdict.status} · {P.episode_verdict.frames}/{P.episode_verdict.expected} frames</span>
              {P.episode_verdict.reasons.map((r) => <span key={r} className="mono text-[10.5px] text-mute">{r}</span>)}
            </div>
          ) : <p className="mono mt-2 text-[11px] text-dim">no episode report</p>}
        </div>
        <div>
          <span className="eyebrow">file gate · saros.quality</span>
          <div className="mt-2"><Check ok={P.file_gate.ok} /></div>
          {P.file_gate.errors.map((e) => <p key={e} className="mono text-[10.5px] text-red">{e}</p>)}
        </div>
        <div>
          <span className="eyebrow">file · verify_rec (Phase 2)</span>
          {P.verify_rec ? <KV rows={[["result", <Check key="v" ok={P.verify_rec.PASS} />], ["report", P.verify_rec.file]]} /> : <p className="mono mt-2 text-[11px] text-dim">no verify_rec report next to this file</p>}
          {P.crosscheck_source && <p className="mono mt-2 text-[10px] text-dim">simulator logs: {P.crosscheck_source.dir} ({P.crosscheck_source.note})</p>}
        </div>
      </div>
      <p className="mono text-[10.5px] leading-relaxed text-dim">{P.lag_note}</p>
    </div>
  );
}

function Cell({ k, v, c, title }: { k: string; v: React.ReactNode; c?: string; title?: string }) {
  return (
    <div className="flex flex-col gap-1" title={title}>
      <span className="eyebrow">{k}</span>
      <span className={"mono whitespace-nowrap text-[15px] " + (c ?? "text-ink")}>{v}</span>
    </div>
  );
}
