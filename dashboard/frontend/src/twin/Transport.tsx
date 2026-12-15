// Transport for the twin: LIVE status or REPLAY controls (play / pause / restart / step / speed / scrubber / seek).
// Every number shown is a real sample value from the trajectory or the live log, never the interpolated display pose.
import { useMemo, useRef, useState } from "react";
import { fmt } from "../components/ui";
import { liveOrigin, STALE_S, useLiveFeed } from "./live";
import { replay, useReplay, type Traj } from "./replay";
import { view } from "./store";

const SPEEDS = [0.25, 0.5, 1, 2, 5, 10];

export function useTwinSample() {
  const R = useReplay();
  const T = R.traj;
  return useMemo(() => {
    if (!T || !T.n) return null;
    const k = Math.min(R.k, T.n - 1);
    const c = (a: (number | null)[][] | null) => (a ? a.map((j) => j[k]) : null);
    return {
      k, n: T.n, kind: T.kind, id: T.id, t: T.t[k], step: T.step[k], cycle: T.cycle[k], episode: T.episode[k],
      q: c(T.q) as number[], qd: c(T.qd) as number[] | null, target: c(T.target) as number[], action: c(T.action),
      seq: T.seq?.[k], gap: T.gap?.[k], crc: T.crc?.[k], pair: T.pair?.[k], filterRc: T.filterRc?.[k],
    };
  }, [T, R.k]);
}

/** Scrubber on the recorded simulator-time axis: gaps keep their real duration; issues are marked. */
export function Scrubber({ T, k, compact = false }: { T: Traj; k: number; compact?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const t0 = T.t[0], t1 = T.t[T.n - 1] || t0 + 1, span = t1 - t0 || 1;
  const x = (t: number) => ((t - t0) / span) * 100;
  const marks = useMemo(() => {
    const gaps: { at: number; w: number; n: number }[] = [], bad: number[] = [], eps: number[] = [];
    for (let i = 1; i < T.n; i++) {
      if (T.gap && T.gap[i] > 0) gaps.push({ at: T.t[i - 1], w: T.t[i] - T.t[i - 1], n: T.gap[i] });
      if (T.episode[i] !== T.episode[i - 1]) eps.push(T.t[i]);
    }
    for (let i = 0; i < T.n; i++) if ((T.crc && !T.crc[i]) || (T.pair && !T.pair[i])) bad.push(T.t[i]);
    return { gaps, bad: bad.slice(0, 400), eps };
  }, [T]);
  const locate = (clientX: number) => {
    const r = ref.current!.getBoundingClientRect();
    const t = t0 + Math.max(0, Math.min(1, (clientX - r.left) / r.width)) * span;
    let lo = 0, hi = T.n - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T.t[m] <= t) lo = m; else hi = m; }
    return Math.abs(T.t[hi] - t) < Math.abs(T.t[lo] - t) ? hi : lo;
  };
  const drag = useRef(false);
  const hk = hover != null ? hover : null;
  return (
    <div className="relative select-none">
      <div ref={ref} role="slider" tabIndex={0} aria-label="replay position" aria-valuemin={0} aria-valuemax={T.n - 1} aria-valuenow={k}
        aria-valuetext={`sample ${k} of ${T.n - 1}, cycle ${T.cycle[k] ?? "none"}, sim step ${T.step[k]}`}
        className={"relative cursor-pointer touch-none " + (compact ? "h-6" : "h-9")}
        onPointerDown={(e) => { drag.current = true; (e.target as HTMLElement).setPointerCapture(e.pointerId); replay.pause(); replay.seekIndex(locate(e.clientX)); }}
        onPointerMove={(e) => { const i = locate(e.clientX); setHover(i); if (drag.current) replay.seekIndex(i); }}
        onPointerUp={() => { drag.current = false; }} onPointerLeave={() => setHover(null)}
        onKeyDown={(e) => {
          const d = e.shiftKey ? 100 : 1;
          if (e.key === "ArrowRight") { e.preventDefault(); replay.stepBy(d); }
          if (e.key === "ArrowLeft") { e.preventDefault(); replay.stepBy(-d); }
          if (e.key === "Home") { e.preventDefault(); replay.pause(); replay.seekIndex(0); }
          if (e.key === "End") { e.preventDefault(); replay.pause(); replay.seekIndex(T.n - 1); }
        }}>
        <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line2" />
        <div className="absolute left-0 top-1/2 h-[2px] -translate-y-1/2 bg-ice/80" style={{ width: x(T.t[k]) + "%" }} />
        {marks.eps.map((t, i) => <div key={"e" + i} className="absolute top-[22%] h-[56%] w-px bg-ink/25" style={{ left: x(t) + "%" }} title="episode boundary" />)}
        {marks.gaps.map((g, i) => (
          <div key={"g" + i} className="absolute top-[18%] h-[64%] bg-amber/35 outline outline-1 outline-amber/80" style={{ left: x(g.at) + "%", width: `max(2px, ${(g.w / span) * 100}%)` }}
            title={`${g.n} records missing (held, not interpolated)`} />
        ))}
        {marks.bad.map((t, i) => <div key={"b" + i} className="absolute top-[10%] h-[80%] w-[2px] bg-red" style={{ left: x(t) + "%" }} title="CRC or pairing failure" />)}
        <div className="pointer-events-none absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rotate-45 border border-ice bg-bg" style={{ left: x(T.t[k]) + "%" }} />
      </div>
      {hk != null && (
        <div className="mono pointer-events-none absolute -top-6 z-10 -translate-x-1/2 whitespace-nowrap bg-bg/95 px-1.5 py-0.5 text-[10px] text-ink outline outline-1 outline-line2"
          style={{ left: `clamp(60px, ${x(T.t[hk])}%, calc(100% - 60px))` }}>
          #{hk} · cycle {T.cycle[hk] ?? "—"} · step {T.step[hk]} · {(T.t[hk] - t0).toFixed(2)} s{T.gap?.[hk] ? ` · ${T.gap[hk]} missing before` : ""}
        </div>
      )}
    </div>
  );
}

