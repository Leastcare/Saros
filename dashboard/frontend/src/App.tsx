import { createContext, lazy, Suspense, useContext, useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useApi, type Q } from "./api";
import type { Status } from "./types";
import { StateBlock } from "./components/ui";
// three.js + the twin load as a separate chunk so the shell and data appear before the 3D stage is ready
const Stage = lazy(() => import("./twin/Stage").then((m) => ({ default: m.Stage })));
import type { Layout } from "./twin/Scene";
import { useLiveTwin } from "./twin/live";
import { replay, useReplay } from "./twin/replay";
import { pose, useView, view } from "./twin/store";
import { theme, useTheme } from "./theme";
import Splash from "./Splash";

const Overview = lazy(() => import("./modules/Overview"));
const Robot = lazy(() => import("./modules/Robot"));
const Recorder = lazy(() => import("./modules/Recorder"));
const Dataset = lazy(() => import("./modules/Dataset"));
const Bench = lazy(() => import("./modules/Bench"));

export const STATIONS = [
  { id: "mission", n: "01", label: "Mission Control", short: "Mission", C: Overview, layout: "stage" as Layout, preset: "hero" as const },
  { id: "arm", n: "02", label: "Robot Lab", short: "Robot", C: Robot, layout: "lab" as Layout, preset: "side" as const },
  { id: "recorder", n: "03", label: "Recorder", short: "Recorder", C: Recorder, layout: "dock" as Layout, preset: "hero" as const },
  { id: "dataset", n: "04", label: "Dataset", short: "Dataset", C: Dataset, layout: "dock" as Layout, preset: "hero" as const },
  { id: "lab", n: "05", label: "Benchmark", short: "Bench", C: Bench, layout: "dock" as Layout, preset: "hero" as const },
] as const;
type StationId = (typeof STATIONS)[number]["id"];

interface Ctx { status: Q<Status>; go: (id: StationId, q?: Record<string, string>) => void; query: URLSearchParams; live: boolean; readOnly: boolean }
/** Shown wherever an operation is disabled in the public demo (the backend refuses it regardless). */
export const READ_ONLY_NOTE = "Public read-only demo: running processes, jobs and fault injection is disabled. Everything shown is packaged, recorded evidence or pre-generated results.";
const SysCtx = createContext<Ctx | null>(null);
export const useSys = () => useContext(SysCtx)!;

function parseHash(): { id: StationId; query: URLSearchParams } {
  const h = location.hash.replace(/^#\/?/, "");
  const [p, q] = h.split("?");
  const id = (STATIONS.find((s) => s.id === p)?.id ?? "mission") as StationId;
  return { id, query: new URLSearchParams(q ?? "") };
}
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export default function App() {
  const [route, setRoute] = useState(parseHash);
  const status = useApi<Status>("/status", undefined, 2000);
  const v = useView();
  const R = useReplay();
  useEffect(() => {
    const f = () => setRoute(parseHash());
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t && (t.tagName === "INPUT" || t.tagName === "SELECT" || t.tagName === "TEXTAREA") || e.metaKey || e.ctrlKey || e.altKey) return;
      const i = Number(e.key) - 1;
      if (i >= 0 && i < STATIONS.length) location.hash = "#/" + STATIONS[i].id;
      if (e.key === " " && (t?.tagName === "BODY" || t?.getAttribute("role") === "slider") && !live) { e.preventDefault(); replay.toggle(); }
    };
    addEventListener("keydown", k);
    return () => removeEventListener("keydown", k);
  });

  // who drives the twin: live telemetry when the adapter sees a running simulator (unless the user chose replay),
  // otherwise the replay engine over a recorded trajectory
  // after a live session ends the twin keeps holding the last live sample (stale) until the user switches to replay
  const statusLive = status.data?.mode === "LIVE";
  const [hadLive, setHadLive] = useState(false);
  useEffect(() => { if (statusLive) setHadLive(true); }, [statusLive]);
  useEffect(() => { if (v.driver === "REPLAY") setHadLive(false); }, [v.driver]);
  const live = v.driver === "AUTO" && (statusLive || hadLive);
  useLiveTwin(live);
  useEffect(() => { replay.own(!live); if (!live && pose.get().mode === "LIVE") pose.set({ mode: "NONE", q: null, target: null, label: "" }); }, [live]);
  // default replay subject: the most recent recorded run's recorder file (autoplays unless reduced motion is requested)
  const latest = status.data?.latest_recorded?.recording;
  useEffect(() => { if (!live && latest && !replay.get().src) replay.load("rec", latest, { at: 330, play: !reduced() }); /* 330 = inside the first scripted waypoint move */ }, [live, latest]);

  const readOnly = !!status.data?.deployment?.read_only;
  const ctx = useMemo<Ctx>(() => ({
    status, query: route.query, live, readOnly,
    go: (id, q) => { location.hash = "#/" + id + (q ? "?" + new URLSearchParams(q).toString() : ""); },
  }), [status, route, live, readOnly]);
  const st = STATIONS.find((s) => s.id === route.id)!;
  useEffect(() => { view.fly(st.preset); }, [st.preset, st.id]);
  const docked = st.layout === "dock";
  const mode = status.error ? "ERROR" : live ? (statusLive ? "LIVE" : "LIVE · ENDED") : R.traj ? "RECORDED" : status.data ? "OFFLINE" : "…";
  return (
    <SysCtx.Provider value={ctx}>
      <Splash />
      <Suspense fallback={null}><Stage layout={st.layout} /></Suspense>
      <TopBar active={route.id} mode={mode} />
      <AnimatePresence mode="wait">
        <motion.main key={route.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}
          className={"relative z-10 " + (docked ? "min-h-screen bg-bg pt-[52px] min-[1500px]:mr-[30vw]" : "pointer-events-none [&>*]:pointer-events-auto [&>.pointer-events-none]:pointer-events-none")}>
          <Suspense fallback={<div className="px-8 pt-24"><StateBlock kind="loading" title={"loading " + st.label} /></div>}>
            {docked ? <div className="mx-auto max-w-[1280px] px-6 pb-20 pt-10 lg:px-10"><st.C /></div> : <st.C />}
          </Suspense>
          <footer className={"relative border-t hair bg-bg px-6 py-5 lg:px-10"}>
            <p className="mono max-w-[1200px] text-[10.5px] leading-relaxed text-dim">
              SAROS · digital twin — read-only over SAROS outputs; it never talks to the QNX control loop. The 3D arm is the MuJoCo Menagerie SO-101
              model the simulator runs, posed only from logged or recorded joint values. QNX timing comes from QEMU TCG emulation under WSL2.
              No physical robot or physical QNX hardware was used.
            </p>
          </footer>
        </motion.main>
      </AnimatePresence>
    </SysCtx.Provider>
  );
}

