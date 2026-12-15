// Small bespoke SVG charts (no chart library): crisp hairlines, tabular labels, real values on hover.
// Charts are drawn in real pixels of their container (ResizeObserver), so text never scales with the page width.
import { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "motion/react";

function useWidth(fallback = 760) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(320, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export interface Series { id: string; color: string; values: number[]; dash?: string; label?: string; width?: number }

/** Line chart with optional log-y; hover shows the nearest x and all series values. */
export function Lines({ x, series, height = 220, logY = false, xLabel, yLabel, xMax, yMin, refs = [], fmtY = (v) => v.toFixed(3) }:
  { x: number[]; series: Series[]; height?: number; logY?: boolean; xLabel?: string; yLabel?: string; xMax?: number; yMin?: number;
    refs?: { x: number; label: string; color?: string }[]; fmtY?: (v: number) => string }) {
  const [box, W] = useWidth();
  const H = height, L = 52, R = 12, T = 10, B = 30;
  const [hx, setHx] = useState<number | null>(null);
  const xm = xMax ?? Math.max(...x);
  const x0 = Math.min(...x);
  const vals = series.flatMap((s) => s.values).filter((v) => isFinite(v) && (!logY || v > 0));
  const ymin = logY ? Math.max(yMin ?? 1e-5, Math.min(...vals)) : yMin ?? Math.min(...vals);
  const ymax = Math.max(...vals);
  const fy = (v: number) => {
    if (logY) { const a = Math.log10(ymin), b = Math.log10(ymax); return T + (H - T - B) * (1 - (Math.log10(Math.max(v, ymin)) - a) / (b - a || 1)); }
    return T + (H - T - B) * (1 - (v - ymin) / (ymax - ymin || 1));
  };
  const fx = (v: number) => L + (W - L - R) * ((v - x0) / (xm - x0 || 1));
  const paths = useMemo(() => series.map((s) => {
    let d = "";
    s.values.forEach((v, i) => {
      if (x[i] > xm || !isFinite(v) || (logY && v <= 0)) return;
      d += (d ? "L" : "M") + fx(x[i]).toFixed(1) + " " + fy(v).toFixed(1);
    });
    return d;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [series, x, xm, ymin, ymax, logY, W]);
  const yt = logY ? Array.from({ length: Math.floor(Math.log10(ymax)) - Math.ceil(Math.log10(ymin)) + 1 }, (_, i) => 10 ** (Math.ceil(Math.log10(ymin)) + i))
    : [ymin, (ymin + ymax) / 2, ymax];
  const xt = Array.from({ length: 7 }, (_, i) => x0 + ((xm - x0) * i) / 6);
  const hi = hx == null ? null : x.reduce((b, v, i) => (Math.abs(v - hx) < Math.abs(x[b] - hx) ? i : b), 0);
  return (
    <div className="relative" ref={box}>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="block max-w-full" onMouseLeave={() => setHx(null)}
        onMouseMove={(e) => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); const px = ((e.clientX - r.left) / r.width) * W; setHx(x0 + ((px - L) / (W - L - R)) * (xm - x0)); }}>
        {yt.map((v, i) => (
          <g key={i}><line x1={L} x2={W - R} y1={fy(v)} y2={fy(v)} stroke="var(--color-line)" />
            <text x={L - 6} y={fy(v) + 3} textAnchor="end" className="mono" fontSize={9} fill="var(--color-mute)">{logY ? v.toExponential(0) : fmtY(v)}</text></g>
        ))}
        {xt.map((v, i) => <text key={i} x={fx(v)} y={H - 12} textAnchor="middle" className="mono" fontSize={9} fill="var(--color-mute)">{v.toFixed(1)}</text>)}
        {refs.map((r) => (
          <g key={r.label}><line x1={fx(r.x)} x2={fx(r.x)} y1={T} y2={H - B} stroke={r.color ?? "var(--color-line2)"} strokeDasharray="3 3" />
            <text x={fx(r.x) + 4} y={T + 9} className="mono" fontSize={9} fill={r.color ?? "var(--color-mute)"}>{r.label}</text></g>
        ))}
        {paths.map((d, i) => (
          <motion.path key={series[i].id} d={d} fill="none" stroke={series[i].color} strokeWidth={series[i].width ?? 1.2} strokeDasharray={series[i].dash}
            initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: 1 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }} />
        ))}
        {hi != null && <line x1={fx(x[hi])} x2={fx(x[hi])} y1={T} y2={H - B} stroke="var(--color-mute)" strokeWidth={0.6} />}
        {xLabel && <text x={W - R} y={H - 1} textAnchor="end" className="mono" fontSize={9} fill="var(--color-dim)">{xLabel}</text>}
        {yLabel && <text x={2} y={T + 2} className="mono" fontSize={9} fill="var(--color-dim)" transform={`rotate(-90 8 ${H / 2})`}>{yLabel}</text>}
      </svg>
      {hi != null && (
        <div className="mono pointer-events-none absolute right-2 top-1 border hair bg-bg2/95 px-2 py-1 text-[10.5px]">
          <div className="text-mute">x = {x[hi].toFixed(2)}</div>
          {series.map((s) => <div key={s.id} style={{ color: s.color }}>{s.label ?? s.id}: {isFinite(s.values[hi]) ? (logY ? s.values[hi].toExponential(2) : fmtY(s.values[hi])) : "—"}</div>)}
        </div>
      )}
    </div>
  );
}

