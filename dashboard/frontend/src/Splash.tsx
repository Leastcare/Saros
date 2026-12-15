// Technical Blueprint splash. Shown once per page load, until the initial dashboard is genuinely ready:
// fonts, adapter status, the initial recorded run, the SO-101 model, every visual mesh, and a rendered twin frame.
// The drawing is computed from the real MJCF kinematic tree (zero pose, side elevation), not an illustration.
import { useEffect, useMemo, useState } from "react";
import { useSys } from "./App";
import { useBoot } from "./boot";
import { loadModel, type MBody, type SO101 } from "./twin/modelData";
import { useReplay } from "./twin/replay";

const NAVY = "#0e1c2b", LINE = "#e4eaf0", ANNO = "#7d91a6", CYAN = "#6cc4d8";
const HARD_TIMEOUT_MS = 30000, OFFER_SKIP_MS = 8000;
const reduced = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

type V3 = [number, number, number];
type Q = [number, number, number, number]; // w x y z (MuJoCo)
const qmul = (a: Q, b: Q): Q => [a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3], a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
  a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1], a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0]];
const qrot = (q: Q, v: V3): V3 => { const p = qmul(qmul(q, [0, v[0], v[1], v[2]]), [q[0], -q[1], -q[2], -q[3]]); return [p[1], p[2], p[3]]; };
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const norm = (q: Q): Q => { const n = Math.hypot(...q) || 1; return q.map((x) => x / n) as Q; };

/** Forward kinematics at the zero pose: world position of every joint anchor and body origin (MuJoCo frame, m). */
function fk(m: SO101) {
  const joints: Record<string, V3> = {}, bodies: Record<string, V3> = {};
  const walk = (b: MBody, P: V3, R: Q) => {
    const R2 = qmul(R, norm(b.quat)), P2 = add(P, qrot(R, b.pos));
    bodies[b.name] = P2;
    for (const j of b.joints) joints[j.name] = add(P2, qrot(R2, j.pos));
    b.children.forEach((c) => walk(c, P2, R2));
  };
  m.bodies.forEach((b) => walk(b, [0, 0, 0], [1, 0, 0, 0]));
  return { joints, bodies };
}

