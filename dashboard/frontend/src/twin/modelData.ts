// SO-101 model JSON (MJCF kinematic tree from /api/model/so101). Kept free of three.js so the splash screen can use
// it from the main bundle; twin/model.ts re-exports it, so there is still exactly one request.
import { get } from "../api";
import { boot } from "../boot";

export interface MJoint { name: string; type: string; axis: [number, number, number]; pos: [number, number, number]; range: [number, number] | null }
export interface MGeom { type: string; mesh?: string; size?: number[]; pos: [number, number, number]; quat: [number, number, number, number]; rgba: [number, number, number, number]; material: string | null; name: string | null; group: number }
export interface MBody { name: string; pos: [number, number, number]; quat: [number, number, number, number]; joints: MJoint[]; geoms: MGeom[]; children: MBody[] }
export interface SO101 { joints: string[]; ctrlrange: Record<string, [number, number]>; bodies: MBody[]; meshes: Record<string, { file: string; bytes: number; scale: number[] }>; model_source: { file: string; sha256: string; note: string }; frame: string }

let modelP: Promise<SO101> | null = null;
const count = (bs: MBody[]): number => bs.reduce((a, b) => a + 1 + count(b.children), 0);
export const loadModel = () => (modelP ??= get<SO101>("/model/so101").then(
  (m) => { boot.set({ model: "ok", bodies: count(m.bodies), joints: m.joints.length }); boot.mesh({ total: Object.keys(m.meshes).length }); return m; },
  (e: Error) => { boot.set({ model: "error", modelError: e.message }); throw e; }));
