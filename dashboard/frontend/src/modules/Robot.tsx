// 02 · Robot Lab. The twin dominates; joints, the replay transport and the sample's record sit around it.
import { useMemo, useState } from "react";
import { useReducedMotion } from "motion/react";
import { post, useApi } from "../api";
import { READ_ONLY_NOTE, useSys } from "../App";
import { Btn, Check, fmt, KV, Section, Seg, StateBlock } from "../components/ui";
import { Lines } from "../components/charts";
import { platformLabel, useMemoRuns, useRuns } from "../hooks";
import { JOINTS, type Job } from "../types";
import { Plate } from "./Overview";
import { LiveStatus, ReplayControls, useTwinSample } from "../twin/Transport";
import { PoseCaption, ViewBar } from "../twin/Stage";
import { replay, useReplay } from "../twin/replay";
import { useLiveFeed } from "../twin/live";
import { highlight, useHighlight } from "../twin/store";

// SO-101 actuator ctrlrange (host/saros/limits.py LO/HI = MJCF ctrlrange; the controller's clamp limits)
const LO = [-1.91986, -1.74533, -1.69, -1.65806, -2.74385, -0.17453];
const HI = [1.91986, 1.74533, 1.69, 1.65806, 2.84121, 1.74533];

export default function Robot() {
  const { status, live: isLive } = useSys();
  const s = status.data;
  const F = useLiveFeed();
  const R = useReplay();
  const smp = useTwinSample();
  const runs = useRuns();
  const { all, withRec } = useMemoRuns(runs.data?.runs);
  const [joint, setJoint] = useState(1);

  const v = isLive && F.data?.state
    ? { q: F.data.state.q, qd: F.data.state.qd, target: F.data.state.target, action: F.data.cmd?.cmd ?? null }
    : smp ? { q: smp.q, qd: smp.qd, target: smp.target, action: smp.action } : null;
  const srcKey = R.src ? R.src.kind + "|" + R.src.id : "";

  return (
    <>
      <div className="pointer-events-none relative flex h-screen min-h-[700px] flex-col pt-[52px]">
        <div className="flex min-h-0 flex-1 gap-4 px-4 pt-4 lg:px-6">
          <div className="flex min-w-0 flex-1 flex-col justify-between">
            <div className="pointer-events-auto flex flex-wrap items-start justify-between gap-4">
              <div>
                <span className="eyebrow">02 · robot lab · SO-101 in MuJoCo</span>
                <h1 className="display mt-1 text-[48px] leading-[0.95] tracking-tight xl:text-[56px]">The arm, <em className="text-ice/90">sample by sample.</em></h1>
              </div>
              <div className="plate flex flex-col gap-1.5 p-3">
                <span className="eyebrow">replay source</span>
                <select value={srcKey} disabled={isLive} aria-label="replay source"
                  onChange={(e) => { const [k, id] = e.target.value.split("|"); replay.load(k as "rec" | "run", id, { play: true }); }}
                  className="mono max-w-[360px] border hair bg-bg2 px-2 py-1 text-[11px] text-ink disabled:opacity-40">
                  <optgroup label="recorder files · pose = obs_q the controller used">
                    {withRec.flatMap((r) => r.recordings.map((f) => <option key={f} value={"rec|" + f}>{r.phase} · {r.name}</option>))}
                  </optgroup>
                  <optgroup label="simulator logs · pose = sim_state q per step">
                    {all.filter((r) => !r.error && !r.id.startsWith("dashboard/")).map((r) => <option key={r.id} value={"run|" + r.id}>{r.phase} · {r.name} · {platformLabel(r.platform)}</option>)}
                  </optgroup>
                </select>
                <span className="mono max-w-[360px] text-[10px] leading-snug text-dim">{R.traj?.note ?? (R.loading ? "loading…" : "")}</span>
              </div>
            </div>
            <div className="pointer-events-auto"><ViewBar /></div>
          </div>

          <aside className="flex w-[400px] shrink-0 flex-col gap-3 overflow-y-auto scroll-thin pb-2 xl:w-[460px]">
            <Plate title="Joints · q vs target vs action" src={isLive ? "LIVE" : v ? "RECORDED" : "OFFLINE"} of={R.src?.id}>
              {v ? <Joints {...v} selected={joint} onSelect={setJoint} />
                : <StateBlock kind={R.loading ? "loading" : "offline"} title={R.loading ? "reading trajectory" : "no joint state"}>No simulator is running and no recorded trajectory is loaded.</StateBlock>}
              <p className="mono mt-2 text-[10px] leading-snug text-dim">bar = ctrlrange · ◯ q (observation) · │ target (host-scripted) · ■ action (clamped command). Hover a joint to light its link.</p>
            </Plate>
            {!isLive && smp && <SampleRecord />}
          </aside>
        </div>
        <div className="pointer-events-auto mx-4 mb-4 mt-3 lg:mx-6">
          <div className="plate px-4 pb-3 pt-3">
            {isLive ? <LiveStatus /> : <ReplayControls full liveAvailable={s?.mode === "LIVE"} />}
            <PoseCaption className="mt-2" />
          </div>
        </div>
      </div>

      <div className="relative bg-bg px-6 pb-16 pt-10 lg:px-10">
        <div className="mx-auto flex max-w-[1680px] flex-col gap-12">
          {!isLive && R.traj && <History joint={joint} setJoint={setJoint} />}
          <LoopDiagram live={isLive} ctrl={isLive ? F.data?.controller?.kind ?? "controller" : platformLabel(withRec.find((r) => r.recordings.includes(R.src?.id ?? ""))?.platform ?? all.find((r) => r.id === R.src?.id)?.platform)} />
          <HostRun />
        </div>
      </div>
    </>
  );
}