function Clock() {
  const [t, setT] = useState(() => new Date());
  useEffect(() => { const i = setInterval(() => setT(new Date()), 1000); return () => clearInterval(i); }, []);
  return <span>{t.toISOString().slice(11, 19)} UTC</span>;
}

function ThemeToggle() {
  const t = useTheme();
  const light = t === "light";
  return (
    <button onClick={theme.toggle} aria-pressed={light} data-testid="theme-toggle"
      aria-label={light ? "Switch to dark theme" : "Switch to light theme"} title={light ? "Dark theme" : "Light theme (Sage & Graphite)"}
      className="flex h-7 w-7 items-center justify-center border border-line2 text-mute transition-colors hover:border-ink hover:text-ink">
      {light ? (
        <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden><path d="M13.5 9.6A5.6 5.6 0 0 1 6.4 2.5a5.6 5.6 0 1 0 7.1 7.1Z" fill="none" stroke="currentColor" strokeWidth="1.4" /></svg>
      ) : (
        <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden><circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" strokeWidth="1.4" />
          <path d="M8 1v2M8 13v2M1 8h2M13 8h2M3 3l1.4 1.4M11.6 11.6 13 13M3 13l1.4-1.4M11.6 4.4 13 3" stroke="currentColor" strokeWidth="1.4" /></svg>
      )}
    </button>
  );
}

function TopBar({ active, mode }: { active: StationId; mode: string }) {
  const { status } = useSys();
  const s = status.data;
  const col = mode === "LIVE" ? "text-lime border-lime/50" : mode === "LIVE · ENDED" ? "text-amber border-amber/50" : mode === "ERROR" ? "text-red border-red/50" : mode === "RECORDED" ? "text-ice border-ice/40" : "text-mute border-line2";
  return (
    <header className="fixed inset-x-0 top-0 z-30 h-[52px] border-b hair bg-gradient-to-b from-bg/95 to-bg/70">
      <div className="flex h-full items-center gap-5 px-5 lg:px-8">
        <a href="#/mission" className="flex shrink-0 items-baseline gap-2.5" aria-label="SAROS mission control">
          <span className="display text-[25px] leading-none tracking-tight">SAROS</span>
          <span className="eyebrow hidden xl:inline">SO-101 digital twin</span>
        </a>
        <nav aria-label="Modules" className="min-w-0 flex-1">
          <ul className="flex items-center justify-center gap-0.5 lg:gap-2">
            {STATIONS.map((x, i) => {
              const on = x.id === active;
              return (
                <li key={x.id}>
                  <a href={"#/" + x.id} aria-current={on ? "page" : undefined} title={`${x.label} · key ${i + 1}`}
                    className={"relative flex items-baseline gap-1.5 px-2 py-2 text-[12.5px] tracking-tight transition-colors lg:px-3 " + (on ? "text-ink" : "text-mute hover:text-ink")}>
                    <span className="mono text-[9.5px] text-dim">{x.n}</span>
                    <span className="hidden md:inline">{x.label}</span><span className="md:hidden">{x.short}</span>
                    {on && <motion.span layoutId="nav-on" className="absolute inset-x-2 -bottom-[7px] h-[2px] bg-lime lg:inset-x-3" transition={{ type: "spring", stiffness: 380, damping: 32 }} />}
                  </a>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="mono flex shrink-0 items-center gap-4 text-[10.5px] tracking-[0.08em]">
          <span className={"flex items-center gap-1.5 border px-2 py-1 " + col} title={status.error ?? "what the twin is showing: LIVE telemetry, RECORDED evidence, or OFFLINE"} data-testid="mode-stamp">
            <span className={"inline-block h-1.5 w-1.5 " + (mode === "LIVE" ? "breathe rounded-full bg-lime" : mode === "ERROR" ? "rotate-45 bg-red" : mode === "RECORDED" ? "bg-ice" : "rounded-full border border-mute")} />
            {mode}
          </span>
          {s?.deployment?.read_only && <span className="border border-amber/50 px-2 py-1 text-amber" title={READ_ONLY_NOTE} data-testid="demo-stamp">PUBLIC DEMO · READ-ONLY</span>}
          {s && <span className="hidden text-mute 2xl:inline">{s.catalog.runs} runs · {s.catalog.recordings} recordings</span>}
          <ThemeToggle />
          <span className="hidden text-mute lg:inline"><Clock /></span>
        </div>
      </div>
    </header>
  );
}
