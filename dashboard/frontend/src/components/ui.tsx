import { type ReactNode, useState } from "react";
import { motion } from "motion/react";
import type { Source } from "../api";

export const fmt = {
  n: (v: unknown, d = 0) => (typeof v === "number" && isFinite(v) ? v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—"),
  ms: (v: unknown, d = 3) => (typeof v === "number" && isFinite(v) ? v.toFixed(d) + " ms" : "—"),
  pct: (v: unknown, d = 3) => (typeof v === "number" && isFinite(v) ? v.toFixed(d) + " %" : "—"),
  rad: (v: unknown) => (typeof v === "number" && isFinite(v) ? (v >= 0 ? "+" : "") + v.toFixed(4) : "—"),
  bytes: (v: number) => (v > 1e6 ? (v / 1e6).toFixed(2) + " MB" : v > 1e3 ? (v / 1e3).toFixed(1) + " kB" : v + " B"),
  time: (iso?: string | null) => (iso ? iso.replace("T", " ").replace(/\+00:00$|Z$/, "Z").slice(0, 20) : "—"),
  ago: (ms: number | null) => (ms == null ? "—" : ms < 1500 ? "just now" : Math.round(ms / 1000) + " s ago"),
};

const SRC: Record<Source, { c: string; label: string; hint: string }> = {
  LIVE: { c: "text-lime", label: "LIVE", hint: "received from a running system now" },
  RECORDED: { c: "text-ice", label: "RECORDED", hint: "loaded from previously generated evidence" },
  GENERATED: { c: "text-ice", label: "GENERATED", hint: "produced by a dashboard job from existing tools" },
  OFFLINE: { c: "text-mute", label: "OFFLINE", hint: "nothing is currently running" },
  ERROR: { c: "text-red", label: "ERROR", hint: "data could not be read or validated" },
};

/** The provenance stamp: every data view shows its source, file and time. */
export function SourceTag({ src, path, at, className = "" }: { src: Source; path?: string | null; at?: string | number | null; className?: string }) {
  const s = SRC[src] ?? SRC.ERROR;
  const t = typeof at === "number" ? new Date(at).toISOString().slice(11, 19) + "Z" : at ? fmt.time(at) : null;
  return (
    <div className={"mono flex items-center gap-2 text-[10.5px] tracking-[0.08em] " + className} title={s.hint}>
      <span className={"inline-flex items-center gap-1.5 " + s.c}>
        <Glyph src={src} />
        {s.label}
      </span>
      {path && <span className="truncate text-mute normal-case" title={path}>{path}</span>}
      {t && <span className="shrink-0 whitespace-nowrap text-dim">· {t}</span>}
    </div>
  );
}

function Glyph({ src }: { src: Source }) {
  if (src === "LIVE") return <span className="breathe inline-block h-1.5 w-1.5 rounded-full bg-lime" />;
  if (src === "RECORDED" || src === "GENERATED") return <span className="inline-block h-1.5 w-1.5 bg-ice" />;
  if (src === "ERROR") return <span className="inline-block h-1.5 w-1.5 rotate-45 bg-red" />;
  return <span className="inline-block h-1.5 w-1.5 rounded-full border border-mute" />;
}

/** A labelled telemetry value. `hint` explains the metric (tooltip + focusable). */
export function Field({ k, v, unit, hint, tone, big }: { k: string; v: ReactNode; unit?: string; hint?: string; tone?: "ok" | "warn" | "bad" | "ice" | "mute"; big?: boolean }) {
  const c = { ok: "text-lime", warn: "text-amber", bad: "text-red", ice: "text-ice", mute: "text-mute" }[tone ?? "mute"] ?? "";
  return (
    <div className="group flex min-w-0 flex-col gap-1" tabIndex={hint ? 0 : undefined} title={hint}>
      <span className="eyebrow flex items-center gap-1.5">{k}{hint && <span aria-hidden className="inline-block h-[5px] w-[5px] rounded-full border border-dim group-hover:border-mute group-focus:border-lime" />}</span>
      <span className={"mono leading-none " + (big ? "text-[26px] " : "text-[15px] ") + (tone ? c : "text-ink")}>
        {v}{unit && <span className="ml-1 text-[0.6em] text-mute">{unit}</span>}
      </span>
    </div>
  );
}

export function Check({ ok, label, na }: { ok: boolean | null | undefined; label?: string; na?: string }) {
  if (ok == null) return <span className="mono text-[11px] text-dim">{na ?? "n/a"}{label ? " " + label : ""}</span>;
  return (
    <span className={"mono inline-flex items-center gap-1.5 text-[11px] " + (ok ? "text-lime" : "text-red")}>
      <svg width="9" height="9" viewBox="0 0 10 10" aria-hidden>
        {ok ? <path d="M1 5.5 4 8.5 9 1.5" fill="none" stroke="currentColor" strokeWidth="1.6" /> : <path d="M1.5 1.5l7 7M8.5 1.5l-7 7" stroke="currentColor" strokeWidth="1.6" />}
      </svg>
      {label ?? (ok ? "PASS" : "FAIL")}
    </span>
  );
}

export function Section({ index, title, kicker, right, children }: { index: string; title: string; kicker?: string; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="border-t hair pt-6">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div className="flex items-baseline gap-4">
          <span className="mono text-[11px] text-dim">{index}</span>
          <h2 className="display text-[34px] leading-none text-ink">{title}</h2>
          {kicker && <span className="eyebrow hidden md:inline">{kicker}</span>}
        </div>
        {right}
      </header>
      {children}
    </section>
  );
}

export function Btn({ children, onClick, disabled, tone = "ink", title }: { children: ReactNode; onClick?: () => void; disabled?: boolean; tone?: "ink" | "lime" | "red"; title?: string }) {
  const c = { ink: "border-line2 text-ink hover:border-ink", lime: "border-lime/60 text-lime hover:bg-lime/10", red: "border-red/60 text-red hover:bg-red/10" }[tone];
  return (
    <motion.button whileTap={{ scale: 0.97 }} transition={{ type: "spring", stiffness: 600, damping: 30 }} title={title}
      onClick={onClick} disabled={disabled}
      className={"mono border px-3 py-1.5 text-[11px] uppercase tracking-[0.12em] transition-colors disabled:cursor-not-allowed disabled:opacity-35 " + c}>
      {children}
    </motion.button>
  );
}

export function Seg<T extends string>({ value, options, onChange }: { value: T; options: { v: T; label: string; title?: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="mono inline-flex border hair text-[11px]" role="tablist">
      {options.map((o) => (
        <button key={o.v} role="tab" aria-selected={o.v === value} title={o.title} onClick={() => onChange(o.v)}
          className={"relative px-3 py-1.5 tracking-[0.08em] transition-colors " + (o.v === value ? "text-bg" : "text-mute hover:text-ink")}>
          {o.v === value && <motion.span layoutId={"seg-" + options.map((x) => x.v).join("")} className="absolute inset-0 bg-ink" transition={{ type: "spring", stiffness: 500, damping: 38 }} />}
          <span className="relative">{o.label}</span>
        </button>
      ))}
    </div>
  );
}

export function StateBlock({ kind, title, children }: { kind: "loading" | "empty" | "offline" | "error"; title: string; children?: ReactNode }) {
  const c = { loading: "text-mute", empty: "text-mute", offline: "text-mute", error: "text-red" }[kind];
  return (
    <div className={"flex min-h-[120px] flex-col justify-center gap-2 border border-dashed hair p-6 " + c} role={kind === "error" ? "alert" : "status"}>
      <span className="eyebrow flex items-center gap-2" style={{ color: "inherit" }}>
        {kind === "loading" && <span className="breathe inline-block h-1.5 w-1.5 rounded-full bg-current" />}
        {title}
      </span>
      {children && <div className="text-[13px] leading-relaxed text-mute">{children}</div>}
    </div>
  );
}

export function Explain({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="text-[12.5px] leading-relaxed text-mute">
      <button className="eyebrow hover:text-ink" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "− why it matters" : "+ why it matters"}</button>
      {open && <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} className="mt-2 max-w-[62ch]">{children}</motion.div>}
    </div>
  );
}

export function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="mono grid grid-cols-[minmax(110px,auto)_1fr] gap-x-6 gap-y-1.5 text-[12px]">
      {rows.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-mute">{k}</dt>
          <dd className="min-w-0 break-words text-ink">{v}</dd>
        </div>
      ))}
    </dl>
  );
}