function Joints({ q, qd, target, action, selected, onSelect }: { q: number[]; qd: number[] | null; target: number[]; action: (number | null)[] | null; selected: number; onSelect: (i: number) => void }) {
  const hl = useHighlight();
  return (
    <div className="flex flex-col">
      <div className="mono grid grid-cols-[96px_1fr_64px_64px_58px] gap-2 pb-1.5 text-[9.5px] uppercase tracking-[0.1em] text-mute">
        <span>joint</span><span>range</span><span className="text-right text-ice">q</span><span className="text-right text-lime">action</span><span className="text-right">qd</span>
      </div>
      {JOINTS.map((j, i) => {
        const span = HI[i] - LO[i], pos = (x: number) => `${((Math.max(LO[i], Math.min(HI[i], x)) - LO[i]) / span) * 100}%`;
        const near = Math.min(q[i] - LO[i], HI[i] - q[i]) < 0.03 * span;
        const a = action?.[i];
        const on = hl === j || selected === i;
        return (
          <button key={j} onClick={() => onSelect(i)} aria-pressed={selected === i} onMouseEnter={() => highlight.set(j)} onMouseLeave={() => highlight.set(null)}
            onFocus={() => highlight.set(j)} onBlur={() => highlight.set(null)}
            className={"mono grid grid-cols-[96px_1fr_64px_64px_58px] items-center gap-2 border-t hair py-2 text-left text-[11.5px] transition-colors " + (on ? "bg-bg3" : "hover:bg-bg2/60")}>
            <span className={hl === j ? "text-lime" : "text-ink"}>{j}</span>
            <span className="relative h-5" title={`ctrlrange ${LO[i]} .. ${HI[i]} rad · target ${fmt.rad(target[i])}`}>
              <span className="absolute inset-x-0 top-1/2 h-px bg-line2" />
              <span className="absolute left-0 top-1/2 h-2 w-px -translate-y-1/2 bg-mute" />
              <span className="absolute right-0 top-1/2 h-2 w-px -translate-y-1/2 bg-mute" />
              <span className="absolute top-1/2 h-1.5 w-px -translate-y-1/2 bg-line2" style={{ left: pos(0) }} />
              <span className="absolute top-1/2 h-3 w-px -translate-y-1/2 bg-ink/70" style={{ left: pos(target[i]) }} />
              {a != null && <span className="absolute top-[1px] h-1.5 w-1.5 -translate-x-1/2 bg-lime" style={{ left: pos(a) }} />}
              <span className={"absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border " + (near ? "border-amber bg-amber/30" : "border-ice bg-bg")} style={{ left: pos(q[i]) }} />
            </span>
            <span className="text-right text-ice">{fmt.rad(q[i])}</span>
            <span className="text-right text-lime">{a != null ? fmt.rad(a) : "—"}</span>
            <span className="text-right text-mute">{qd ? qd[i].toFixed(2) : "—"}</span>
          </button>
        );
      })}
    </div>
  );
}