function TBtn({ onClick, label, children, on, disabled }: { onClick: () => void; label: string; children: React.ReactNode; on?: boolean; disabled?: boolean }) {
  return (
    <button onClick={onClick} aria-label={label} title={label} disabled={disabled}
      className={"mono flex h-8 min-w-8 items-center justify-center border px-2 text-[11px] transition-colors disabled:opacity-30 " + (on ? "border-ice/70 text-ice" : "border-line2 text-ink hover:border-ink")}>
      {children}
    </button>
  );
}
const Ico = {
  play: <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden><path d="M2 1 L9 5 L2 9 Z" fill="currentColor" /></svg>,
  pause: <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden><path d="M2 1h2v8H2zM6 1h2v8H6z" fill="currentColor" /></svg>,
  restart: <svg width="11" height="11" viewBox="0 0 12 12" aria-hidden><path d="M2 2v3h3M2.4 5A4 4 0 1 1 2 7" fill="none" stroke="currentColor" strokeWidth="1.3" /></svg>,
  prev: <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden><path d="M2 1v8M9 1 L3.5 5 L9 9Z" fill="currentColor" stroke="currentColor" strokeWidth="0.8" /></svg>,
  next: <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden><path d="M8 1v8M1 1 L6.5 5 L1 9Z" fill="currentColor" stroke="currentColor" strokeWidth="0.8" /></svg>,
};

