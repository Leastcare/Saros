// Replay engine: plays a RECORDED trajectory into the pose store on the simulator's own clock.
// Sources: a recorder file (pose = obs_q of each record, with action / CRC / gap / pairing) or a run's simulator logs
// (pose = sim_state q per sim step, with the command the simulator applied). Time base = recorded simulator time, so 1x
// is the recorded rate (10 ms per control cycle). Between two consecutive real samples the display is linear; across
// missing records (gap_before > 0) it holds the last real sample until the next one: missing data is never bridged.
import { useSyncExternalStore } from "react";
import { get } from "../api";
import { pose } from "./store";

export type SrcKind = "rec" | "run";
export interface Traj {
  kind: SrcKind; id: string; n: number; note: string;
  t: Float64Array;                       // seconds, recorded simulator time
  step: number[];                        // sim step of the observation shown
  cycle: (number | null)[];              // controller cycle (rec: the record's cycle; run: the command computed from that step)
  q: number[][]; target: number[][]; action: (number | null)[][] | null; qd: number[][] | null;
  episode: number[];
  seq?: number[]; gap?: number[]; crc?: boolean[]; pair?: boolean[]; filterRc?: number[];
  capacity?: number;
}

interface RecT { n: number; seq: number[]; cycle: number[]; echo_sim_step: number[]; obs_sim_time_ns: number[]; episode_id: number[]; q: number[][]; qd: number[][]; target: number[][]; action: number[][]; crc_ok: boolean[]; gap_before: number[]; pair_ok: boolean[]; filter_rc: number[]; capacity: number; note: string }
interface RunT { n: number; sim_step: number[]; sim_time_ns: number[]; episode_id: number[]; q: number[][]; qd: number[][]; target: number[][]; cmd: (number | null)[][]; cycle: (number | null)[]; note: string }

function timeBase(ns: number[]): Float64Array {
  const t = new Float64Array(ns.length);
  let ok = true;
  for (let i = 0; i < ns.length; i++) { t[i] = ns[i] / 1e9; if (i && t[i] < t[i - 1]) ok = false; }
  if (!ok) for (let i = 0; i < ns.length; i++) t[i] = i * 0.01; // non-monotonic clock: fall back to sample index at 100 Hz
  return t;
}

async function fetchTraj(kind: SrcKind, id: string): Promise<Traj> {
  if (kind === "rec") {
    const d = await get<RecT>("/recordings/trajectory", { id });
    return { kind, id, n: d.n, note: d.note, t: timeBase(d.obs_sim_time_ns), step: d.echo_sim_step, cycle: d.cycle, q: d.q, qd: d.qd, target: d.target,
      action: d.action, episode: d.episode_id, seq: d.seq, gap: d.gap_before, crc: d.crc_ok, pair: d.pair_ok, filterRc: d.filter_rc, capacity: d.capacity };
  }
  const d = await get<RunT>("/runs/trajectory", { id });
  return { kind, id, n: d.n, note: d.note, t: timeBase(d.sim_time_ns), step: d.sim_step, cycle: d.cycle, q: d.q, qd: d.qd, target: d.target,
    action: d.cmd, episode: d.episode_id };
}

export interface ReplayState {
  src: { kind: SrcKind; id: string } | null;
  traj: Traj | null; loading: boolean; error: string | null;
  playing: boolean; speed: number; k: number; frac: number; t: number; ended: boolean;
}
let S: ReplayState = { src: null, traj: null, loading: false, error: null, playing: false, speed: 1, k: 0, frac: 0, t: 0, ended: false };
const subs = new Set<() => void>();
let lastUi = 0;
const emit = (force = false) => {
  const now = performance.now();
  if (force || now - lastUi > 80) { lastUi = now; subs.forEach((f) => f()); }
};
const setS = (p: Partial<ReplayState>, force = true) => { S = { ...S, ...p }; emit(force); };

let owner = false;  // true while the replay engine drives the pose store (false while LIVE telemetry drives it)
let raf = 0, last = 0;
const cache = new Map<string, Promise<Traj>>();

/** index of the last sample with t[k] <= time */
function locate(T: Traj, time: number): number {
  let lo = 0, hi = T.n - 1;
  if (time <= T.t[0]) return 0;
  if (time >= T.t[hi]) return hi;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T.t[m] <= time) lo = m; else hi = m; }
  return lo;
}
const col = (a: (number | null)[][] | null, k: number) => (a ? a.map((j) => j[k]) : null);

