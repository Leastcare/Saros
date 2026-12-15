// The stage: one persistent WebGL canvas with the SO-101 twin. Lighting is local (Lightformers baked once into a
// cube map, no HDR download); rendering is on demand: a frame is drawn only when the pose, camera or view changes.
import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Environment, Grid, Lightformer, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import type { OrbitControls as OC } from "three-stdlib";
import { loadModel, onMeshBytes, type SO101 } from "./model";
import { Robot, displayed, meshesLoading } from "./Robot";
import { pose, view, useView, type Preset } from "./store";
import { replay } from "./replay";
import { liveFeed } from "./live";
import { apiUrl } from "../api";
import { useTheme } from "../theme";
import { boot } from "../boot";

export type Layout = "stage" | "lab" | "dock";

// camera presets (three.js Y-up; the arm's zero pose reaches along +X; base at the origin)
export const PRESETS: Record<Preset, { pos: [number, number, number]; target: [number, number, number]; label: string }> = {
  hero: { pos: [0.8, 0.42, 0.92], target: [0.13, 0.1, 0.0], label: "¾ view" },
  front: { pos: [1.38, 0.26, 0.0], target: [0.12, 0.13, 0.0], label: "front" },
  side: { pos: [0.14, 0.24, 1.36], target: [0.14, 0.13, 0.0], label: "side" },
  top: { pos: [0.14, 1.45, 0.001], target: [0.14, 0.0, 0.0], label: "top" },
  gripper: { pos: [0.66, 0.4, 0.42], target: [0.28, 0.2, 0.0], label: "gripper" },
};
const SHIFT: Record<Layout, number> = { stage: 0, lab: 0.13, dock: 0 }; // horizontal view offset (fraction of width)
const FIT: Record<Layout, number> = { stage: 0.84, lab: 1.0, dock: 1.6 };   // camera distance factor (dock is a tall, narrow frame)

const ease = (x: number) => 1 - Math.pow(1 - x, 3);
const reducedMotion = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Smooth camera flights between presets (instant with reduced motion) + per-layout framing via a view offset. */
function CameraRig({ layout }: { layout: Layout }) {
  const { camera, controls, size, invalidate } = useThree() as unknown as { camera: THREE.PerspectiveCamera; controls: OC | null; size: { width: number; height: number }; invalidate: () => void };
  const v = useView();
  const fly = useRef<{ t0: number; dur: number; p0: THREE.Vector3; p1: THREE.Vector3; c0: THREE.Vector3; c1: THREE.Vector3 } | null>(null);
  const shift = useRef({ cur: SHIFT[layout], want: SHIFT[layout] });
  const sizeRef = useRef(size);
  sizeRef.current = size;
  useEffect(() => {
    if (!controls) return;
    const P = PRESETS[v.preset];
    const dur = reducedMotion() ? 0 : 1.1;
    const c1 = new THREE.Vector3(...P.target);
    // full-bleed layouts: back off on smaller viewports so the arm stays clear of the side plates and the transport
    const vw = sizeRef.current.width || 1600, vh = sizeRef.current.height || 900;
    const small = layout === "dock" ? 1 : Math.min(1.5, Math.max(1, 900 / vh, 1500 / vw));
    const p1 = new THREE.Vector3(...P.pos).sub(c1).multiplyScalar(FIT[layout] * small).add(c1);
    fly.current = { t0: performance.now(), dur, p0: camera.position.clone(), p1, c0: controls.target.clone(), c1 };
    invalidate();
  }, [v.preset, v.nonce, controls, camera, invalidate, layout]);
  useEffect(() => { shift.current.want = SHIFT[layout]; if (reducedMotion()) shift.current.cur = SHIFT[layout]; invalidate(); }, [layout, invalidate]);
  useFrame(() => {
    const f = fly.current;
    if (f && controls) {
      const x = f.dur ? Math.min(1, (performance.now() - f.t0) / (f.dur * 1000)) : 1;
      const e = ease(x);
      // no damping during a flight; the first update() flushes leftover rotate/pan inertia so the preset is reached exactly
      controls.enableDamping = false;
      controls.update();
      camera.position.lerpVectors(f.p0, f.p1, e);
      controls.target.lerpVectors(f.c0, f.c1, e);
      controls.update();
      if (x >= 1) { fly.current = null; controls.enableDamping = true; } else invalidate();
    }
    const s = shift.current;
    if (Math.abs(s.want - s.cur) > 1e-4) { s.cur += (s.want - s.cur) * 0.12; invalidate(); } else s.cur = s.want;
    const w = size.width, h = size.height;
    if (s.cur) camera.setViewOffset(w, h, s.cur * w, 0, w, h); else camera.clearViewOffset();
  }, -2);
  return null;
}