/** The record (or log row) behind the pose being shown. */
function SampleRecord() {
  const s = useTwinSample()!;
  const { go } = useSys();
  const rec = s.kind === "rec";
  return (
    <Plate title={rec ? `Record #${s.k}` : `Sim step ${s.step}`} src="RECORDED" of={s.id}>
      {rec && <button onClick={() => { replay.pause(); go("recorder", { rec: s.id, view: "proof", i: String(s.k) }); }}
        className="eyebrow mb-2 text-lime hover:text-ink" title="every integrity check for this cycle">integrity proof for this cycle →</button>}
      <KV rows={rec ? [
        ["seq", s.seq ?? "—"], ["cycle", <span key="c" className="text-lime">{s.cycle}</span>],
        ["observation", <span key="o" className="text-ice">sim step {s.step} · lag {s.cycle != null ? s.cycle - s.step : "—"}</span>],
        ["CRC-32", <Check key="crc" ok={s.crc} label={s.crc ? "valid" : "INVALID"} />],
        ["pairing", <Check key="p" ok={s.pair} label={s.pair ? "action == clamp(target)" : "MISMATCH"} />],
        ["gap before", s.gap ? <span key="g" className="text-amber">{s.gap} records missing</span> : "none"],
        ["filter_rc", s.filterRc === 0 ? "0 · target accepted (clamped)" : s.filterRc != null ? s.filterRc + " · non-finite target rejected" : "—"],
        ["episode", s.episode],
      ] : [
        ["sim step", <span key="s" className="text-ice">{s.step}</span>],
        ["command cycle", s.cycle != null ? <span key="c" className="text-lime">{s.cycle} (applied after this step)</span> : "none applied from this step"],
        ["episode", s.episode], ["sim time", (s.t).toFixed(3) + " s"],
      ]} />
    </Plate>
  );
}

function History({ joint, setJoint }: { joint: number; setJoint: (i: number) => void }) {
  const R = useReplay();
  const T = R.traj!;
  const W = 500, BLK = 100;
  const k0 = Math.max(0, Math.floor((R.k - W / 2) / BLK) * BLK), k1 = Math.min(T.n, k0 + W + BLK);
  const data = useMemo(() => {
    const idx = Array.from({ length: k1 - k0 }, (_, i) => k0 + i);
    const x = idx.map((i) => T.step[i]);
    const num = (v: number | null | undefined) => (v == null ? NaN : v);
    return { x, q: idx.map((i) => T.q[joint][i]), target: idx.map((i) => T.target[joint][i]), action: T.action ? idx.map((i) => num(T.action![joint][i])) : null };
  }, [T, k0, k1, joint]);
  return (
    <Section index="02.2" title="Movement history" kicker={`${JOINTS[joint]} · samples ${k0}–${k1 - 1} around the replay position`}
      right={<Seg value={String(joint)} onChange={(v) => setJoint(Number(v))} options={JOINTS.map((j, i) => ({ v: String(i), label: j.replace("shoulder_", "sh.").replace("wrist_", "wr.").replace("_flex", "") }))} />}>
      <Lines x={data.x} xLabel="sim step" yLabel="rad"
        series={[{ id: "target", label: "target", color: "var(--color-mute)", values: data.target, dash: "3 3" },
                 ...(data.action ? [{ id: "action", label: "action", color: "var(--color-lime)", values: data.action }] : []),
                 { id: "q", label: "q", color: "var(--color-ice)", values: data.q, width: 1.6 }]}
        refs={[{ x: T.step[R.k], label: "now", color: "var(--color-lime)" }]} fmtY={(v) => v.toFixed(2)} />
      <p className="mono mt-2 text-[10.5px] text-dim">{T.note}</p>
    </Section>
  );
}

