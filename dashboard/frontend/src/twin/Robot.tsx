// SO-101 built from its MJCF kinematic tree. Body frames = MJCF pos/quat; each hinge rotates its subtree about the
// joint axis through the joint position (same composition MuJoCo uses; verified against MuJoCo FK in tests).
import { useEffect, useMemo, useRef, useState } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { loadMesh, materialFor, mjQuat, type MBody, type MGeom, type SO101 } from "./model";
import { JOINT_ORDER, highlight, pose, useHighlight } from "./store";

export const displayed: number[] = [0, 0, 0, 0, 0, 0]; // what the render loop is showing now (for UI readouts/tests)
let meshesPending = 0;
export const meshesLoading = () => meshesPending;

type Variant = "solid" | "ghost";

function Geom({ g, variant, joint }: { g: MGeom; variant: Variant; joint: string | null }) {
  const [geo, setGeo] = useState<THREE.BufferGeometry | null>(null);
  const hl = useHighlight();
  useEffect(() => {
    if (g.type !== "mesh" || !g.mesh) return;
    let live = true;
    meshesPending++;
    loadMesh(g.mesh).then((x) => live && setGeo(x)).catch(() => undefined).finally(() => { meshesPending--; });
    return () => { live = false; };
  }, [g.mesh, g.type]);
  // highlight = a shared, cached material per colour (no per-hover allocation)
  const mat = materialFor(g.rgba, variant === "ghost" ? "ghost" : joint && hl === joint ? "highlight" : "solid");
  const q = useMemo(() => mjQuat(g.quat), [g.quat]);
  const shadow = variant === "solid";
  const events = variant === "solid" && joint ? {
    onPointerOver: (e: { stopPropagation: () => void }) => { e.stopPropagation(); highlight.set(joint); document.body.style.cursor = "pointer"; },
    onPointerOut: () => { highlight.set(null); document.body.style.cursor = ""; },
  } : {};
  if (g.type === "mesh") return geo ? <mesh geometry={geo} material={mat} position={g.pos} quaternion={q} castShadow={shadow} receiveShadow={shadow} {...events} /> : null;
  const s = g.size ?? [0.01];
  return (
    <mesh position={g.pos} quaternion={q} material={mat} castShadow={shadow} {...events}>
      {g.type === "box" && <boxGeometry args={[2 * s[0], 2 * (s[1] ?? s[0]), 2 * (s[2] ?? s[0])]} />}
      {g.type === "cylinder" && <cylinderGeometry args={[s[0], s[0], 2 * (s[1] ?? s[0]), 24]} />}
      {g.type === "sphere" && <sphereGeometry args={[s[0], 16, 12]} />}
    </mesh>
  );
}

function JointDial({ range, axis, angleRef }: { range: [number, number] | null; axis: [number, number, number]; angleRef: React.RefObject<THREE.Group | null> }) {
  // ring in the plane normal to the joint axis; arc = joint range; needle rotates with the joint (parented to it)
  const q = useMemo(() => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), new THREE.Vector3(...axis)), [axis]);
  const r = 0.034;
  return (
    <group quaternion={q}>
      <mesh renderOrder={2}><ringGeometry args={[r, r + 0.0007, 96]} /><meshBasicMaterial color="#ece8de" transparent opacity={0.28} depthWrite={false} side={THREE.DoubleSide} /></mesh>
      {range && <mesh renderOrder={2}><ringGeometry args={[r + 0.0012, r + 0.0034, 96, 1, range[0], range[1] - range[0]]} /><meshBasicMaterial color="#c8f04a" transparent opacity={0.55} depthWrite={false} side={THREE.DoubleSide} /></mesh>}
      <Needle parentRef={angleRef} r={r} />
    </group>
  );
}
function Needle({ parentRef, r }: { parentRef: React.RefObject<THREE.Group | null>; r: number }) {
  const ref = useRef<THREE.Mesh>(null);
  useFrame(() => { if (ref.current && parentRef.current) ref.current.quaternion.copy(parentRef.current.quaternion); });
  return <mesh ref={ref} renderOrder={3}><boxGeometry args={[r * 2, 0.0012, 0.0012]} /><meshBasicMaterial color="#c8f04a" depthTest={false} transparent opacity={0.9} /></mesh>;
}