function Drawing({ m, anim }: { m: SO101 | null; anim: boolean }) {
  const D = useMemo(() => {
    if (!m) return null;
    const { joints, bodies } = fk(m);
    const J = m.joints.filter((n) => joints[n]);
    const tipName = Object.keys(bodies).find((n) => n.includes("jaw")) ?? Object.keys(bodies).at(-1)!;
    const pts: { id: string; p: V3 }[] = [{ id: "base", p: bodies[Object.keys(bodies)[0]] }, ...J.map((n) => ({ id: n, p: joints[n] })), { id: tipName, p: bodies[tipName] }];
    const xs = pts.map((x) => x.p[0]), zs = pts.map((x) => x.p[2]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), maxZ = Math.max(...zs);
    const S = 1250; // px per metre, side elevation X–Z
    const ox = 210 - minX * S, oz = 470;
    const P = (v: V3) => [ox + v[0] * S, oz - v[2] * S] as const;
    return { pts, J, S, P, minX, maxX, maxZ, tip: tipName };
  }, [m]);
  const draw = anim ? "splash-draw" : "";
  return (
    <svg viewBox="0 0 720 560" className="h-full w-full" role="img" aria-label="SO-101 side elevation at the zero pose, computed from the MJCF model">
      <defs>
        <pattern id="bp-fine" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M12 0H0V12" fill="none" stroke={LINE} strokeOpacity=".06" strokeWidth=".6" /></pattern>
        <pattern id="bp-major" width="60" height="60" patternUnits="userSpaceOnUse"><rect width="60" height="60" fill="url(#bp-fine)" /><path d="M60 0H0V60" fill="none" stroke={LINE} strokeOpacity=".13" strokeWidth=".8" /></pattern>
      </defs>
      <rect width="720" height="560" fill="url(#bp-major)" />
      <rect x="10" y="10" width="700" height="540" fill="none" stroke={LINE} strokeOpacity=".35" />
      {/* title block */}
      <g fontFamily="Geist Mono Variable, monospace" fontSize="9.5" fill={ANNO} letterSpacing="1.2">
        <rect x="470" y="10" width="240" height="60" fill="none" stroke={LINE} strokeOpacity=".35" />
        <line x1="470" y1="30" x2="710" y2="30" stroke={LINE} strokeOpacity=".25" />
        <text x="480" y="24">SO-101 · ROBOTSTUDIO_SO101 (MJCF)</text>
        <text x="480" y="45">SIDE ELEVATION X–Z · ZERO POSE</text>
        <text x="480" y="61">UNITS mm · SCALE {D ? (D.S / 1000).toFixed(2) : "—"} px/mm</text>
      </g>
      {D && <g>
        {/* ground line + origin */}
        <line x1="60" y1="470" x2="660" y2="470" stroke={ANNO} strokeOpacity=".6" strokeDasharray="2 4" />
        <g stroke={CYAN} strokeWidth="1"><line x1={D.P([0, 0, 0])[0] - 14} y1="470" x2={D.P([0, 0, 0])[0] + 14} y2="470" /><line x1={D.P([0, 0, 0])[0]} y1="456" x2={D.P([0, 0, 0])[0]} y2="484" /></g>
        <text x={D.P([0, 0, 0])[0] + 6} y="494" fontSize="9" fill={CYAN} fontFamily="Geist Mono Variable, monospace">O (0, 0)</text>
        {/* links: double line like a drafted part */}
        <polyline className={draw} points={D.pts.map((x) => D.P(x.p).join(",")).join(" ")} fill="none" stroke={LINE} strokeWidth="12" strokeOpacity=".16" strokeLinejoin="round" strokeLinecap="round" pathLength={1} />
        <polyline className={draw} points={D.pts.map((x) => D.P(x.p).join(",")).join(" ")} fill="none" stroke={LINE} strokeWidth="1.6" strokeLinejoin="round" pathLength={1} />
        {/* joints J1–J6 with leaders and coordinates */}
        {D.J.map((n, i) => {
          const p = D.pts[i + 1].p, [x, y] = D.P(p);
          const OFF: [number, number, boolean][] = [[-70, 34, true], [-80, -30, true], [28, -44, false], [-10, 46, true], [-34, -60, true], [12, 112, true]];
          const [dx, dy, left] = OFF[i] ?? [26, -38, false], lx = x + dx, ly = y + dy;
          return (
            <g key={n} className={anim ? "splash-fade" : ""} style={{ animationDelay: `${0.5 + i * 0.12}s` }}>
              <circle cx={x} cy={y} r="7" fill={NAVY} stroke={CYAN} strokeWidth="1.3" />
              <path d={`M${x - 11} ${y}H${x + 11}M${x} ${y - 11}V${y + 11}`} stroke={CYAN} strokeWidth=".7" />
              <line x1={x} y1={y} x2={lx} y2={ly} stroke={ANNO} strokeWidth=".7" />
              <text x={lx + (left ? -4 : 4)} y={ly - 4} textAnchor={left ? "end" : "start"} fontFamily="Geist Mono Variable, monospace" fontSize="11" fill={LINE} letterSpacing="1">J{i + 1} {n.toUpperCase()}</text>
              <text x={lx + (left ? -4 : 4)} y={ly + 9} textAnchor={left ? "end" : "start"} fontFamily="Geist Mono Variable, monospace" fontSize="9" fill={ANNO}>x {(p[0] * 1000).toFixed(1)} · z {(p[2] * 1000).toFixed(1)}</text>
            </g>
          );
        })}
        {/* dimension lines (real model values) */}
        {(() => {
          const y = 510, x0 = D.P([D.minX, 0, 0])[0], x1 = D.P([D.maxX, 0, 0])[0], zx = 92, z1 = D.P([0, 0, D.maxZ])[1];
          return (
            <g stroke={ANNO} strokeWidth=".8" fontFamily="Geist Mono Variable, monospace" fontSize="10" className={anim ? "splash-fade" : ""} style={{ animationDelay: "1.3s" }}>
              <line x1={x0} y1={y} x2={x1} y2={y} /><path d={`M${x0} ${y - 5}V${y + 5}M${x1} ${y - 5}V${y + 5}`} />
              <text x={(x0 + x1) / 2} y={y - 6} textAnchor="middle" fill={ANNO} stroke="none">{((D.maxX - D.minX) * 1000).toFixed(1)} mm · base → jaw frame</text>
              <line x1={zx} y1="470" x2={zx} y2={z1} /><path d={`M${zx - 5} 470H${zx + 5}M${zx - 5} ${z1}H${zx + 5}`} />
              <text x={zx - 8} y={(470 + z1) / 2} textAnchor="middle" fill={ANNO} stroke="none" transform={`rotate(-90 ${zx - 8} ${(470 + z1) / 2})`}>{(D.maxZ * 1000).toFixed(1)} mm</text>
            </g>
          );
        })()}
      </g>}
      {!D && <text x="360" y="280" textAnchor="middle" fontFamily="Geist Mono Variable, monospace" fontSize="11" fill={ANNO} letterSpacing="2">READING MJCF MODEL…</text>}
    </svg>
  );
}

