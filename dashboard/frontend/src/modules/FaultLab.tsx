// 03 · Recorder › Fault lab. Controlled faults in ISOLATED copies (dashboard/var/faults/), checked by the real
// SAROS validators (saros.quality, saros.verify_rec). "Detected" is only ever what a validator reported.
import { useEffect, useState } from "react";
import { post, useApi } from "../api";
import { Btn, Check, Field, fmt, Section, SourceTag, StateBlock } from "../components/ui";

interface VQ { ok: boolean; error?: string; file_gate_ok?: boolean; file_gate_errors?: string[]; accepted?: number[]; rejected?: Record<string, string[]>; report?: string }
interface VR { ok: boolean; error?: string; PASS?: boolean; failed?: string[]; report?: string; rc?: number | null }
interface FR {
  key: string; label: string; what: string; expect: string; detected: boolean; detected_by: string[];
  meta: { cycle: number; sim_step: number; episode: number; seq: number; record_index: number; copy: string; source_run: string | null };
  quality: VQ; verify_rec: VR; affected_episode_status: string | null; affected_episode_reasons: string[] | null;
  inspect: { recording: string; i: number } | null;
}
interface FS {
  source: "GENERATED" | "OFFLINE"; running: boolean; read_only?: boolean; pregenerated?: boolean; progress: string | null; error: string | null; root: string; note_delay: string;
  scenarios: Record<string, { label: string; what: string; expect: string }>;
  last: { session: string; source: string; record_index: number; created: number; results: FR[];
    summary: { injected: number; detected: number; not_detected: number; validator_errors: number; affected_cycles: number[]; episodes_rejected: number[];
      control_pass: boolean; control_verify_rec: boolean | null; source_unchanged: boolean; source_sha256: string } } | null;
}

