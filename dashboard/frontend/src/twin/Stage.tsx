// Fixed stage that holds the one persistent canvas. Its frame changes with the module: full-bleed (Mission, Lab) or a
// docked column next to data-heavy modules. The canvas never remounts, so meshes and GPU buffers are created once.
import { PRESETS, TwinCanvas, useMeshBytes, useModel, type Layout } from "./Scene";
import { usePose, useView, view, type Preset } from "./store";
import { fmt } from "../components/ui";
import { useTwinSample } from "./Transport";
import { useLiveFeed } from "./live";
import { replay } from "./replay";

export function Stage({ layout }: { layout: Layout }) {
  const { model, error } = useModel();
  const bytes = useMeshBytes();
  const total = model ? Object.values(model.meshes).reduce((a, m) => a + m.bytes, 0) : 0;
  const frame = layout === "dock"
    ? "fixed right-0 top-[52px] bottom-0 hidden w-[30vw] border-l hair min-[1500px]:block"
    : "fixed inset-0";
  return (
    <div className={frame + " z-0 bg-[var(--stage-bg)]"} data-layout={layout} id="twin-stage">
      {model && <TwinCanvas layout={layout} model={model} />}
      {/* vignette: keeps overlay text legible at the edges, costs nothing */}
      <div className="pointer-events-none absolute inset-0" style={{ background: layout === "dock"
        ? "linear-gradient(to bottom, rgb(var(--stage-rgb) / 0.0) 70%, rgb(var(--stage-rgb) / 0.9))"
        : "radial-gradient(ellipse 70% 62% at 50% 52%, transparent 40%, rgb(var(--stage-rgb) / 0.72) 100%)" }} />
      {layout === "dock" && model && (
        <div className="absolute inset-x-0 bottom-0 flex flex-col gap-2 p-4">
          <DockSample />
          <ViewBar compact />
          <PoseCaption />
        </div>
      )}
      {error && (
        <div className="absolute inset-0 flex items-center justify-center" role="alert">
          <p className="mono max-w-[48ch] text-center text-[11.5px] text-red">3D model unavailable — {error}.<br /><span className="text-mute">The twin is built from the adapter's /api/model/so101; nothing is shown in its place.</span></p>
        </div>
      )}
      {model && total > 0 && bytes < total && (
        <div className="mono absolute bottom-[46%] left-1/2 -translate-x-1/2 text-[10.5px] text-mute" role="status">
          loading SO-101 meshes · {fmt.bytes(bytes)} / {fmt.bytes(total)}
        </div>
      )}
    </div>
  );
}

/** Camera presets, reset and overlays. Rendered inside the module overlay so it sits where the layout wants it. */
export function ViewBar({ compact = false }: { compact?: boolean }) {
  const v = useView();
  const keys = Object.keys(PRESETS) as Preset[];
  return (
    <div className="mono pointer-events-auto flex flex-wrap items-center gap-1 text-[10.5px]" role="toolbar" aria-label="3D view">
      {keys.map((k) => (
        <button key={k} onClick={() => view.fly(k)} aria-pressed={v.preset === k}
          className={"h-7 border px-2 tracking-[0.06em] transition-colors " + (v.preset === k ? "border-ink/60 text-ink" : "border-transparent text-mute hover:text-ink")}>
          {PRESETS[k].label}
        </button>
      ))}
      <button onClick={() => view.fly(v.preset)} className="h-7 px-2 text-mute hover:text-ink" title="reset the camera to the selected view">reset</button>
      {!compact && <>
        <span className="mx-1 h-4 w-px bg-line2" />
        <Toggle on={v.ghost} onClick={() => view.set({ ghost: !v.ghost })} label="target ghost" title="translucent arm at the observation's scripted target" />
        <Toggle on={v.frames} onClick={() => view.set({ frames: !v.frames })} label="joint dials" title="joint axes with their ctrlrange arcs" />
      </>}
    </div>
  );
}
function Toggle({ on, onClick, label, title }: { on: boolean; onClick: () => void; label: string; title: string }) {
  return (
    <button onClick={onClick} aria-pressed={on} title={title} className={"flex h-7 items-center gap-1.5 px-2 " + (on ? "text-ice" : "text-mute hover:text-ink")}>
      <span className={"inline-block h-2 w-2 border " + (on ? "border-ice bg-ice/40" : "border-mute")} />{label}
    </button>
  );
}

function DockSample() {
  const P = usePose();
  const s = useTwinSample();
  const F = useLiveFeed();
  if (P.mode === "LIVE") return <p className="mono text-[10.5px] text-mute">sim step <span className="text-ice">{fmt.n(F.data?.state?.sim_step)}</span> · cycle <span className="text-lime">{fmt.n(F.data?.cmd?.cycle)}</span></p>;
  if (!s) return null;
  return (
    <div className="mono flex flex-wrap items-center gap-x-3 text-[10.5px] text-mute">
      <button onClick={replay.toggle} className="border border-line2 px-1.5 py-0.5 text-ink hover:border-ink" aria-label="play or pause the replay">{replay.get().playing ? "pause" : "play"}</button>
      <span>{s.kind === "rec" ? "record" : "sample"} <span className="text-ink">#{s.k}</span></span>
      <span>cycle <span className="text-lime">{s.cycle ?? "—"}</span></span>
      <span>step <span className="text-ice">{s.step}</span></span>
    </div>
  );
}

/** One-line provenance of what the arm is showing right now. */
export function PoseCaption({ className = "" }: { className?: string }) {
  const P = usePose();
  const tone = P.mode === "LIVE" ? (P.stale ? "text-amber" : "text-lime") : P.mode === "REPLAY" ? "text-ice" : "text-mute";
  const tag = P.mode === "LIVE" ? (P.stale ? "LIVE · STALE" : "LIVE") : P.mode === "REPLAY" ? "RECORDED" : "NO POSE";
  return (
    <p className={"mono truncate text-[10px] " + className} title={P.label}>
      <span className={tone}>{tag}</span> <span className="text-dim">· {P.label || "no live telemetry and no recorded trajectory loaded"}</span>
    </p>
  );
}