function Body({ b, variant, refs, frames, joint }: { b: MBody; variant: Variant; refs: Map<string, THREE.Group>; frames: boolean; joint: string | null }) {
  const q = useMemo(() => mjQuat(b.quat), [b.quat]);
  const j = b.joints[0]; // the SO-101 has at most one hinge per body
  const link = j ? j.name : joint;
  const rotRef = useRef<THREE.Group>(null);
  useEffect(() => { if (j && rotRef.current) refs.set(j.name, rotRef.current); return () => { if (j) refs.delete(j.name); }; }, [j, refs]);
  const content = (
    <>
      {b.geoms.map((g, i) => <Geom key={i} g={g} variant={variant} joint={link} />)}
      {b.children.map((c) => <Body key={c.name} b={c} variant={variant} refs={refs} frames={frames} joint={link} />)}
    </>
  );
  return (
    <group position={b.pos} quaternion={q} name={variant === "solid" ? b.name : undefined} userData={!j && variant === "solid" ? { body: b.name } : undefined}>
      {j ? (
        <group position={j.pos}>
          {frames && variant === "solid" && <JointDial range={j.range} axis={j.axis} angleRef={rotRef} />}
          <group ref={rotRef} userData={{ joint: j.name, axis: new THREE.Vector3(...j.axis) }}>
            {/* this group is the moved body frame (MuJoCo xpos / xquat) */}
            <group position={[-j.pos[0], -j.pos[1], -j.pos[2]]} userData={variant === "solid" ? { body: b.name } : undefined}>{content}</group>
          </group>
        </group>
      ) : content}
    </group>
  );
}

/** The robot. variant "solid": pose from the store (live / replay); "ghost": pose = observation target. */
export function Robot({ model, variant = "solid", frames = false }: { model: SO101; variant?: Variant; frames?: boolean }) {
  const refs = useMemo(() => new Map<string, THREE.Group>(), []);
  const cur = useRef<number[]>([0, 0, 0, 0, 0, 0]);
  const tmp = useMemo(() => new THREE.Quaternion(), []);
  const invalidate = useThree((st) => st.invalidate);
  const first = useRef(true);
  useFrame((_, dt) => {
    const P = pose.get();
    // live telemetry stopped arriving: hold the last displayed pose, do not move
    if (P.mode === "LIVE" && P.stale && !first.current) return;
    let want: number[] | null = null;
    if (variant === "ghost") want = P.target;
    else if (P.q) {
      if (P.mode === "REPLAY" && P.qNext) want = P.q.map((v, i) => v + (P.qNext![i] - v) * P.frac);
      else want = P.q;
    }
    if (!want) return;
    const c = cur.current;
    // live: critically damped approach to the latest real sample (visual continuity, no extrapolation);
    // replay / static: exact sample (or linear between two real samples)
    const k = P.mode === "LIVE" && !first.current ? 1 - Math.exp(-Math.min(dt, 0.1) / 0.06) : 1;
    first.current = false;
    let moving = false;
    for (let i = 0; i < 6; i++) {
      const d = want[i] - c[i];
      c[i] = Math.abs(d) < 1e-6 ? want[i] : c[i] + d * k;
      if (c[i] !== want[i]) moving = true;
      const g = refs.get(JOINT_ORDER[i]);
      if (g) { tmp.setFromAxisAngle(g.userData.axis, c[i]); g.quaternion.copy(tmp); }
      if (variant === "solid") displayed[i] = c[i];
    }
    if (moving) invalidate();
  });
  return (
    <group rotation={[-Math.PI / 2, 0, 0]} name={variant === "solid" ? "so101-mujoco-frame" : "so101-ghost"}>
      {model.bodies.map((b) => <Body key={b.name} b={b} variant={variant} refs={refs} frames={frames} joint={null} />)}
    </group>
  );
}
