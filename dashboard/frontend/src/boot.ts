// Initial-load readiness, reported by the parts that actually do the work (no timers, no estimates):
//   twin/modelData.ts  model     /api/model/so101 resolved (or failed)
//   twin/model.ts      meshes    each visual STL resolved / failed (total = meshes listed by the model)
//   twin/Scene.tsx     frame     the R3F loop rendered >= 2 frames after every mesh resolved
// Fonts, adapter status and the recorded run are observed by the splash itself.
import { useSyncExternalStore } from "react";

export interface Boot {
  model: "wait" | "ok" | "error"; modelError?: string; bodies?: number; joints?: number;
  meshes: { done: number; failed: number; total: number; bytes: number };
  frame: boolean;
}
let B: Boot = { model: "wait", meshes: { done: 0, failed: 0, total: 0, bytes: 0 }, frame: false };
const subs = new Set<() => void>();
export const boot = {
  get: () => B,
  set(p: Partial<Boot>) { B = { ...B, ...p }; subs.forEach((f) => f()); },
  mesh(p: Partial<Boot["meshes"]>) { boot.set({ meshes: { ...B.meshes, ...p } }); },
  subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f); }; },
};
export const useBoot = () => useSyncExternalStore(boot.subscribe, boot.get);
