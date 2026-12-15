// 01 · Mission Control. The twin owns the viewport; the system state sits around it as instrument plates.
import { useMemo } from "react";
import { motion } from "motion/react";
import { API_BASE, useApi } from "../api";
import { useSys } from "../App";
import { Check, Field, fmt, Section, SourceTag, StateBlock } from "../components/ui";
import { Spark } from "../components/charts";
import { integrityOf, platformLabel, useLive, useMemoRuns, useRecSummary, useRuns } from "../hooks";
import { JOINTS, type RecSummary, type Status } from "../types";
import { LiveStatus, ReplayControls, useTwinSample } from "../twin/Transport";
import { PoseCaption, ViewBar } from "../twin/Stage";
import { replay, useReplay } from "../twin/replay";
import { useLiveFeed } from "../twin/live";
import { highlight, useHighlight } from "../twin/store";

interface Ev { t: string; level: string; kind: string; text: string; source: "LIVE" | "RECORDED" | "ERROR"; run?: string }

export function Plate({ title, src, of, children, className = "" }: { title: string; src?: "LIVE" | "RECORDED" | "OFFLINE" | "ERROR"; of?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={"plate pointer-events-auto relative p-4 " + className}>
      <header className="mb-3 flex items-center justify-between gap-3 border-b hair pb-2">
        <span className="eyebrow text-ink">{title}</span>
        {src && <SourceTag src={src} path={src === "RECORDED" ? of : undefined} className="min-w-0" />}
      </header>
      {children}
    </section>
  );
}

