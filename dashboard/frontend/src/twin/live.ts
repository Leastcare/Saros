// Live twin feed: polls /api/live/joints (~10 Hz). The adapter reads the last state/command rows from the log files the
// running simulator writes; it never talks to the QNX guest or the control loop. Each sample is the simulator's real
// observation q. If no newer sample arrives (log file age > STALE_S, request fails, or the sim step stops advancing),
// the feed is marked stale and the robot holds its last pose.
import { useEffect, useSyncExternalStore } from "react";
import { get } from "../api";
import type { CmdRow, StateRow } from "../types";
import { pose } from "./store";

export const STALE_S = 1.5;
export interface LiveJoints {
  source: "LIVE" | "OFFLINE"; reason?: string; prefix?: string; read_at?: number; logs_age_s?: number | null;
  state?: StateRow | null; cmd?: CmdRow | null; controller?: { state: string; kind: string | null; evidence: string }; qemu_running?: boolean;
}
export interface LiveFeed { on: boolean; data: LiveJoints | null; error: string | null; stale: boolean; lastStepAt: number; rate: number | null }

let F: LiveFeed = { on: false, data: null, error: null, stale: true, lastStepAt: 0, rate: null };
const subs = new Set<() => void>();
const setF = (p: Partial<LiveFeed>) => { F = { ...F, ...p }; subs.forEach((f) => f()); };
export const liveFeed = { get: () => F, subscribe: (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; } };
export const useLiveFeed = () => useSyncExternalStore(liveFeed.subscribe, liveFeed.get);

/** Who is driving the arm, from the adapter's process detection. */
export function liveOrigin(d: LiveJoints | null): { label: string; qnx: boolean } {
  const k = d?.controller?.kind ?? "";
  if (k.includes("QNX")) return { label: "QNX saros-ctrl · QEMU TCG guest", qnx: true };
  if (k === "fake_ctrl") return { label: "HOST-ONLY · fake_ctrl stand-in (not QNX)", qnx: false };
  if (k === "py_ctrl") return { label: "HOST-ONLY · py_ctrl Linux baseline (not QNX)", qnx: false };
  return { label: d?.qemu_running ? "controller not identified (QEMU running)" : "controller not identified", qnx: false };
}

/** Run the poller while `enabled`; it owns the pose store only while it has a LIVE sample. */
export function useLiveTwin(enabled: boolean) {
  useEffect(() => {
    if (!enabled) { setF({ on: false, stale: true }); return; }
    let alive = true, timer: ReturnType<typeof setTimeout> | null = null;
    let lastStep = -1, lastStepWall = 0;
    const hist: [number, number][] = []; // (wall ms, sim step) when a new sim step was seen
    setF({ on: true });
    const poll = async () => {
      if (!alive) return;
      if (document.visibilityState === "visible") {
        try {
          const d = await get<LiveJoints>("/live/joints");
          if (!alive) return;
          const now = performance.now();
          if (d.source === "LIVE" && d.state) {
            if (d.state.sim_step !== lastStep) {
              lastStep = d.state.sim_step; lastStepWall = now;
              // adapter-side read time (s -> ms): immune to a busy browser delivering responses in bursts
              const at = (d.read_at ?? now / 1000) * 1000;
              hist.push([at, lastStep]);
              while (hist.length > 2 && at - hist[0][0] > 3000) hist.shift();
            }
            const stale = (d.logs_age_s ?? 99) > STALE_S || now - lastStepWall > STALE_S * 1000;
            const o = liveOrigin(d);
            pose.set({ mode: "LIVE", q: d.state.q, qNext: null, frac: 0, target: d.state.target, stale, label: "live simulator log · " + d.prefix + " · " + o.label });
            // observed sim steps per second over the last ~3 s of polls (from the logged sim_step, not assumed)
            const h0 = hist[0], h1 = hist[hist.length - 1];
            const rate = hist.length > 1 && h1[0] > h0[0] ? ((h1[1] - h0[1]) * 1000) / (h1[0] - h0[0]) : null;
            setF({ data: d, error: null, stale, lastStepAt: lastStepWall, rate: stale ? null : rate });
          } else {
            if (pose.get().mode === "LIVE") pose.set({ stale: true });
            setF({ data: d, error: null, stale: true });
          }
        } catch (e) {
          if (!alive) return;
          if (pose.get().mode === "LIVE") pose.set({ stale: true });
          setF({ error: (e as Error).message, stale: true });
        }
      }
      if (alive) timer = setTimeout(poll, 100);
    };
    poll();
    return () => { alive = false; if (timer) clearTimeout(timer); setF({ on: false }); };
  }, [enabled]);
}
