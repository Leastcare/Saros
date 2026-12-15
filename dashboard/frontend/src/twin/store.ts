// Pose store for the 3D twin. Writers: live telemetry poller and the replay engine. Reader: the render loop.
// Values are always REAL samples (radians, SAROS joint order). Interpolation is visual only and happens in the render
// loop between two real samples (replay) or toward the latest real sample (live); nothing is extrapolated.
import { useSyncExternalStore } from "react";

export const JOINT_ORDER = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"] as const;

export type PoseMode = "LIVE" | "REPLAY" | "STATIC" | "NONE";
export interface PoseState {
  mode: PoseMode;
  q: number[] | null;          // sample k (or latest live sample)
  qNext: number[] | null;      // sample k+1 for replay interpolation (null across a gap: hold, never bridge missing data)
  frac: number;                // 0..1 position between q and qNext (replay only)
  target: number[] | null;     // observation's scripted target (for the ghost)
  label: string;               // provenance text shown with the robot
  at: number;                  // wall time the sample was set (ms)
  stale: boolean;              // live: no fresh telemetry -> hold, do not move
}

let s: PoseState = { mode: "NONE", q: null, qNext: null, frac: 0, target: null, label: "", at: 0, stale: false };
const subs = new Set<() => void>();
const raw = new Set<() => void>();
let uiTick = 0;
let trailing: ReturnType<typeof setTimeout> | null = null;
const notify = () => { uiTick = performance.now(); trailing = null; subs.forEach((f) => f()); };

export const pose = {
  get: () => s,
  set(p: Partial<PoseState>) {
    const modeChanged = p.mode !== undefined && p.mode !== s.mode;
    s = { ...s, ...p, at: performance.now() };
    raw.forEach((f) => f()); // render-loop wake-up (frameloop="demand")
    // UI subscribers are throttled (~12 Hz) with a trailing call, so the last value always reaches the UI
    if (modeChanged || performance.now() - uiTick > 80) notify();
    else if (!trailing) trailing = setTimeout(notify, 85);
  },
  subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f); }; },
  onRaw(f: () => void) { raw.add(f); return () => { raw.delete(f); }; },
};

export const usePose = () => useSyncExternalStore(pose.subscribe, pose.get);

/** Joint highlight (hover in UI or on the robot). */
let hl: string | null = null;
const hlSubs = new Set<() => void>();
export const highlight = {
  get: () => hl,
  set(j: string | null) { if (j !== hl) { hl = j; hlSubs.forEach((f) => f()); raw.forEach((f) => f()); } },
  subscribe(f: () => void) { hlSubs.add(f); return () => { hlSubs.delete(f); }; },
};
export const useHighlight = () => useSyncExternalStore(highlight.subscribe, highlight.get);

/** View options for the stage (camera preset, ghost target, joint dials). */
export type Preset = "hero" | "front" | "side" | "top" | "gripper";
export interface ViewState { preset: Preset; nonce: number; ghost: boolean; frames: boolean; driver: "AUTO" | "REPLAY" }
let v: ViewState = { preset: "hero", nonce: 0, ghost: false, frames: false, driver: "AUTO" };
const vSubs = new Set<() => void>();
export const view = {
  get: () => v,
  set(p: Partial<ViewState>) { v = { ...v, ...p }; vSubs.forEach((f) => f()); raw.forEach((f) => f()); },
  /** fly to a preset (also re-fires for the same preset = reset) */
  fly(preset: Preset) { view.set({ preset, nonce: v.nonce + 1 }); },
  subscribe(f: () => void) { vSubs.add(f); return () => { vSubs.delete(f); }; },
};
export const useView = () => useSyncExternalStore(view.subscribe, view.get);