function publish() {
  const T = S.traj;
  if (!T || !owner || !T.n) return;
  const k = S.k;
  const bridged = k + 1 < T.n && !(T.gap && T.gap[k + 1] > 0);
  const span = bridged ? T.t[k + 1] - T.t[k] : 0;
  const frac = bridged && span > 0 ? Math.min(1, Math.max(0, (S.t - T.t[k]) / span)) : 0;
  S.frac = frac;
  pose.set({ mode: "REPLAY", q: col(T.q, k) as number[], qNext: bridged ? (col(T.q, k + 1) as number[]) : null, frac, target: col(T.target, k) as number[],
    label: (T.kind === "rec" ? "recorder file · obs_q" : "simulator log · sim_state q") + " · " + T.id, stale: false });
}

function tick(now: number) {
  raf = 0;
  if (!S.playing || !S.traj) return;
  const T = S.traj;
  const dt = Math.min(0.5, (now - last) / 1000); // cap: a stalled tab does not jump ahead by seconds
  last = now;
  let t = S.t + dt * S.speed;
  const end = T.t[T.n - 1];
  let playing = true, ended = false;
  if (t >= end) { t = end; playing = false; ended = true; }
  S = { ...S, t, k: locate(T, t), playing, ended };
  publish();
  emit(!playing);
  if (playing) raf = requestAnimationFrame(tick);
}

export const replay = {
  get: () => S,
  subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f); }; },
  async load(kind: SrcKind, id: string, opts: { at?: number; play?: boolean } = {}) {
    if (S.src && S.src.kind === kind && S.src.id === id && S.traj) {
      if (opts.at != null) replay.seekIndex(opts.at);
      if (opts.play) replay.play();
      return;
    }
    replay.pause();
    setS({ src: { kind, id }, traj: null, loading: true, error: null, k: 0, t: 0, frac: 0, ended: false });
    const key = kind + ":" + id;
    let p = cache.get(key);
    if (!p) { p = fetchTraj(kind, id); cache.set(key, p); }
    try {
      const T = await p;
      if (S.src?.id !== id || S.src.kind !== kind) return; // superseded
      if (cache.size > 4) cache.delete(cache.keys().next().value!);
      const k = Math.max(0, Math.min(T.n - 1, opts.at ?? 0));
      setS({ traj: T, loading: false, k, t: T.n ? T.t[k] : 0 });
      publish();
      if (opts.play) replay.play();
    } catch (e) {
      cache.delete(key);
      if (S.src?.id === id) setS({ loading: false, error: (e as Error).message });
    }
  },
  play() {
    const T = S.traj;
    if (!T || !T.n) return;
    if (S.ended || S.k >= T.n - 1) { S = { ...S, k: 0, t: T.t[0], ended: false }; }
    setS({ playing: true, ended: false });
    last = performance.now();
    if (!raf) raf = requestAnimationFrame(tick);
  },
  pause() { if (raf) cancelAnimationFrame(raf); raf = 0; if (S.playing) setS({ playing: false }); },
  toggle() { if (S.playing) replay.pause(); else replay.play(); },
  restart() { const T = S.traj; if (!T) return; S = { ...S, k: 0, t: T.t[0], ended: false }; publish(); emit(true); },
  setSpeed(speed: number) { setS({ speed }); },
  /** exact real sample k (frac 0) */
  seekIndex(k: number) {
    const T = S.traj; if (!T || !T.n) return;
    const i = Math.max(0, Math.min(T.n - 1, Math.round(k)));
    S = { ...S, k: i, t: T.t[i], ended: false }; publish(); emit(true);
  },
  stepBy(d: number) { replay.pause(); replay.seekIndex(S.k + d); },
  /** first sample whose controller cycle >= c */
  seekCycle(c: number) {
    const T = S.traj; if (!T) return false;
    for (let i = 0; i < T.n; i++) if (T.cycle[i] != null && (T.cycle[i] as number) >= c) { replay.seekIndex(i); return true; }
    return false;
  },
  seekStep(st: number) {
    const T = S.traj; if (!T) return false;
    for (let i = 0; i < T.n; i++) if (T.step[i] >= st) { replay.seekIndex(i); return true; }
    return false;
  },
  /** hand the pose store to (true) or take it from (false) the replay engine */
  own(on: boolean) {
    owner = on;
    if (!on) replay.pause();
    else publish();
  },
  isOwner: () => owner,
};

export const useReplay = () => useSyncExternalStore(replay.subscribe, replay.get);