/** Strip plot: one dot per run per group, mean as a bar. Used for repeatability across the 3 runs. */
export function Strip({ groups, fmt = (v) => v.toFixed(3), unit, height = 150 }:
  { groups: { id: string; label: string; color: string; values: { v: number; title: string }[] }[]; fmt?: (v: number) => string; unit?: string; height?: number }) {
  const [box, W] = useWidth();
  const H = height, L = 52, R = 12, T = 12, B = 26;
  const all = groups.flatMap((g) => g.values.map((x) => x.v));
  const lo = Math.min(0, ...all), hi = Math.max(...all) * 1.12 || 1;
  const fy = (v: number) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const gw = (W - L - R) / groups.length;
  return (
    <div ref={box}>
    <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="block max-w-full">
      {[lo, (lo + hi) / 2, hi].map((v, i) => (
        <g key={i}><line x1={L} x2={W - R} y1={fy(v)} y2={fy(v)} stroke="var(--color-line)" />
          <text x={L - 6} y={fy(v) + 3} textAnchor="end" className="mono" fontSize={9} fill="var(--color-mute)">{fmt(v)}</text></g>
      ))}
      {groups.map((g, gi) => {
        const cx = L + gw * gi + gw / 2;
        const m = g.values.reduce((a, b) => a + b.v, 0) / (g.values.length || 1);
        return (
          <g key={g.id}>
            <line x1={cx - gw * 0.28} x2={cx + gw * 0.28} y1={fy(m)} y2={fy(m)} stroke={g.color} strokeWidth={2} />
            <text x={cx} y={fy(m) - 9} textAnchor="middle" className="mono" fontSize={9.5} fill={g.color}>{fmt(m)}</text>
            {g.values.map((x, i) => (
              <motion.circle key={i} cx={cx - gw * 0.16 + i * gw * 0.16} cy={fy(x.v)} r={4} fill="var(--color-bg)" stroke={g.color} strokeWidth={1.5}
                initial={{ opacity: 0, scale: 0.4 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.05 * i + 0.1 * gi }}>
                <title>{x.title}: {fmt(x.v)}{unit ? " " + unit : ""}</title>
              </motion.circle>
            ))}
            <text x={cx} y={H - 8} textAnchor="middle" className="mono" fontSize={9.5} fill="var(--color-mute)">{g.label}</text>
          </g>
        );
      })}
    </svg>
    </div>
  );
}

/** Histogram bars on shared bins (log counts). */
export function Hist({ bins, series, height = 180 }: { bins: number[]; series: { id: string; color: string; counts: number[] }[]; height?: number }) {
  const [box, W] = useWidth();
  const H = height, L = 52, R = 12, T = 8, B = 26;
  const mx = Math.max(1, ...series.flatMap((s) => s.counts));
  const fy = (c: number) => (c <= 0 ? H - B : T + (H - T - B) * (1 - Math.log10(c + 1) / Math.log10(mx + 1)));
  const bw = (W - L - R) / (bins.length - 1);
  return (
    <div ref={box}>
    <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="block max-w-full">
      {[1, 10, 100, 1000, 10000].filter((v) => v <= mx).map((v) => (
        <g key={v}><line x1={L} x2={W - R} y1={fy(v)} y2={fy(v)} stroke="var(--color-line)" />
          <text x={L - 6} y={fy(v) + 3} textAnchor="end" className="mono" fontSize={9} fill="var(--color-mute)">{v}</text></g>
      ))}
      {series.map((s, si) => (
        <path key={s.id} fill="none" stroke={s.color} strokeWidth={1.2} opacity={0.95}
          d={s.counts.map((c, i) => `${i ? "L" : "M"}${(L + i * bw + (si ? 0.5 : 0)).toFixed(1)} ${fy(c).toFixed(1)} L${(L + (i + 1) * bw).toFixed(1)} ${fy(c).toFixed(1)}`).join(" ")} />
      ))}
      {bins.filter((_, i) => i % 8 === 0).map((b) => (
        <text key={b} x={L + (b / bins[bins.length - 1]) * (W - L - R)} y={H - 10} textAnchor="middle" className="mono" fontSize={9} fill="var(--color-mute)">{b}</text>
      ))}
      <text x={W - R} y={H - 1} textAnchor="end" className="mono" fontSize={9} fill="var(--color-dim)">loop period (ms) · counts log scale</text>
    </svg>
    </div>
  );
}

/** Compact sparkline of the last N loop periods (live). */
export function Spark({ values, refV = 10, height = 46, color = "var(--color-lime)" }: { values: number[]; refV?: number; height?: number; color?: string }) {
  if (!values.length) return null;
  const ref = refV;
  const W = 300, H = height, lo = Math.min(ref - 1, ...values), hi = Math.max(ref + 1, ...values);
  const fy = (v: number) => 2 + (H - 4) * (1 - (v - lo) / (hi - lo));
  const d = values.map((v, i) => `${i ? "L" : "M"}${((i / (values.length - 1 || 1)) * W).toFixed(1)} ${fy(v).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" preserveAspectRatio="none">
      <line x1={0} x2={W} y1={fy(ref)} y2={fy(ref)} stroke="var(--color-line2)" strokeDasharray="2 3" />
      <path d={d} fill="none" stroke={color} strokeWidth={1} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
