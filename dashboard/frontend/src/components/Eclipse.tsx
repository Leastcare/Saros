import type { ReactElement } from "react";
import { motion, useReducedMotion } from "motion/react";
import type { Source } from "../api";

/** Recorder sequence segment status (one per timeline bin, in record order). */
export type SegStatus = "ok" | "gap" | "crc" | "pair" | "none";

export interface EclipseProps {
  source: Source;
  /** control-cycle progress around one orbit (0..1); null = no control data */
  control: number | null;
  /** recorder segments in order; null = recorder not observable */
  segments: SegStatus[] | null;
  /** fraction of the orbit the recorder segments cover (records' cycle span / orbit) */
  segCover?: number;
  integrity: "pass" | "gaps" | "fail" | "unknown";
  centre: { value: string; label: string; sub?: string };
  annotations?: { ctrl?: string; rec?: string; sync?: string };
  size?: number;
}

const C = 300;
const rad = (deg: number) => ((deg - 90) * Math.PI) / 180;
const pt = (r: number, deg: number) => [C + r * Math.cos(rad(deg)), C + r * Math.sin(rad(deg))] as const;
function arc(r: number, a0: number, a1: number) {
  const [x0, y0] = pt(r, a0);
  const [x1, y1] = pt(r, a1);
  const large = a1 - a0 > 180 ? 1 : 0;
  return `M ${x0.toFixed(2)} ${y0.toFixed(2)} A ${r} ${r} 0 ${large} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
}
const COL: Record<SegStatus, string> = { ok: "var(--color-ice)", gap: "var(--color-amber)", crc: "var(--color-red)", pair: "var(--color-red)", none: "var(--color-dim)" };
const INTEG = {
  pass: { c: "var(--color-lime)", t: "INTEGRITY · PASS" },
  gaps: { c: "var(--color-amber)", t: "INTEGRITY · RECORDS MISSING" },
  fail: { c: "var(--color-red)", t: "INTEGRITY · FAILURE" },
  unknown: { c: "var(--color-dim)", t: "INTEGRITY · NOT OBSERVED" },
};

export function Eclipse({ source, control, segments, segCover = 1, integrity, centre, annotations, size = 560 }: EclipseProps) {
  const reduce = useReducedMotion();
  const ease = [0.22, 1, 0.36, 1] as const;
  const draw = (delay: number) => (reduce ? {} : { initial: { pathLength: 0, opacity: 0 }, animate: { pathLength: 1, opacity: 1 }, transition: { duration: 1.1, delay, ease } });
  const fade = (delay: number) => (reduce ? {} : { initial: { opacity: 0 }, animate: { opacity: 1 }, transition: { duration: 0.6, delay } });
  const ig = INTEG[integrity];
  const ctrlDeg = control == null ? null : Math.max(0.2, Math.min(359.8, control * 360));
  // corona: 72 sectors summarising the recorder segments (ray length = health)
  const sectors: SegStatus[] = [];
  if (segments && segments.length) {
    for (let s = 0; s < 72; s++) {
      const a = Math.floor((s / 72) * segments.length), b = Math.max(a + 1, Math.floor(((s + 1) / 72) * segments.length));
      const sl = segments.slice(a, b);
      sectors.push(sl.includes("crc") || sl.includes("pair") ? "crc" : sl.includes("gap") ? "gap" : sl.every((x) => x === "none") ? "none" : "ok");
    }
  }
  const live = source === "LIVE";
  return (
    <svg viewBox="-24 -24 648 648" width={size} height={size} className="block h-auto max-w-full" role="img"
      aria-label={`Eclipse instrument: control ${control == null ? "no data" : Math.round(control * 100) + "% of orbit"}, ${ig.t.toLowerCase()}, source ${source}`}>
      {/* graticule */}
      <motion.circle cx={C} cy={C} r={288} fill="none" stroke="var(--color-line2)" strokeWidth={0.8} {...draw(0)} />
      <motion.g {...fade(0.35)}>
        {Array.from({ length: 120 }, (_, i) => {
          const d = i * 3, major = d % 30 === 0;
          const [x0, y0] = pt(288, d), [x1, y1] = pt(major ? 276 : 283, d);
          return <line key={i} x1={x0} y1={y0} x2={x1} y2={y1} stroke={major ? "var(--color-mute)" : "var(--color-line2)"} strokeWidth={major ? 1 : 0.6} />;
        })}
        {[0, 90, 180, 270].map((d) => {
          const [x, y] = pt(298, d);
          return <text key={d} x={x} y={y + 3} textAnchor="middle" className="mono" fontSize={9} fill="var(--color-dim)">{String(d).padStart(3, "0")}°</text>;
        })}
      </motion.g>

      {/* control-cycle orbit (lime): one orbit = 6000 cycles = 60 s at 100 Hz */}
      <circle cx={C} cy={C} r={262} fill="none" stroke="var(--color-line)" strokeWidth={3} />
      {Array.from({ length: 60 }, (_, i) => {
        const [x0, y0] = pt(258, i * 6), [x1, y1] = pt(266, i * 6);
        return <line key={i} x1={x0} y1={y0} x2={x1} y2={y1} stroke="var(--color-bg)" strokeWidth={1.2} />;
      })}
      {ctrlDeg != null && (
        <motion.path d={arc(262, 0, ctrlDeg)} fill="none" stroke="var(--color-lime)" strokeWidth={3} strokeLinecap="butt"
          {...(reduce ? {} : { initial: { pathLength: 0 }, animate: { pathLength: 1 }, transition: { duration: live ? 0.4 : 1.4, delay: live ? 0 : 0.5, ease } })} />
      )}

      {/* recorder sequence ring (ice): segments in record order, gaps/corruption coloured */}
      <circle cx={C} cy={C} r={236} fill="none" stroke="var(--color-line)" strokeWidth={8} strokeDasharray={segments ? undefined : "2 6"} />
      {segments && segments.length > 0 && (
        <motion.g {...fade(0.9)}>
          {(() => {
            const n = segments.length, span = 360 * segCover, step = span / n;
            // merge runs of equal status into single arcs (cheap to render)
            const out: ReactElement[] = [];
            let s0 = 0;
            for (let i = 1; i <= n; i++) {
              if (i === n || segments[i] !== segments[s0]) {
                const st = segments[s0];
                const a0 = s0 * step, a1 = Math.min(i * step, 359.9);
                const thin = st === "gap" || st === "crc" || st === "pair";
                out.push(<path key={s0} d={arc(236, a0, Math.max(a1, a0 + (thin ? 1.4 : 0.2)))} fill="none" stroke={COL[st]}
                  strokeWidth={thin ? 14 : 8} strokeOpacity={st === "ok" ? 0.85 : 1} />);
                s0 = i;
              }
            }
            return out;
          })()}
        </motion.g>
      )}

      {/* corona: recorder health by sector */}
      <motion.g {...fade(1.1)}>
        {sectors.map((s, i) => {
          const d = i * 5 + 2.5, len = s === "ok" ? 30 : s === "none" ? 8 : 18;
          const [x0, y0] = pt(160, d), [x1, y1] = pt(160 + len, d);
          return <line key={i} x1={x0} y1={y0} x2={x1} y2={y1} stroke={s === "ok" ? ig.c : COL[s]} strokeWidth={s === "ok" ? 1 : 2} strokeOpacity={s === "ok" ? 0.55 : 1} />;
        })}
      </motion.g>
      <motion.circle cx={C} cy={C} r={156} fill="none" stroke={ig.c} strokeWidth={integrity === "unknown" ? 0.8 : 1.6} {...draw(0.7)} />
      {/* the eclipsing disc, offset: the visible crescent carries the integrity colour */}
      <motion.circle cx={C + 9} cy={C - 4} r={150} fill="var(--color-bg)" stroke="var(--color-line)" strokeWidth={1}
        {...(reduce ? {} : { initial: { cx: C + 60, opacity: 0 }, animate: { cx: C + 9, opacity: 1 }, transition: { duration: 1.2, delay: 0.2, ease } })} />

      {/* sync marker: where the control loop is now (live) or ended (recorded) */}
      {ctrlDeg != null && (() => {
        const [x, y] = pt(262, ctrlDeg), [x2, y2] = pt(222, ctrlDeg), [lx, ly] = pt(312, ctrlDeg);
        return (
          <motion.g {...fade(1.4)}>
            <line x1={x} y1={y} x2={x2} y2={y2} stroke="var(--color-lime)" strokeWidth={1} />
            <circle cx={x} cy={y} r={5.5} fill="var(--color-bg)" stroke="var(--color-lime)" strokeWidth={1.6} />
            {live && !reduce && <circle cx={x} cy={y} r={5.5} fill="none" stroke="var(--color-lime)" className="breathe" strokeWidth={1} />}
            {annotations?.sync && <text x={lx} y={ly} textAnchor={ctrlDeg < 180 ? "start" : "end"} className="mono" fontSize={10} fill="var(--color-lime)">{annotations.sync}</text>}
          </motion.g>
        );
      })()}

      {/* annotations */}
      <motion.g {...fade(1.2)} className="mono" fontSize={10}>
        {annotations?.ctrl && <text x={C} y={C - 274} textAnchor="middle" fill="var(--color-lime)" letterSpacing="0.12em">{annotations.ctrl}</text>}
        {/* below the corona (r <= 190) and inside the recorder ring: at y = C+196 the ring is at |x| >= 124 */}
        {annotations?.rec && <text x={C} y={C + 196} textAnchor="middle" fill="var(--color-ice)" fontSize={9} letterSpacing="0.1em">{annotations.rec}</text>}
      </motion.g>

      {/* centre readout */}
      <motion.g {...fade(1.0)}>
        <text x={C + 9} y={C - 34} textAnchor="middle" className="mono" fontSize={10} letterSpacing="0.16em" fill="var(--color-mute)">{centre.label}</text>
        <text x={C + 9} y={C + 18} textAnchor="middle" className="display" fontSize={64} fill="var(--color-ink)">{centre.value}</text>
        {centre.sub && <text x={C + 9} y={C + 44} textAnchor="middle" className="mono" fontSize={10} fill="var(--color-mute)">{centre.sub}</text>}
        <text x={C + 9} y={C + 76} textAnchor="middle" className="mono" fontSize={9.5} letterSpacing="0.14em" fill={ig.c}>{ig.t}</text>
      </motion.g>
    </svg>
  );
}