export default function FaultLab({ source, onInspect }: { source: string | null; onInspect: (rec: string, i: number) => void }) {
  const [poll, setPoll] = useState(false);
  const q = useApi<FS>("/faults", undefined, poll ? 1000 : undefined);
  const F = q.data;
  const [sel, setSel] = useState<string[] | null>(null);
  const [idx, setIdx] = useState("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (F) setPoll(F.running); }, [F]);
  useEffect(() => { if (F && !sel) setSel(Object.keys(F.scenarios)); }, [F, sel]);
  if (q.error && !F) return <StateBlock kind="error" title="fault lab unavailable">{q.error}</StateBlock>;
  if (!F || !sel) return <StateBlock kind="loading" title="reading fault-lab state" />;
  const run = () => {
    if (!source) return;
    setErr(null);
    post("/faults/run", { recording: source, record_index: idx ? Number(idx) : undefined, scenarios: sel })
      .then(() => { setPoll(true); q.reload(); }).catch((e: Error) => setErr(e.message));
  };
  const reset = () => { setErr(null); post("/faults/reset", {}).then(q.reload).catch((e: Error) => setErr(e.message)); };
  const L = F.last, s = L?.summary;
  const ro = !!F.read_only;
  return (
    <div className="flex flex-col gap-10" data-testid="fault-lab">
      <p className="mono border-l-2 border-amber pl-3 text-[11.5px] leading-relaxed text-mute" role="note">
        <span className="text-amber">ISOLATED TEST ENVIRONMENT.</span> Faults are written only into copies under <span className="text-ink">{F.root}/</span>. The source recording is read once and its
        SHA-256 is checked before and after. Nothing here touches the QNX controller, the recorder, the simulator or evidence/. Results are labelled GENERATED and never listed with real recordings.
      </p>

      <Section index="03.F" title="Scenarios" kicker="one fault per copy · the real validators decide">
        <div className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_300px]">
          <ul className="flex flex-col">
            {Object.entries(F.scenarios).map(([k, v]) => (
              <li key={k} className="border-b hair py-2.5">
                <label className="grid cursor-pointer grid-cols-[18px_minmax(0,1fr)] items-baseline gap-x-3 gap-y-0.5">
                  <input type="checkbox" checked={sel.includes(k)} onChange={(e) => setSel(e.target.checked ? [...sel, k] : sel.filter((x) => x !== k))}
                    className="accent-[var(--color-lime)]" aria-label={v.label} />
                  <span className="text-[13px] text-ink">{v.label}</span>
                  <span className="col-start-2 text-[12px] text-mute">{v.what}<span className="mono block text-[10px] text-dim">expected: {v.expect}</span></span>
                </label>
              </li>
            ))}
          </ul>
          <div className="flex flex-col gap-4">
            <div>
              <span className="eyebrow">source (selected recording)</span>
              <p className="mono mt-1 break-all text-[11px] text-ink">{source ?? "—"}</p>
            </div>
            <label className="mono flex flex-col gap-1 text-[10.5px] text-mute">
              record k to inject at (default: middle of the file)
              <input value={idx} onChange={(e) => setIdx(e.target.value.replace(/\D/g, ""))} placeholder="auto" aria-label="record index"
                className="w-28 border hair bg-bg2 px-2 py-1.5 text-[11px] text-ink placeholder:text-dim" />
            </label>
            <div className="flex flex-wrap gap-2">
              <Btn tone="lime" disabled={ro || F.running || !source || !sel.length} onClick={run}>{sel.length === Object.keys(F.scenarios).length ? "run all scenarios" : `run ${sel.length} scenario(s)`}</Btn>
              <Btn tone="red" disabled={ro || F.running || !L} onClick={reset}>reset lab</Btn>
            </div>
            {ro && <p className="mono text-[11px] leading-relaxed text-amber" role="note" data-testid="fault-readonly">Public read-only demo: new fault runs and reset are disabled.
              The results below were generated beforehand by this lab with the real validators (saros.quality, saros.verify_rec) on isolated copies of {L?.source ?? "a clean recording"}.</p>}
            {F.running && <p className="mono text-[11px] text-lime" role="status">running · {F.progress} …</p>}
            {(err || F.error) && <p className="mono text-[11px] text-red" role="alert">{err ?? F.error}</p>}
            <p className="text-[11.5px] leading-relaxed text-dim">{F.note_delay}</p>
          </div>
        </div>
      </Section>

      {!L ? <StateBlock kind="empty" title="no test run">Run the scenarios to create isolated copies and validate them. Reset removes every copy.</StateBlock> : (
        <Section index="03.G" title="Detection" kicker={`k = ${L.record_index} · ${new Date(L.created * 1000).toISOString().slice(0, 19)}Z`}
          right={<SourceTag src="GENERATED" path={L.session} />}>
          <div className="grid grid-cols-2 gap-x-8 gap-y-5 border-b hair pb-6 sm:grid-cols-3 xl:grid-cols-6" data-testid="fault-summary">
            <Field k="Injected" v={s!.injected} big />
            <Field k="Detected" v={s!.detected} big tone={s!.detected === s!.injected ? "ok" : "warn"} />
            <Field k="Not detected" v={s!.not_detected} big tone={s!.not_detected ? "bad" : "ok"} />
            <Field k="Affected cycles" v={s!.affected_cycles.join(", ") || "—"} hint="controller cycle of record k in the source" />
            <Field k="Episodes rejected" v={s!.episodes_rejected.join(", ") || "none"} tone={s!.episodes_rejected.length ? "warn" : undefined} hint="by saros.quality (Phase 3 default thresholds)" />
            <Field k="Control copy" v={s!.control_pass ? "PASS" : "FAIL"} tone={s!.control_pass ? "ok" : "bad"} hint="unmodified copy through the same pipeline: must pass (no false alarm)" />
          </div>
          <p className="mono mt-3 text-[10.5px] text-dim">source {L.source} · SHA-256 {s!.source_sha256.slice(0, 16)}… {s!.source_unchanged ? "unchanged after the run" : "CHANGED (!)"} · validator errors {s!.validator_errors}</p>
          <div className="mt-6">
            <table className="w-full table-fixed text-[12px]">
              <colgroup><col className="w-[27%]" /><col className="w-[33%]" /><col className="w-[22%]" /><col className="w-[18%]" /></colgroup>
              <thead className="mono text-left text-[9.5px] uppercase tracking-[0.1em] text-mute">
                <tr className="border-b hair"><th className="py-1.5 font-normal">scenario · where</th><th className="font-normal">saros.quality</th><th className="font-normal">saros.verify_rec</th><th className="font-normal">result</th></tr>
              </thead>
              <tbody>{L.results.map((r) => (
                <tr key={r.key} className="border-b hair align-top">
                  <td className="py-2.5 pr-4"><span className="text-ink">{r.label}</span><span className="block text-[11px] text-dim">{r.key === "control" ? "unmodified copy" : r.what}</span>
                    <span className="mono mt-1 block text-[10.5px] text-mute">cycle <span className="text-lime">{r.meta.cycle}</span> · step {r.meta.sim_step} · ep {r.meta.episode}</span></td>
                  <td className="break-words pr-4 [overflow-wrap:anywhere]">{!r.quality.ok ? <span className="mono text-[11px] text-red">validator error: {r.quality.error}</span> : <>
                    <span className="mono text-[11px]">file gate <Check ok={r.quality.file_gate_ok} /> · episode {r.meta.episode} <span className={r.affected_episode_status === "ACCEPT" ? "text-lime" : "text-amber"}>{r.affected_episode_status}</span></span>
                    {(r.quality.file_gate_errors ?? []).slice(0, 3).map((e) => <span key={e} className="mono block text-[10.5px] text-red">{e}</span>)}
                    {(r.affected_episode_reasons ?? []).filter((x) => !x.startsWith("file_integrity")).slice(0, 3).map((e) => <span key={e} className="mono block text-[10.5px] text-amber">{e}</span>)}
                  </>}</td>
                  <td className="pr-4 [overflow-wrap:anywhere]">{!r.verify_rec.ok ? <span className={"mono text-[11px] " + (r.verify_rec.rc != null ? "text-red" : "text-dim")}>{r.verify_rec.rc != null ? "validator error: " : "not run: "}{r.verify_rec.error}</span> : <>
                    <Check ok={r.verify_rec.PASS} />
                    {(r.verify_rec.failed ?? []).map((c) => <span key={c} className="mono block text-[10.5px] text-red">{c} failed</span>)}
                  </>}</td>
                  <td>{r.key === "control"
                    ? <span className={"mono text-[11px] " + (s!.control_pass ? "text-lime" : "text-red")}>{s!.control_pass ? "PASS · no false alarm" : "FALSE ALARM"}</span>
                    : r.detected ? <span className="mono text-[11px] text-lime">DETECTED<span className="block text-[10px] text-mute">by {r.detected_by.join(" + ")}</span></span>
                    : <span className="mono text-[11px] text-red">NOT DETECTED</span>}
                    {r.inspect && <button onClick={() => onInspect(r.inspect!.recording, r.inspect!.i)} className="eyebrow mt-2 block text-left text-ice hover:text-ink"
                      title="open this record of the test copy in the integrity proof viewer">inspect cycle →</button>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p className="mono mt-3 text-[10.5px] text-dim">Detected = the quality file gate failed or the affected episode was REJECTED, or verify_rec returned PASS = false. Reports: {fmt.n(L.results.length)} copies under {L.session}/.</p>
        </Section>
      )}
    </div>
  );
}
