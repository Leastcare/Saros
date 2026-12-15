import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { fileUrl, post, useApi } from "../api";
import { Btn, Check, Explain, Field, fmt, KV, Section, Seg, SourceTag, StateBlock } from "../components/ui";
import type { DataSet, DataSetDetail, Episode, Job } from "../types";
import { READ_ONLY_NOTE, useSys } from "../App";

export default function Dataset() {
  const list = useApi<{ sets: DataSet[] }>("/datasets", undefined, 10000);
  const [id, setId] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [kind, setKind] = useState<"all" | "export" | "quality">("all");
  // default: the first successful export (the corrupt-input export is one click away, not the landing view)
  useEffect(() => { if (!id && list.data?.sets.length) setId((list.data.sets.find((s) => s.status === "EXPORTED") ?? list.data.sets[0]).id); }, [list.data, id]);
  const det = useApi<DataSetDetail>(id ? "/datasets/detail" : null, id ? { id } : undefined);
  const [ep, setEp] = useState<number | null>(null);
  useEffect(() => setEp(null), [id]);
  const sets = (list.data?.sets ?? []).filter((s) => (kind === "all" || s.kind === kind) && (!q || s.id.toLowerCase().includes(q.toLowerCase())));
  const D = det.data;
  return (
    <div className="flex flex-col gap-12">
      <header className="grid gap-6 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <span className="eyebrow">04 · saros.quality · saros.export_lerobot · saros.validate_lerobot</span>
          <h1 className="display mt-2 text-[56px] leading-none">Dataset &amp; quality</h1>
        </div>
        {D && <SourceTag src={D.source} path={D.id} />}
      </header>

      <div className="grid gap-10 xl:grid-cols-[300px_minmax(0,1fr)]">
        <aside className="flex flex-col gap-3">
          <Seg value={kind} onChange={setKind} options={[{ v: "all", label: "all" }, { v: "export", label: "exports" }, { v: "quality", label: "quality" }]} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="search runs…" aria-label="search datasets" className="mono border hair bg-bg2 px-2 py-1.5 text-[11.5px] placeholder:text-dim" />
          <ul className="scroll-thin max-h-[620px] overflow-auto border-t hair">
            {list.error && <StateBlock kind="error" title="cannot list datasets">{list.error}</StateBlock>}
            {sets.map((s) => (
              <li key={s.id}>
                <button onClick={() => setId(s.id)} aria-current={s.id === id}
                  className={"mono grid w-full grid-cols-[8px_1fr] gap-2 border-b hair px-1 py-2 text-left text-[11px] " + (s.id === id ? "bg-bg2 text-ink" : "text-mute hover:text-ink")}>
                  <span className={"mt-1 h-1.5 w-1.5 " + (s.file_gate_ok === false ? "bg-red" : s.rejected ? "bg-amber" : "bg-lime")} />
                  <span className="min-w-0"><span className="block truncate">{s.kind === "export" ? "EXPORT" : "QUALITY"} · {s.name}</span>
                    <span className="text-dim">{s.phase} · {s.accepted} accepted · {s.rejected} rejected{s.status === "RECORDING_REJECTED" ? " · recording rejected" : ""}</span></span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <div className="flex min-w-0 flex-col gap-10">
          {det.error ? <StateBlock kind="error" title="dataset could not be read">{det.error}</StateBlock> : !D ? <StateBlock kind="loading" title="reading dataset" /> : (
            <>
              <Head D={D} />
              <Episodes eps={D.episodes} sel={ep} onSel={setEp} />
              {ep != null && <EpisodeDetail id={D.id} ep={ep} />}
              {D.kind === "export" && <Schema D={D} />}
              <Files D={D} />
            </>
          )}
          <Jobs />
        </div>
      </div>
    </div>
  );
}

function Head({ D }: { D: DataSetDetail }) {
  const m = D.manifest, acc = D.info.accepted, rej = D.info.rejected, gate = m ? m.file_gate_ok : D.summary?.file_gate.ok;
  return (
    <div className="grid grid-cols-2 gap-x-8 gap-y-5 border-b hair pb-6 sm:grid-cols-3 lg:grid-cols-6">
      <Field k="Status" v={m?.status ?? "QUALITY REPORTS"} tone={m?.status === "EXPORTED" ? "ok" : m?.status === "RECORDING_REJECTED" ? "bad" : "ice"} />
      <Field k="File gate" v={gate ? "PASS" : "FAIL"} tone={gate ? "ok" : "bad"} hint={(m?.file_gate_errors ?? D.summary?.file_gate.errors ?? []).join("; ") || "structure, trailer, CRC, completion, accounting"} />
      <Field k="LeRobot" v={m?.lerobot_version ?? "—"} hint="written with LeRobot's own writer API" />
      <Field k="Format" v={acc?.codebase_version ?? rej?.codebase_version ?? "—"} hint="LeRobot dataset codebase version (info.json)" />
      <Field k="Episodes" v={`${acc?.total_episodes ?? 0} + ${rej?.total_episodes ?? 0}`} hint="accepted + rejected datasets" />
      <Field k="Frames" v={`${fmt.n(acc?.total_frames ?? 0)} + ${fmt.n(rej?.total_frames ?? 0)}`} hint="one frame = one recorded control cycle" />
      {(["accepted", "rejected"] as const).map((w) => D.validation[w] && (
        <div key={w} className="col-span-2 flex items-center gap-3 sm:col-span-3">
          <span className="eyebrow">validation · {w}</span>
          <Check ok={D.validation[w]!.PASS} />
          <span className="mono flex flex-wrap gap-2 text-[10.5px] text-mute">{Object.entries(D.validation[w]!.checks).map(([k, v]) => <span key={k} className={v.ok ? "text-mute" : "text-red"}>{k.split("_")[0]} {v.ok ? "✓" : "✗"}</span>)}</span>
        </div>
      ))}
      {m?.source_file && <div className="col-span-full mono text-[10.5px] text-dim">source {m.source_file.replace(/^.*\/saros\//, "")} · sha256 {m.source_file_sha256?.slice(0, 16)}…</div>}
    </div>
  );
}

function Episodes({ eps, sel, onSel }: { eps: Episode[]; sel: number | null; onSel: (e: number) => void }) {
  const tot = eps.reduce((a, e) => a + Math.max(e.expected, e.frames), 0) || 1;
  return (
    <Section index="04.1" title="Episodes" kicker="width = expected frames · click for the decision">
      <div className="flex h-20 w-full gap-1">
        {eps.map((e) => {
          const ok = e.status === "ACCEPT", w = (Math.max(e.expected, e.frames) / tot) * 100;
          return (
            <motion.button key={e.sim_episode_id} onClick={() => onSel(e.sim_episode_id)} aria-pressed={sel === e.sim_episode_id}
              initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ delay: 0.05 * e.sim_episode_id }} style={{ width: w + "%", transformOrigin: "bottom" }}
              title={`EP ${e.sim_episode_id} · ${e.status} · ${e.frames}/${e.expected}`}
              className={"relative flex min-w-[34px] flex-col justify-end overflow-hidden border-t-2 px-2 pb-1 text-left " + (ok ? "border-lime bg-lime/[0.06]" : "border-amber bg-amber/[0.06]") + (sel === e.sim_episode_id ? " ring-1 ring-ink" : "")}>
              {e.missing > 0 && <span className="absolute inset-y-0 bg-amber/25" style={{ right: 0, width: (e.missing / e.expected) * 100 + "%" }} title={e.missing + " missing"} />}
              <span className="mono relative whitespace-nowrap text-[10.5px] text-ink">EP {e.sim_episode_id}</span>
              {w > 7 && <span className={"mono relative whitespace-nowrap text-[10px] " + (ok ? "text-lime" : "text-amber")}>{e.status} · {e.frames}/{e.expected}</span>}
            </motion.button>
          );
        })}
      </div>
      <div className="scroll-thin mt-6 overflow-x-auto">
      <table className="mono w-full min-w-[900px] text-[11.5px] [&_td]:pr-3 [&_th]:whitespace-nowrap [&_th]:pr-3">
        <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair">
          <th className="py-1.5 font-normal">ep</th><th className="font-normal">status</th><th className="font-normal">frames</th><th className="font-normal">missing</th><th className="font-normal">crc</th>
          <th className="font-normal">pairing</th><th className="font-normal">non-finite</th><th className="font-normal">limits</th><th className="font-normal">timestamps</th><th className="font-normal">complete</th><th className="font-normal">LeRobot</th><th className="font-normal">reasons</th></tr></thead>
        <tbody>{eps.map((e) => (
          <tr key={e.sim_episode_id} onClick={() => onSel(e.sim_episode_id)} className={"cursor-pointer border-b hair " + (sel === e.sim_episode_id ? "bg-bg3" : "hover:bg-bg2")}>
            <td className="py-1.5">{e.sim_episode_id}</td><td className={e.status === "ACCEPT" ? "text-lime" : "text-amber"}>{e.status}</td>
            <td>{e.frames}/{e.expected}</td><td className={e.missing ? "text-amber" : "text-mute"}>{e.missing}</td><td className={e.bad_crc ? "text-red" : "text-mute"}>{e.bad_crc}</td>
            <td className={e.pairing_errors ? "text-red" : "text-mute"}>{e.pairing_errors}</td><td className={e.nonfinite ? "text-red" : "text-mute"}>{e.nonfinite}</td>
            <td className={e.action_limit ? "text-red" : "text-mute"}>{e.action_limit}</td><td className={e.ts_order ? "text-red" : "text-mute"}>{e.ts_order ? e.ts_order + " order" : "ok"}</td>
            <td><Check ok={e.complete} label={e.complete ? "yes" : "no"} /></td>
            <td className="text-mute">{e.export ? `${e.export.dataset} #${e.export.episode_index}` : "—"}</td>
            <td className="max-w-[320px] truncate text-amber" title={e.reasons.join("; ")}>{e.reasons.join("; ") || <span className="text-dim">—</span>}</td>
          </tr>))}</tbody>
      </table>
      </div>
    </Section>
  );
}

function EpisodeDetail({ id, ep }: { id: string; ep: number }) {
  const d = useApi<{ status: string; reasons: string[]; metrics: Record<string, Record<string, unknown>>; thresholds: Record<string, unknown>; metadata: Record<string, unknown>; file: string; source_file_sha256: string }>("/datasets/episode", { id, ep });
  const E = d.data;
  if (d.error) return <StateBlock kind="error" title="episode report unavailable">{d.error}</StateBlock>;
  if (!E) return <StateBlock kind="loading" title="reading episode report" />;
  const m = E.metrics as any, T = E.thresholds as any;
  const rows: [string, string, unknown, unknown, boolean][] = [
    ["missing records", "max_missing_records", m.missing.missing_records, T.max_missing_records, m.missing.missing_records <= T.max_missing_records],
    ["missing fraction", "max_missing_fraction", m.missing.missing_fraction.toFixed(6), T.max_missing_fraction, m.missing.missing_fraction <= T.max_missing_fraction],
    ["bad CRC records", "max_bad_crc_records", m.integrity.bad_crc_records, T.max_bad_crc_records, m.integrity.bad_crc_records <= T.max_bad_crc_records],
    ["pairing errors", "max_pairing_errors", m.pairing.errors, T.max_pairing_errors, m.pairing.errors <= T.max_pairing_errors],
    ["non-finite values", "max_nonfinite_values", m.non_finite.total, T.max_nonfinite_values, m.non_finite.total <= T.max_nonfinite_values],
    ["action limit violations", "max_action_limit_violations", m.joint_limits.action_violations, T.max_action_limit_violations, m.joint_limits.action_violations <= T.max_action_limit_violations],
    ["obs q limit violations", "max_obs_q_limit_violations", m.joint_limits.obs_q_violations, T.max_obs_q_limit_violations, m.joint_limits.obs_q_violations <= T.max_obs_q_limit_violations],
    ["timestamp order errors", "max_timestamp_order_errors", m.timestamps.order_errors, T.max_timestamp_order_errors, m.timestamps.order_errors <= T.max_timestamp_order_errors],
    ["period outliers > 1.5×", "max_period_outliers", m.timestamps.period_outliers_gt_1_5x, T.max_period_outliers ?? "report only", T.max_period_outliers == null || m.timestamps.period_outliers_gt_1_5x <= T.max_period_outliers],
    ["complete episode", "require_complete_episode", m.completeness.complete ? "yes" : "no", T.require_complete_episode ? "required" : "optional", !T.require_complete_episode || m.completeness.complete],
    ["file gate", "(all episodes)", m.integrity.file_gate_ok ? "pass" : "fail", "pass", m.integrity.file_gate_ok],
  ];
  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="grid gap-8 border-t hair pt-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
      <div>
        <div className="flex items-baseline gap-4"><span className="display text-[34px]">Episode {ep}</span>
          <span className={"mono text-[12px] " + (E.status === "ACCEPT" ? "text-lime" : "text-amber")}>{E.status}</span></div>
        <p className="mt-2 text-[13px] text-mute">{E.reasons.length ? "Rejected because: " + E.reasons.join("; ") : "Every metric is within its threshold."}</p>
        <table className="mono mt-4 w-full text-[11.5px]">
          <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1.5 font-normal">metric</th><th className="font-normal">value</th><th className="font-normal">limit</th><th className="font-normal" /></tr></thead>
          <tbody>{rows.map(([k, key, v, t, ok]) => (
            <tr key={k} className="border-b hair" title={key}><td className="py-1.5 text-ink">{k}</td><td>{String(v)}</td><td className="text-mute">≤ {String(t)}</td><td><Check ok={ok} /></td></tr>
          ))}</tbody>
        </table>
      </div>
      <div className="flex flex-col gap-4">
        <KV rows={[
          ["frames", `${m.frames.recorded} recorded / ${m.frames.expected} expected`], ["sim steps", `${m.frames.sim_step_first} → ${m.frames.sim_step_last}`],
          ["cycles", `${m.frames.cycle_first} → ${m.frames.cycle_last}`], ["gap events", m.missing.gap_events],
          ["pairing detail", `clamp ${m.pairing.action_ne_clamped_target} · time ${m.pairing.obs_time_vs_echo} · flags ${m.pairing.flags_vs_echo} · echo↓ ${m.pairing.echo_decreasing}`],
          ["echo reused", m.pairing.info_echo_reused_frames + " frames (late state, still exactly paired)"],
          ["period [guest clock]", `${fmt.ms(m.timestamps.period_ms_min)} … ${fmt.ms(m.timestamps.period_ms_max)} (mean ${fmt.ms(m.timestamps.period_ms_mean, 4)})`],
          ["timestamp source", m.timestamps.source], ["external check", (E.metadata as any).external_verification ? `verify_rec ${(E.metadata as any).external_verification.PASS ? "PASS" : "FAIL"} (metadata)` : "—"],
          ["report", <a key="f" href={fileUrl(E.file)} className="text-ice hover:underline">{E.file}</a>],
        ]} />
        <Explain>Thresholds are configurable (JSON) and every metric is computed from the recording itself; the metadata used (SO-101 ctrlrange, 1460-step episodes, 10 ms period) is named in the report. A rejected episode is kept, never deleted.</Explain>
      </div>
    </motion.div>
  );
}

function Schema({ D }: { D: DataSetDetail }) {
  const info = D.info.accepted ?? D.info.rejected, units = D.manifest?.feature_units ?? {};
  if (!info) return <StateBlock kind="empty" title="no LeRobot dataset in this export">The recording failed the file gate, so no dataset was written; only quality reports exist.</StateBlock>;
  return (
    <Section index="04.2" title="Schema" kicker={`LeRobot ${D.manifest?.lerobot_version} · ${info.codebase_version} · ${info.fps} fps · ${info.robot_type}`}>
      <table className="mono w-full text-[11.5px]">
        <thead className="text-left text-[10px] uppercase tracking-[0.1em] text-mute"><tr className="border-b hair"><th className="py-1.5 font-normal">feature</th><th className="font-normal">dtype</th><th className="font-normal">shape</th><th className="font-normal">names</th><th className="font-normal">unit / meaning</th></tr></thead>
        <tbody>{Object.entries(info.features).map(([k, f]) => (
          <tr key={k} className="border-b hair"><td className={"py-1.5 " + (k.startsWith("saros.") ? "text-ice" : "text-ink")}>{k}</td><td className="text-mute">{f.dtype}</td><td className="text-mute">[{f.shape.join(",")}]</td>
            <td className="max-w-[260px] truncate text-mute" title={f.names?.join(", ")}>{f.names ? f.names.join(", ") : "—"}</td><td className="text-mute">{units[k] ?? (k in { frame_index: 1, episode_index: 1, index: 1, task_index: 1 } ? "LeRobot index" : "—")}</td></tr>
        ))}</tbody>
      </table>
      <p className="mono mt-3 text-[10.5px] text-dim">task: {D.manifest?.task}. Compatibility verified for lerobot 0.7.1 loading from a local directory only.</p>
    </Section>
  );
}

function Files({ D }: { D: DataSetDetail }) {
  return (
    <Section index="04.3" title="Files" kicker={`${D.files.length} files · read-only download`}>
      <ul className="mono grid gap-x-8 text-[11px] md:grid-cols-2">
        {D.files.map((f) => (
          <li key={f.path} className="flex justify-between gap-3 border-b hair py-1"><a className="truncate text-mute hover:text-ice" href={fileUrl(f.path)} title={f.path}>{f.path.split("/").slice(-3).join("/")}</a><span className="text-dim">{fmt.bytes(f.bytes)}</span></li>
        ))}
      </ul>
    </Section>
  );
}

function Jobs() {
  const { readOnly } = useSys();
  const recs = useApi<{ recordings: { id: string; records: number }[] }>("/recordings");
  const jobs = useApi<{ jobs: Job[] }>("/jobs", undefined, 2000);
  const [rec, setRec] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const running = (jobs.data?.jobs ?? []).some((j) => j.state === "running" || j.state === "queued");
  const run = (kind: "quality" | "export") => { setErr(null); post("/jobs", { kind, recording: rec }).then(jobs.reload).catch((e) => setErr(e.message)); };
  return (
    <Section index="04.4" title="Operations" kicker="existing CLIs · output to dashboard/var/ only">
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex flex-col gap-3">
          <select value={rec} onChange={(e) => setRec(e.target.value)} className="mono border hair bg-bg2 px-2 py-1.5 text-[11.5px]" aria-label="recording for operation">
            <option value="">choose a recording…</option>
            {(recs.data?.recordings ?? []).map((r) => <option key={r.id} value={r.id}>{r.id}</option>)}
          </select>
          <div className="flex flex-wrap gap-3">
            <Btn disabled={readOnly || !rec || running} onClick={() => run("quality")} title="python -m saros.quality">Run quality analysis</Btn>
            <Btn tone="lime" disabled={readOnly || !rec || running} onClick={() => run("export")} title="saros.export_lerobot + saros.validate_lerobot (LeRobot venv)">Export + validate (LeRobot)</Btn>
          </div>
          <p className="text-[12px] leading-relaxed text-mute">Calls <span className="mono text-ink">saros.quality</span>, or <span className="mono text-ink">saros.export_lerobot</span> followed by <span className="mono text-ink">saros.validate_lerobot</span>
            (LeRobot 0.7.1 venv). Inputs are read only; results appear in the list above as GENERATED (export ≈ 30–60 s).</p>
          {readOnly && <p className="mono text-[11px] text-amber" role="note">{READ_ONLY_NOTE}</p>}
          {err && <p className="mono text-[11px] text-red" role="alert">{err}</p>}
        </div>
        <div>
          <span className="eyebrow">jobs this session</span>
          {(jobs.data?.jobs ?? []).filter((j) => j.kind !== "host_run").length === 0 ? <p className="mono mt-3 text-[11px] text-dim">none</p> : (
            <ul className="mono mt-3 flex flex-col gap-2 text-[11px]">
              {(jobs.data?.jobs ?? []).filter((j) => j.kind !== "host_run").map((j) => (
                <li key={j.id} className="border-b hair pb-2">
                  <span className={j.state === "done" ? "text-lime" : j.state === "failed" ? "text-red" : "text-amber"}>{j.state.toUpperCase()}</span> · {j.kind} · {j.id}
                  <div className="text-dim">{j.recording} → {j.dir}{j.step && j.state === "running" ? " · " + j.step : ""}</div>
                  {j.steps && <div className="text-dim">{j.steps.map((s) => `${s.name}:${s.skipped ? "skipped" : s.rc}`).join(" · ")}</div>}
                  <a className="text-ice hover:underline" href={fileUrl(j.dir + "/job.log")}>job.log</a>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Section>
  );
}