/** Wake the demand-driven render loop whenever the pose / view store changes; expose read-only test hooks. */
function Bridge() {
  const { invalidate, gl, scene, camera, controls } = useThree() as unknown as { invalidate: () => void; gl: THREE.WebGLRenderer; scene: THREE.Scene; camera: THREE.PerspectiveCamera; controls: OC | null };
  useEffect(() => pose.onRaw(invalidate), [invalidate]);
  const frames = useRef(0);
  const after = useRef(0);
  useFrame(() => {
    frames.current++;
    const b = boot.get();
    if (!b.frame && b.model === "ok" && b.meshes.total > 0 && b.meshes.done + b.meshes.failed >= b.meshes.total) {
      after.current++;
      if (after.current >= 2) boot.set({ frame: true }); else invalidate();
    }
  });
  useEffect(() => boot.subscribe(() => { if (!boot.get().frame) invalidate(); }), [invalidate]);
  useEffect(() => {
    // world position of each named MJCF body, converted back to the MuJoCo frame (Z-up): (x, -z, y) -> (x, y, z)
    const bodies = () => {
      // and orientation as a MuJoCo quaternion (w x y z): q_mj = R_root^-1 * q_world
      const out: Record<string, { xpos: number[]; xquat: number[] }> = {};
      scene.updateMatrixWorld(true);
      const root = scene.getObjectByName("so101-mujoco-frame");
      if (!root) return out;
      const rinv = root.getWorldQuaternion(new THREE.Quaternion()).invert();
      scene.traverse((o) => {
        const name = o.userData?.body as string | undefined;
        if (!name) return;
        const p = new THREE.Vector3(); o.getWorldPosition(p);
        const q = rinv.clone().multiply(o.getWorldQuaternion(new THREE.Quaternion()));
        out[name] = { xpos: [p.x, -p.z, p.y], xquat: [q.w, q.x, q.y, q.z] };
      });
      return out;
    };
    // development / test hook only: installed when the backend says so (local mode); never in the public demo
    let on = true;
    fetch(apiUrl("/health")).then((r) => r.json()).then((h: { test_hooks?: boolean }) => {
      if (!on || h.test_hooks !== true) return;
      (window as unknown as { __saros: unknown }).__saros = {
        displayed, pose, replay, view, bodies, meshesLoading, live: liveFeed,
        frames: () => frames.current,
        camera: () => ({ pos: camera.position.toArray(), target: controls?.target.toArray() ?? null }),
        render: () => ({ calls: gl.info.render.calls, triangles: gl.info.render.triangles, geometries: gl.info.memory.geometries, textures: gl.info.memory.textures }),
      };
    }).catch(() => undefined);
    return () => { on = false; };
  }, [scene, camera, controls, gl]);
  return null;
}

// viewport colours per theme (the robot's materials and lighting are the same in both)
const VIEW = { dark: { bg: "#0c0e0d", floor: "#131615", cell: "#2a2e2c", section: "#3b403d" },
               light: { bg: "#E3E7DD", floor: "#D3D9CB", cell: "#BFC6B6", section: "#A3AC98" } } as const;

function Floor() {
  const c = VIEW[useTheme()];
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow position={[0, -0.0005, 0]}>
        <circleGeometry args={[4, 96]} />
        <meshStandardMaterial color={c.floor} roughness={0.94} metalness={0.04} />
      </mesh>
      <Grid position={[0, 0.0002, 0]} args={[6, 6]} cellSize={0.05} cellThickness={0.6} cellColor={c.cell} sectionSize={0.25} sectionThickness={1}
        sectionColor={c.section} fadeDistance={2.4} fadeStrength={1.6} infiniteGrid followCamera={false} />
    </group>
  );
}