type St = "wait" | "ok" | "error" | "skip";
function Row({ k, v, s }: { k: string; v: string; s: St }) {
  const c = s === "ok" ? CYAN : s === "error" ? "#e08a7d" : s === "skip" ? ANNO : LINE;
  return (
    <li className="grid grid-cols-[150px_minmax(0,1fr)_52px] items-baseline gap-3 border-t py-1.5" style={{ borderColor: "rgba(228,234,240,.12)" }}>
      <span style={{ color: ANNO }}>{k}</span>
      <span className="truncate" style={{ color: LINE }} title={v}>{v}</span>
      <span className="text-right" style={{ color: c }}>{s === "ok" ? "OK" : s === "error" ? "FAILED" : s === "skip" ? "N/A" : <span className="splash-blink">· · ·</span>}</span>
    </li>
  );
}

export default function Splash() {
  const { status } = useSys();
  const B = useBoot();
  const R = useReplay();
  const [m, setM] = useState<SO101 | null>(null);
  const [fonts, setFonts] = useState(false);
  const [phase, setPhase] = useState<"show" | "out" | "gone">("show");
  const [elapsed, setElapsed] = useState(0);
  const anim = !reduced();
  useEffect(() => { loadModel().then(setM).catch(() => undefined); document.fonts.ready.then(() => setFonts(true)); }, []);
  useEffect(() => { const t0 = performance.now(); const i = setInterval(() => setElapsed(performance.now() - t0), 250); return () => clearInterval(i); }, []);

  const s = status.data;
  const live = s?.mode === "LIVE";
  const st: St = status.error ? "error" : s ? "ok" : "wait";
  const run: St = !s ? (status.error ? "skip" : "wait") : live ? "skip" : R.traj ? "ok" : R.error ? "error" : !s.latest_recorded ? "skip" : "wait";
  const modelSt: St = B.model === "ok" ? "ok" : B.model === "error" ? "error" : "wait";
  const meshDone = B.meshes.total > 0 && B.meshes.done + B.meshes.failed >= B.meshes.total;
  const meshSt: St = B.model === "error" ? "skip" : meshDone ? (B.meshes.failed ? "error" : "ok") : "wait";
  const twinFailed = B.model === "error" || (meshDone && B.meshes.done === 0);
  const stage = typeof document !== "undefined" ? document.getElementById("twin-stage") : null;
  const twinShown = !!stage && stage.offsetWidth > 0;
  const frameSt: St = twinFailed ? "error" : B.frame ? "ok" : meshDone && stage && !twinShown ? "skip" : "wait";
  const ready = fonts && st !== "wait" && run !== "wait" && modelSt !== "wait" && meshSt !== "wait" && frameSt !== "wait";
  const timedOut = elapsed > HARD_TIMEOUT_MS;

  useEffect(() => {
    if (phase !== "show" || !(ready || timedOut)) return;
    const hold = st === "error" || twinFailed ? 1600 : anim ? 350 : 0; // let a failure be read before continuing
    const a = setTimeout(() => setPhase("out"), hold);
    return () => clearTimeout(a);
  }, [ready, timedOut, phase, st, twinFailed, anim]);
  useEffect(() => { if (phase === "out") { const b = setTimeout(() => setPhase("gone"), anim ? 650 : 0); return () => clearTimeout(b); } }, [phase, anim]);
  useEffect(() => { if (phase === "gone") (window as unknown as { __sarosSplash?: string }).__sarosSplash = timedOut ? "timeout" : "ready"; }, [phase, timedOut]);
  if (phase === "gone") return null;

  const recName = R.src?.id.split("/").slice(-1)[0];
  return (
    <div role="status" aria-live="polite" aria-label="SAROS is initialising" data-testid="splash"
      className="fixed inset-0 z-[100] flex flex-col" style={{ background: NAVY, color: LINE, opacity: phase === "out" ? 0 : 1, transition: anim ? "opacity .6s ease" : "none" }}>
      <style>{`
        .splash-draw { stroke-dasharray: 1; stroke-dashoffset: 1; animation: splash-draw 1.6s cubic-bezier(.5,0,.2,1) forwards; }
        .splash-fade { opacity: 0; animation: splash-fade .6s ease forwards; }
        .splash-blink { animation: splash-blink 1.2s steps(2, end) infinite; }
        @keyframes splash-draw { to { stroke-dashoffset: 0; } }
        @keyframes splash-fade { to { opacity: 1; } }
        @keyframes splash-blink { 50% { opacity: .25; } }
        @media (prefers-reduced-motion: reduce) { .splash-draw, .splash-fade { animation: none; opacity: 1; stroke-dashoffset: 0; } .splash-blink { animation: none; } }
      `}</style>
      <div className="mono flex items-center justify-between px-8 pt-6 text-[10.5px] tracking-[0.2em]" style={{ color: ANNO }}>
        <span>SYS / INIT / 001</span><span>SAROS · QNX 8.0 · SO-101 DIGITAL TWIN</span>
      </div>
      <div className="grid min-h-0 flex-1 grid-cols-1 items-center gap-8 px-8 py-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:px-16">
        <div className="mx-auto aspect-[720/560] w-full max-w-[760px]"><Drawing m={m} anim={anim} /></div>
        <div className="flex max-w-[560px] flex-col gap-8">
          <div>
            <div className="display text-[88px] leading-none tracking-[0.04em]">SAROS</div>
            <div className="mt-5 h-px w-40" style={{ background: CYAN }} />
            <div className="mono mt-5 text-[14px] leading-[1.9] tracking-[0.32em]">EVERY CYCLE.<br />EVERY ACTION.<br /><span style={{ color: CYAN }}>ACCOUNTED FOR.</span></div>
          </div>
          <ul className="mono text-[11px] tracking-[0.06em]" aria-label="initialisation stages">
            <Row k="INTERFACE" v="fonts and application shell" s={fonts ? "ok" : "wait"} />
            <Row k="ADAPTER" v={status.error ? "unreachable — " + status.error : s ? (s.deployment?.read_only ? "public demo · read-only" : "local") + " · " + s.mode : "/api/status"} s={st} />
            <Row k="RECORDED RUN" v={live ? "live feed (no replay needed)" : R.traj ? `${recName} · ${R.traj.n.toLocaleString("en-US")} samples` : R.error ? R.error : recName ?? "initial recording"} s={run} />
            <Row k="SO-101 MODEL" v={B.model === "ok" ? `MJCF · ${B.bodies} bodies · ${B.joints} joints` : B.model === "error" ? (B.modelError ?? "failed") : "/api/model/so101"} s={modelSt} />
            <Row k="MESHES" v={B.meshes.total ? `${B.meshes.done} / ${B.meshes.total} STL · ${(B.meshes.bytes / 1e6).toFixed(1)} MB${B.meshes.failed ? ` · ${B.meshes.failed} failed` : ""}` : "visual geometry"} s={meshSt} />
            <Row k="DIGITAL TWIN" v={twinFailed ? "unavailable — the dashboard continues without the 3D view" : frameSt === "skip" ? "not visible at this layout" : B.frame ? "first frame rendered" : "rendering first frame"} s={frameSt} />
          </ul>
          <div className="mono flex h-8 items-center gap-4 text-[10.5px]" style={{ color: ANNO }}>
            {timedOut ? <span>still loading after 30 s — continuing; the twin will appear when ready</span>
              : elapsed > OFFER_SKIP_MS && !ready ? <button onClick={() => setPhase("out")} className="border px-3 py-1.5 tracking-[0.12em]" style={{ borderColor: ANNO, color: LINE }}>CONTINUE WITHOUT WAITING</button>
              : <span>{ready ? "READY" : "INITIALISING"}</span>}
          </div>
        </div>
      </div>
    </div>
  );
}