function LoopDiagram({ live, ctrl }: { live: boolean; ctrl: string }) {
  const reduce = useReducedMotion();
  const nodes = [
    { x: 40, label: "MuJoCo · host", sub: "SO-101, 5 ms step ×2" },
    { x: 300, label: "SRST · UDP", sub: "100 B state" },
    { x: 560, label: ctrl, sub: "clamp · 100 Hz" },
  ];
  return (
    <Section index="02.3" title="Data path" kicker="what moves the arm">
      <svg viewBox="0 0 700 150" className="w-full max-w-[980px]">
        <path id="lp-fwd" d="M 110 50 L 590 50" fill="none" stroke="var(--color-line2)" />
        <path id="lp-back" d="M 590 100 L 110 100" fill="none" stroke="var(--color-line2)" />
        {nodes.map((n) => (
          <g key={n.label}><text x={n.x + 30} y={40} className="mono" fontSize={10} fill="var(--color-ink)" textAnchor="middle">{n.label}</text>
            <text x={n.x + 30} y={124} className="mono" fontSize={9} fill="var(--color-mute)" textAnchor="middle">{n.sub}</text></g>
        ))}
        <text x={350} y={95} className="mono" fontSize={9.5} fill="var(--color-lime)" textAnchor="middle">SRCM · UDP · 64 B action (cycle, echo_sim_step, t_cycle_ns, cmd)</text>
        <text x={350} y={66} className="mono" fontSize={9.5} fill="var(--color-ice)" textAnchor="middle">state (sim_step, q, qd, target) {live ? "· streaming" : ""}</text>
        <text x={350} y={145} className="mono" fontSize={9.5} fill="var(--color-mute)" textAnchor="middle">lockstep: the simulator advances only on a valid action · the twin reads the simulator's logs, never the loop</text>
        {live && !reduce && [0, 1, 2].map((i) => (
          <g key={i}>
            <circle r={2.5} fill="var(--color-ice)"><animateMotion dur="1.2s" begin={`${i * 0.4}s`} repeatCount="indefinite"><mpath href="#lp-fwd" /></animateMotion></circle>
            <circle r={2.5} fill="var(--color-lime)"><animateMotion dur="1.2s" begin={`${i * 0.4 + 0.2}s`} repeatCount="indefinite"><mpath href="#lp-back" /></animateMotion></circle>
          </g>
        ))}
      </svg>
      {!live && <p className="mono text-[10px] text-dim">static: recorded run. Flow markers move only while a live simulator is streaming.</p>}
    </Section>
  );
}

function HostRun() {
  const { status, readOnly } = useSys();
  const jobs = useApi<{ jobs: Job[] }>("/jobs", undefined, 2000);
  const [dur, setDur] = useState("30");
  const [err, setErr] = useState<string | null>(null);
  const running = (jobs.data?.jobs ?? []).find((j) => j.kind === "host_run" && j.state === "running");
  const busy = !!status.data?.sim.running && !running;
  return (
    <Section index="02.4" title="Run control" kicker="only what the existing tools support">
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex flex-col gap-4">
          <p className="max-w-[62ch] text-[13px] leading-relaxed text-mute">
            Starts the existing host-only pair <span className="mono text-ink">saros.sim_server</span> + <span className="mono text-ink">saros.fake_ctrl</span> (test I1 of v0.1: MuJoCo with the
            Python stand-in controller and the same C filter). Output goes to <span className="mono text-ink">dashboard/var/live/</span>, never to evidence.
            It is <span className="text-ink">not</span> the QNX controller; QNX runs are started with the documented scripts (README §Build and run), and the twin follows them automatically.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <Seg value={dur} onChange={setDur} options={[{ v: "15", label: "15 s" }, { v: "30", label: "30 s" }, { v: "60", label: "60 s" }]} />
            <Btn tone="lime" disabled={readOnly || !!running || busy} onClick={() => { setErr(null); post("/jobs", { kind: "host_run", duration: Number(dur) }).then(jobs.reload).catch((e) => setErr(e.message)); }}
              title={busy ? "another simulator is already running" : ""}>Start host-only run</Btn>
            <Btn tone="red" disabled={!running} onClick={() => post("/jobs/stop-host-run", {}).then(jobs.reload).catch((e) => setErr(e.message))}>Stop</Btn>
            <Btn onClick={() => { status.reload(); jobs.reload(); }}>Refresh</Btn>
          </div>
          {readOnly && <p className="mono text-[11px] text-amber" role="note">{READ_ONLY_NOTE}</p>}
          {busy && <p className="mono text-[11px] text-amber">A simulator started outside the dashboard is running; it is monitored, not controlled.</p>}
          {err && <p className="mono text-[11px] text-red" role="alert">{err}</p>}
        </div>
        <div>
          <span className="eyebrow">dashboard-started runs</span>
          {(jobs.data?.jobs ?? []).filter((j) => j.kind === "host_run").length === 0 ? <p className="mono mt-3 text-[11px] text-dim">none in this session</p> : (
            <KV rows={(jobs.data?.jobs ?? []).filter((j) => j.kind === "host_run").map((j) => [j.id, <span key={j.id} className={j.state === "running" ? "text-lime" : "text-mute"}>{j.state} · {j.duration}s · {j.dir}</span>])} />
          )}
        </div>
      </div>
    </Section>
  );
}