function Lights() {
  return (
    <>
      <hemisphereLight args={["#dfe6e8", "#141615", 0.32]} />
      <directionalLight position={[0.9, 1.5, 0.8]} intensity={2.3} color="#fff4e2" castShadow
        shadow-mapSize={[2048, 2048]} shadow-bias={-0.0003} shadow-normalBias={0.015}
        shadow-camera-left={-0.55} shadow-camera-right={0.55} shadow-camera-top={0.55} shadow-camera-bottom={-0.55} shadow-camera-near={0.2} shadow-camera-far={4} />
      <directionalLight position={[-1.1, 0.7, 0.9]} intensity={0.45} color="#d8e6ec" />
      <directionalLight position={[-0.5, 0.9, -1.3]} intensity={1.5} color="#bfe9f3" />
      <Environment frames={1} resolution={128} environmentIntensity={0.55}>
        <Lightformer form="rect" intensity={2.2} color="#fff6ea" position={[0, 2.2, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[3, 1.6, 1]} />
        <Lightformer form="rect" intensity={1.1} color="#e6f4f8" position={[-2.4, 0.8, 0.6]} rotation={[0, Math.PI / 2, 0]} scale={[2.4, 0.5, 1]} />
        <Lightformer form="rect" intensity={0.9} color="#ffffff" position={[2.4, 0.6, -0.4]} rotation={[0, -Math.PI / 2, 0]} scale={[2.4, 0.4, 1]} />
        <Lightformer form="ring" intensity={0.6} color="#c8f04a" position={[0.6, 0.5, -2.6]} scale={0.8} />
      </Environment>
    </>
  );
}

function ThemeBackground() {
  const c = VIEW[useTheme()];
  const invalidate = useThree((st) => st.invalidate);
  useEffect(() => { invalidate(); }, [c, invalidate]);
  return (<><color attach="background" args={[c.bg]} /><fog attach="fog" args={[c.bg, 1.9, 4.6]} /></>);
}

function Twin({ model }: { model: SO101 }) {
  const v = useView();
  return (
    <>
      <Robot model={model} frames={v.frames} />
      {v.ghost && <Robot model={model} variant="ghost" />}
    </>
  );
}

export function useModel() {
  const [m, setM] = useState<{ model: SO101 | null; error: string | null }>({ model: null, error: null });
  useEffect(() => { loadModel().then((model) => setM({ model, error: null })).catch((e: Error) => setM({ model: null, error: e.message })); }, []);
  return m;
}

/** The canvas itself (fills its parent). */
export function TwinCanvas({ layout, model }: { layout: Layout; model: SO101 }) {
  const P = PRESETS.hero;
  const dpr = useMemo<[number, number]>(() => [1, Math.min(1.75, typeof devicePixelRatio === "number" ? devicePixelRatio : 1)], []);
  return (
    <Canvas frameloop="demand" shadows="percentage" dpr={dpr} camera={{ position: P.pos, fov: 30, near: 0.01, far: 30 }}
      gl={{ antialias: true, powerPreference: "high-performance", preserveDrawingBuffer: false }}
      onCreated={({ gl }) => { gl.toneMapping = THREE.ACESFilmicToneMapping; gl.toneMappingExposure = 1.0; }}
      aria-label="SO-101 digital twin, 3D view">
      <ThemeBackground />
      <Lights />
      <Floor />
      <Suspense fallback={null}><Twin model={model} /></Suspense>
      <OrbitControls makeDefault target={P.target} enableDamping dampingFactor={0.09} minDistance={0.22} maxDistance={2.4}
        maxPolarAngle={Math.PI / 2 - 0.04} rotateSpeed={0.7} zoomSpeed={0.8} panSpeed={0.6} screenSpacePanning />
      <CameraRig layout={layout} />
      <Bridge />
    </Canvas>
  );
}

/** Mesh download progress (real byte count of the STL files fetched so far). */
export function useMeshBytes() {
  const [b, setB] = useState(0);
  useEffect(() => { const off = onMeshBytes(setB); return () => { off(); }; }, []);
  return b;
}
