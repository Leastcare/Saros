// The SO-101 digital twin model: the MJCF kinematic tree served by the adapter (/api/model/so101, parsed from the
// vendored MuJoCo Menagerie file the SAROS simulator runs) and its STL meshes. Geometry is loaded once per mesh name.
import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { apiUrl, get } from "../api";

export interface MJoint { name: string; type: string; axis: [number, number, number]; pos: [number, number, number]; range: [number, number] | null }
export interface MGeom { type: string; mesh?: string; size?: number[]; pos: [number, number, number]; quat: [number, number, number, number]; rgba: [number, number, number, number]; material: string | null; name: string | null; group: number }
export interface MBody { name: string; pos: [number, number, number]; quat: [number, number, number, number]; joints: MJoint[]; geoms: MGeom[]; children: MBody[] }
export interface SO101 { joints: string[]; ctrlrange: Record<string, [number, number]>; bodies: MBody[]; meshes: Record<string, { file: string; bytes: number; scale: number[] }>; model_source: { file: string; sha256: string; note: string }; frame: string }

let modelP: Promise<SO101> | null = null;
export const loadModel = () => (modelP ??= get<SO101>("/model/so101"));

const geoms = new Map<string, Promise<THREE.BufferGeometry>>();
let loadedBytes = 0;
const listeners = new Set<(b: number) => void>();
export const onMeshBytes = (f: (b: number) => void) => { listeners.add(f); return () => listeners.delete(f); };

/** STL -> BufferGeometry with creased normals (30°): machined edges stay sharp, curved faces stay smooth. */
export function loadMesh(name: string): Promise<THREE.BufferGeometry> {
  let p = geoms.get(name);
  if (!p) {
    p = fetch(apiUrl("/model/mesh/" + encodeURIComponent(name)))
      .then((r) => { if (!r.ok) throw new Error(`mesh ${name}: HTTP ${r.status}`); return r.arrayBuffer(); })
      .then((buf) => {
        loadedBytes += buf.byteLength;
        listeners.forEach((f) => f(loadedBytes));
        const g = new STLLoader().parse(buf);
        const c = toCreasedNormals(g, Math.PI / 6);
        g.dispose();
        c.computeBoundingSphere();
        return c;
      });
    geoms.set(name, p);
  }
  return p;
}

/** MuJoCo quaternion (w x y z) -> three.js Quaternion (x y z w). */
export const mjQuat = (q: number[]) => new THREE.Quaternion(q[1], q[2], q[3], q[0]);

/** Physically based materials keyed by the MJCF rgba: printed PLA (the model's 1 0.82 0.12) and the STS3215 servos (0.1). */
const mats = new Map<string, THREE.Material>();
export function materialFor(rgba: number[], variant: "solid" | "ghost" | "highlight" = "solid"): THREE.Material {
  const key = variant + rgba.join(",");
  let m = mats.get(key);
  if (!m) {
    if (variant === "highlight") {
      const h = (materialFor(rgba, "solid") as THREE.MeshPhysicalMaterial).clone();
      h.emissive = new THREE.Color("#c8f04a"); h.emissiveIntensity = 0.22;
      m = h;
    } else if (variant === "ghost") {
      m = new THREE.MeshBasicMaterial({ color: new THREE.Color("#93d8e8"), transparent: true, opacity: 0.12, depthWrite: false, wireframe: false });
    } else {
      const c = new THREE.Color().setRGB(rgba[0], rgba[1], rgba[2], THREE.SRGBColorSpace);
      const dark = rgba[0] + rgba[1] + rgba[2] < 0.6;
      m = new THREE.MeshPhysicalMaterial({
        color: c, roughness: dark ? 0.38 : 0.52, metalness: dark ? 0.15 : 0.0,
        clearcoat: dark ? 0.55 : 0.18, clearcoatRoughness: dark ? 0.35 : 0.6, sheen: dark ? 0 : 0.15, sheenRoughness: 0.8,
      });
    }
    mats.set(key, m);
  }
  return m;
}