/** Replay controls. `full` adds speed choices and cycle / sim-step seek. */
export function ReplayControls({ full = false, liveAvailable = false }: { full?: boolean; liveAvailable?: boolean }) {
  const R = useReplay();
  const T = R.traj;
  const s = useTwinSample();
  const [seek, setSeek] = useState("");
  const [by, setBy] = useState<"cycle" | "step">("cycle");
  const [miss, setMiss] = useState(false);
  if (R.error) return <p className="mono text-[11px] text-red" role="alert">replay source could not be read: {R.error}</p>;
  if (!T) return <p className="mono text-[11px] text-mute">{R.loading ? "loading recorded trajectory…" : "no recorded trajectory selected"}</p>;
  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <TBtn onClick={replay.toggle} label={R.playing ? "pause" : R.ended ? "replay from start" : "play"} on={R.playing}>{R.playing ? Ico.pause : Ico.play}</TBtn>
        <TBtn onClick={replay.restart} label="restart">{Ico.restart}</TBtn>
        <TBtn onClick={() => replay.stepBy(-1)} label="previous sample">{Ico.prev}</TBtn>
        <TBtn onClick={() => replay.stepBy(1)} label="next sample">{Ico.next}</TBtn>
        <div className="mono ml-1 flex items-center text-[10.5px]" role="group" aria-label="playback speed">
          {(full ? SPEEDS : [0.5, 1, 2, 5]).map((v) => (
            <button key={v} onClick={() => replay.setSpeed(v)} aria-pressed={R.speed === v}
              className={"h-8 px-1.5 " + (R.speed === v ? "text-ice underline decoration-1 underline-offset-4" : "text-mute hover:text-ink")}>{v}×</button>
          ))}
        </div>
        <span className="mono ml-auto text-[10.5px] text-mute">
          {R.playing ? <span className="text-ice">PLAYING</span> : R.ended ? "END" : "PAUSED"} · 1× = recorded simulator time
        </span>
        {liveAvailable && <button onClick={() => view.set({ driver: "AUTO" })} className="mono h-8 border border-lime/60 px-2 text-[10.5px] text-lime hover:bg-lime/10">◉ RETURN TO LIVE</button>}
      </div>
      <Scrubber T={T} k={R.k} compact={!full} />
      <div className="mono flex flex-wrap items-baseline gap-x-5 gap-y-1 text-[10.5px] text-mute">
        <span>sample <span className="text-ink">{fmt.n(s?.k)}</span> / {fmt.n(T.n - 1)}</span>
        <span>cycle <span className="text-lime">{s?.cycle ?? "—"}</span></span>
        <span>sim step <span className="text-ice">{fmt.n(s?.step)}</span></span>
        <span>sim t <span className="text-ink">{s ? (s.t - T.t[0]).toFixed(2) : "—"}</span> s</span>
        <span>episode <span className="text-ink">{s?.episode ?? "—"}</span></span>
        {T.gap && <span>{s?.gap ? <span className="text-amber">{s.gap} records missing before this one</span> : "no gap before"}</span>}
        {full && (
          <form className="ml-auto flex items-center gap-1.5" onSubmit={(e) => {
            e.preventDefault(); replay.pause();
            const v = Number(seek); setMiss(!(by === "cycle" ? replay.seekCycle(v) : replay.seekStep(v)));
          }}>
            <select value={by} onChange={(e) => setBy(e.target.value as "cycle" | "step")} aria-label="seek by" className="h-7 border hair bg-bg2 px-1 text-[10.5px] text-ink">
              <option value="cycle">cycle</option><option value="step">sim step</option>
            </select>
            <input value={seek} onChange={(e) => { setSeek(e.target.value.replace(/\D/g, "")); setMiss(false); }} placeholder="go to…" aria-label={"go to " + by}
              className="h-7 w-20 border hair bg-bg2 px-1.5 text-[10.5px] text-ink placeholder:text-dim" />
            <button className="h-7 border border-line2 px-2 text-ink hover:border-ink">seek</button>
            {miss && <span className="text-amber">not in this trajectory</span>}
          </form>
        )}
      </div>
    </div>
  );
}

/** Live status: what is driving the arm and how fresh the data is. */
export function LiveStatus() {
  const F = useLiveFeed();
  const d = F.data;
  const o = liveOrigin(d);
  const age = d?.logs_age_s;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className={"mono flex items-center gap-1.5 text-[11px] tracking-[0.1em] " + (F.stale ? "text-amber" : "text-lime")}>
          <span className={"inline-block h-1.5 w-1.5 rounded-full " + (F.stale ? "bg-amber" : "breathe bg-lime")} />
          {F.stale ? "LIVE · STALE — HOLDING LAST SAMPLE" : "LIVE"}
        </span>
        <span className={"mono text-[10.5px] " + (o.qnx ? "text-lime" : "text-amber")}>{o.label}</span>
        <button onClick={() => view.set({ driver: "REPLAY" })} className="mono ml-auto h-7 border border-line2 px-2 text-[10.5px] text-ink hover:border-ink">switch to replay</button>
      </div>
      <div className="mono flex flex-wrap gap-x-5 gap-y-1 text-[10.5px] text-mute">
        <span>sim step <span className="text-ice">{fmt.n(d?.state?.sim_step)}</span></span>
        <span>cycle <span className="text-lime">{fmt.n(d?.cmd?.cycle)}</span></span>
        <span>echo <span className="text-ink">{fmt.n(d?.cmd?.echo_sim_step)}</span></span>
        <span>episode <span className="text-ink">{d?.state?.episode_id ?? "—"}</span></span>
        <span>log age <span className={age != null && age <= STALE_S ? "text-ink" : "text-amber"}>{age != null ? age.toFixed(2) + " s" : "—"}</span></span>
        <span title="sim steps observed per second across the last ~3 s of 10 Hz polls">observed <span className="text-ink">{F.rate != null ? F.rate.toFixed(1) : "—"}</span> steps/s</span>
        {F.error && <span className="text-red">poll failed: {F.error}</span>}
      </div>
      <p className="mono text-[10px] text-dim">pose = the simulator's logged observation q, polled at ~10 Hz from {d?.prefix ?? "—"}; motion between polls is display smoothing toward the latest real sample, never ahead of it.</p>
    </div>
  );
}