export default function Overview() {
  const { status, go, live: isLive } = useSys();
  const s = status.data;
  const liveT = useLive(s);
  const L = isLive && liveT.data?.source === "LIVE" ? liveT.data : null;
  const runsQ = useRuns();
  const { withRec } = useMemoRuns(runsQ.data?.runs);
  const R = useReplay();
  const recId = R.src?.kind === "rec" ? R.src.id : null;
  const subjRun = withRec.find((r) => (recId ? r.recordings.includes(recId) : r.id === R.src?.id)) ?? null;
  const rec = useRecSummary(recId ?? subjRun?.recordings[0]);
  const Rs = rec.data;
  const events = useApi<{ events: Ev[] }>("/events", { limit: 14 }, 5000);
  const recSum = Rs?.recorder_console?.summary;
  const prio = subjRun?.priority;
  const src = isLive ? "LIVE" : R.traj ? "RECORDED" : status.error ? "ERROR" : "OFFLINE";

  return (
    <>
      {/* the viewport: robot in the middle, plates on the sides, transport at the bottom */}
      <div className="pointer-events-none relative flex h-screen min-h-[680px] flex-col pt-[52px]">
        <div className="flex min-h-0 flex-1 gap-4 px-4 pt-4 lg:px-6">
          <aside className="flex w-[300px] shrink-0 flex-col gap-3 overflow-y-auto scroll-thin pb-2 xl:w-[330px]">
            <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }} className="pointer-events-auto">
              <span className="eyebrow">01 · mission control</span>
              <h1 className="display mt-1 text-[52px] leading-[0.92] tracking-tight xl:text-[60px]">Every cycle,<br /><em className="text-lime/90">accounted for.</em></h1>
              <p className="mt-3 max-w-[40ch] text-[12.5px] leading-relaxed text-mute">
                {status.error ? <span className="text-red">The monitoring adapter is unreachable: {status.error}</span>
                  : isLive ? <>A simulator is running. The arm follows its logged observation, polled ~10×/s.</>
                  : R.traj ? <>Nothing is running. The arm replays <span className="text-ice">recorded evidence</span> — the exact observation each control cycle used.</>
                  : <>Nothing is running and no recording is loaded.</>}
              </p>
            </motion.div>
            <Plate title="Link · host side" src={s ? (s.mode === "LIVE" ? "LIVE" : "OFFLINE") : "ERROR"}>
              <div className="grid grid-cols-2 gap-x-5 gap-y-3">
                <Field k="Adapter" v={status.error ? "UNREACHABLE" : "CONNECTED"} tone={status.error ? "bad" : "ok"} hint={API_BASE ? "dashboard backend at " + API_BASE : "dashboard backend on :8765"} />
                <Field k="QNX guest" v={s?.qemu.running ? "RUNNING" : "NOT RUNNING"} tone={s?.qemu.running ? "ok" : "mute"}
                  hint={s?.qemu.running ? `qemu-system-x86_64 pid ${s.qemu.pid}, ${s.qemu.accel}, cpu ${s.qemu.cpu}, ${s.qemu.smp} vCPU, ${s.qemu.mem}; boot complete: ${s.qemu.boot_complete}` : "no qemu-system-x86_64 process"} />
                <Field k="Simulator" v={s?.sim.running ? (s.sim.fresh ? "STREAMING" : "IDLE") : "NOT RUNNING"} tone={s?.sim.running ? (s.sim.fresh ? "ok" : "warn") : "mute"}
                  hint={s?.sim.running ? `sim_server pid ${s.sim.pid}, logs ${s.sim.out_prefix}, last write ${s.sim.logs_age_s?.toFixed(1)} s ago` : "no saros.sim_server process"} />
                <Field k="UDP :50000" v={s?.udp_50000_bound ? "BOUND" : "FREE"} tone={s?.udp_50000_bound ? "ok" : "mute"} hint="from /proc/net/udp" />
              </div>
            </Plate>
            <Plate title="Control loop" src={isLive ? "LIVE" : subjRun ? "RECORDED" : "OFFLINE"} of={subjRun?.name}>
              <div className="grid grid-cols-2 gap-x-5 gap-y-3">
                <Field k="Controller" v={isLive ? (s?.controller.kind ?? "LIVE") : subjRun ? platformLabel(subjRun.platform).split(" · ")[0] : "—"} tone={isLive ? "ok" : "ice"} hint={isLive ? s?.controller.evidence : platformLabel(subjRun?.platform)} />
                <Field k="Target" v="100" unit="Hz" hint="nominal control rate (10 ms period)" />
                <Field k={isLive ? "Measured · last 200" : "Measured · run mean"} v={isLive ? fmt.n(L?.recent?.hz, 3) : subjRun?.timing ? fmt.n(1000 / subjRun.timing.mean_ms, 3) : "—"} unit="Hz"
                  hint={isLive ? L?.recent?.clock : "1000 / mean period from the controller's exit summary (" + (subjRun?.timing?.clock ?? "") + ")"} tone={isLive ? "ok" : "ice"} />
                {isLive ? (
                  <Field k="Scheduling" v={s?.host_controller.length ? "SCHED_OTHER" : "not observable"} tone="mute"
                    hint={s?.host_controller.length ? `host process ${s.host_controller[0].kind} (no real-time priority)` : "QNX saros-ctrl reports its SCHED_FIFO 50 checks in its exit summary after the run"} />
                ) : (
                  <Field k="Scheduling" v={prio ? `FIFO ${prio.expected}` : subjRun?.platform === "linux_python" ? "SCHED_OTHER" : "—"} tone="ice"
                    hint={prio ? `SCHED_FIFO checked after every pulse: ${prio.checks_passed} checks passed, current ${prio.current_min}..${prio.current_max}` : "no priority checks in this run's summary"} />
                )}
              </div>
              {isLive && L?.recent && <div className="mt-3"><span className="eyebrow">loop period · last 200 cycles · ms</span><Spark values={L.recent.series} /></div>}
              {!isLive && subjRun?.timing && <p className="mono mt-3 text-[10px] text-dim">period {fmt.ms(subjRun.timing.min_ms)} … {fmt.ms(subjRun.timing.max_ms)} · {subjRun.timing.clock}</p>}
            </Plate>
          </aside>

          <div className="relative flex min-w-0 flex-1 flex-col justify-between">
            <div className="pointer-events-auto flex justify-center pt-1"><ViewBar /></div>
            <JointStrip />
          </div>

          <aside className="flex w-[290px] shrink-0 flex-col gap-3 overflow-y-auto scroll-thin pb-2 xl:w-[320px]">
            <Plate title="Subject">
              <label className="mono flex flex-col gap-1 text-[10px] text-mute">
                recorded run on the twin
                <select value={recId ?? ""} onChange={(e) => replay.load("rec", e.target.value, { play: true })} disabled={isLive}
                  className="w-full border hair bg-bg2 px-2 py-1 text-[11px] text-ink disabled:opacity-40" aria-label="recorded run">
                  {withRec.flatMap((r) => r.recordings.map((f) => <option key={f} value={f}>{r.phase} · {r.name}</option>))}
                </select>
              </label>
              {subjRun && <p className="mono mt-2 text-[10px] text-dim">{platformLabel(subjRun.platform)} · {fmt.time(subjRun.started)}</p>}
              {isLive && <p className="mono mt-2 text-[10px] text-amber">The arm is live. Recorder and integrity below are from this recorded file, not the live run (a recorder file is verified after it is written).</p>}
            </Plate>
            <Plate title="Recorder" src={Rs ? "RECORDED" : "OFFLINE"} of={subjRun?.name}>
              {rec.loading && !Rs ? <p className="mono text-[11px] text-mute">reading recorder file…</p> : (
                <div className="grid grid-cols-2 gap-x-5 gap-y-3">
                  <Field k="Process" v={s?.recorder.state === "LIVE" ? "LIVE" : Rs ? Rs.producer.split(" ")[0] : "—"} tone={s?.recorder.state === "LIVE" ? "ok" : "ice"} hint={s?.recorder.evidence} />
                  <Field k="Priority" v={recSum?.expected != null ? `FIFO ${recSum.expected}` : Rs?.producer.startsWith("py") ? "nice +10" : "—"} tone="ice"
                    hint={recSum?.checks != null ? `${recSum.checks} checks, ${recSum.mismatches} mismatches (saros-rec summary)` : "from the recorder's exit summary"} />
                  <Field k="Recorded" v={fmt.n(Rs?.records)} tone="ice" hint="records in the recorder file" />
                  <Field k="Dropped" v={fmt.n(Rs?.trailer.dropped_full)} tone={Rs && Number(Rs.trailer.dropped_full) > 0 ? "warn" : "ice"} hint="pushes refused because the ring was full (producer counter)" />
                  <Field k="CRC errors" v={fmt.n(Rs?.counts.crc_fail)} tone={Rs?.counts.crc_fail ? "bad" : "ice"} hint="records whose CRC-32 does not match their bytes" />
                  <Field k="Seq gaps" v={Rs ? `${Rs.counts.gap_events} · ${Rs.counts.missing}` : "—"} tone={Rs?.counts.missing ? "warn" : "ice"} hint="gap events · missing records, from producer sequence numbers" />
                </div>
              )}
            </Plate>
            <Plate title="Integrity" src={Rs ? "RECORDED" : "OFFLINE"} of={subjRun?.name}>
              <div className="grid grid-cols-2 gap-x-5 gap-y-3">
                <Field k="File gate" v={Rs ? (Rs.file_gate.ok ? "PASS" : "FAIL") : "—"} tone={Rs ? (Rs.file_gate.ok ? "ok" : "bad") : "mute"} hint={Rs?.file_gate.errors.join("; ") || "structure, trailer, whole-file CRC-32, producer_done, loss accounting"} />
                <Field k="Pairing" v={Rs ? (Rs.counts.pairing_fail ? `${Rs.counts.pairing_fail} FAIL` : "EXACT") : "—"} tone={Rs ? (Rs.counts.pairing_fail ? "bad" : "ok") : "mute"} hint="action == clamp(observation target), bit-exact, every record" />
                <Field k="verify_rec" v={Rs?.verify_rec ? (Rs.verify_rec.PASS ? "PASS" : "FAIL") : "n/a"} tone={Rs?.verify_rec ? (Rs.verify_rec.PASS ? "ok" : "bad") : "mute"} hint="Phase 2 independent check against the simulator's own logs" />
                <Field k="Verdict" v={Rs ? integrityOf(Rs).toUpperCase() : "—"} tone={!Rs ? "mute" : integrityOf(Rs) === "pass" ? "ok" : integrityOf(Rs) === "gaps" ? "warn" : "bad"} />
              </div>
              <button onClick={() => go("recorder", recId ? { rec: recId } : undefined)} className="eyebrow mt-3 hover:text-ink">open recorder →</button>
            </Plate>
          </aside>
        </div>

        <div className="pointer-events-auto mx-4 mb-4 mt-3 lg:mx-6">
          <div className="plate px-4 pb-3 pt-3">
            {isLive ? <LiveStatus /> : <ReplayControls liveAvailable={s?.mode === "LIVE"} />}
            <PoseCaption className="mt-2" />
          </div>
        </div>
      </div>

      <div className="relative bg-bg px-6 pb-16 pt-10 lg:px-10">
        <div className="mx-auto flex max-w-[1680px] flex-col gap-12">
          <Warnings s={s} rec={Rs} live={isLive} />
          <Section index="01.2" title="Ledger" kicker="runs, checks, transitions" right={<button className="eyebrow hover:text-ink" onClick={() => go("recorder")}>open recorder →</button>}>
            <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
              <div>
                <span className="eyebrow">recent integrity checks · recorded</span>
                <table className="mono mt-3 w-full text-[11.5px]">
                  <thead className="text-left text-mute"><tr className="border-b hair"><th className="py-1.5 font-normal">run</th><th className="font-normal">platform</th><th className="font-normal">verify_run</th><th className="font-normal">verify_rec</th></tr></thead>
                  <tbody>
                    {(runsQ.data?.runs ?? []).slice(0, 9).map((r) => (
                      <tr key={r.id} className="border-b hair hover:bg-bg2">
                        <td className="py-1.5 pr-3">{r.recordings?.length ? <button className="text-left hover:text-lime" onClick={() => { replay.load("rec", r.recordings[0], { play: true }); scrollTo({ top: 0, behavior: "smooth" }); }} title="show on the twin">{r.name}</button> : <span>{r.name}</span>}</td>
                        <td className="pr-3 text-mute">{platformLabel(r.platform)}</td>
                        <td><Check ok={r.verify_run?.PASS} /></td>
                        <td><Check ok={r.verify_rec?.PASS} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div>
                <span className="eyebrow">events</span>
                {events.error ? <StateBlock kind="error" title="events unavailable">{events.error}</StateBlock> : (
                  <ol className="mono mt-3 flex flex-col text-[11.5px]">
                    {(events.data?.events ?? []).map((e, i) => (
                      <li key={i} className="grid grid-cols-[132px_70px_1fr] gap-3 border-b hair py-1.5">
                        <span className="text-dim">{fmt.time(e.t).slice(5)}</span>
                        <span className={e.source === "LIVE" ? "text-lime" : e.source === "ERROR" ? "text-red" : "text-ice"}>{e.source}</span>
                        <span className={e.level === "error" ? "text-red" : e.level === "warn" ? "text-amber" : "text-ink"}>{e.text}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            </div>
          </Section>
          <p className="mono text-[10px] text-dim">data source of the twin: {src}</p>
        </div>
      </div>
    </>
  );
}

/** Compact real joint values under the robot (the sample, not the smoothed display pose). Hover highlights the link. */
function JointStrip() {
  const { live } = useSys();
  const F = useLiveFeed();
  const smp = useTwinSample();
  const hl = useHighlight();
  const q = live ? F.data?.state?.q : smp?.q;
  const a = live ? F.data?.cmd?.cmd : smp?.action;
  const rows = useMemo(() => JOINTS.map((j, i) => ({ j, q: q?.[i], a: a?.[i] })), [q, a]);
  return (
    <div className="pointer-events-auto mx-auto mb-1 grid w-full max-w-[760px] grid-cols-3 gap-px bg-line sm:grid-cols-6" aria-label="joint values">
      {rows.map((r) => (
        <div key={r.j} onMouseEnter={() => highlight.set(r.j)} onMouseLeave={() => highlight.set(null)}
          className={"flex flex-col gap-0.5 bg-bg/80 px-2.5 py-1.5 transition-colors " + (hl === r.j ? "bg-bg3" : "")}>
          <span className={"mono text-[9.5px] uppercase tracking-[0.1em] " + (hl === r.j ? "text-lime" : "text-mute")}>{r.j.replace("_", " ")}</span>
          <span className="mono text-[13px] text-ice">{fmt.rad(r.q)}</span>
          <span className="mono text-[9.5px] text-dim">act <span className="text-lime/90">{r.a != null ? fmt.rad(r.a) : "—"}</span></span>
        </div>
      ))}
    </div>
  );
}

function Warnings({ s, rec, live }: { s: Status | null; rec: RecSummary | null; live: boolean }) {
  const w: { lvl: "warn" | "bad" | "info"; t: string }[] = [];
  w.push({ lvl: "info", t: "QNX timing is QEMU TCG software emulation under WSL2 — not physical QNX hardware." });
  w.push({ lvl: "info", t: "The 3D arm is the MuJoCo Menagerie SO-101 (the model the simulator runs). Its pose comes only from logged or recorded joint values; between two real samples the display is interpolated and never runs ahead." });
  if (live && s?.qemu.running && s.recorder.state !== "LIVE") w.push({ lvl: "info", t: "A live QNX recorder writes inside the guest; its file is verifiable here only after download (qnx_serial get)." });
  if (rec && rec.counts.missing) w.push({ lvl: "warn", t: `${rec.counts.missing} records missing in ${rec.counts.gap_events} gap(s) — counted by the producer; the replay holds the arm through each gap instead of filling it.` });
  if (rec && (rec.counts.crc_fail || !rec.file_gate.ok)) w.push({ lvl: "bad", t: "Recording fails integrity: " + (rec.file_gate.errors.join("; ") || rec.counts.crc_fail + " CRC failures") });
  if (s && !s.qemu.running && !s.sim.running) w.push({ lvl: "info", t: "No QEMU guest and no simulator are running: the system is offline." });
  return (
    <div className="flex flex-col gap-1.5">
      <span className="eyebrow">notices</span>
      {w.map((x, i) => (
        <p key={i} className={"text-[12.5px] " + (x.lvl === "bad" ? "text-red" : x.lvl === "warn" ? "text-amber" : "text-mute")}>
          <span className="mono mr-2 text-dim">{String(i + 1).padStart(2, "0")}</span>{x.t}
        </p>
      ))}
    </div>
  );
}
