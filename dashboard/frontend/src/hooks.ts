// Shared data hooks: which run/recording a module looks at, and how its state maps onto the Eclipse.
import { useMemo } from "react";
import { useApi } from "./api";
import type { SegStatus } from "./components/Eclipse";
import type { LiveTelemetry, RecSummary, Run, Status } from "./types";

export function useRuns() {
  return useApi<{ source: string; runs: Run[] }>("/runs", undefined, 15000);
}

export function useLive(status: Status | null) {
  return useApi<LiveTelemetry>(status?.mode === "LIVE" ? "/live/telemetry" : null, undefined, 1000);
}

/** Recorder timeline bins -> Eclipse segments (worst status wins). */
export function segmentsOf(rec: RecSummary | null): SegStatus[] | null {
  if (!rec) return null;
  return rec.timeline.map((b) => (b.crc || b.nonfinite ? "crc" : b.pair ? "pair" : b.gap ? "gap" : b.ok ? "ok" : "none"));
}

export function integrityOf(rec: RecSummary | null): "pass" | "gaps" | "fail" | "unknown" {
  if (!rec) return "unknown";
  const c = rec.counts;
  if (!rec.file_gate.ok || c.crc_fail || c.pairing_fail || c.nonfinite) return "fail";
  if (c.missing) return "gaps";
  return "pass";
}

export function useRecSummary(id: string | null | undefined) {
  return useApi<RecSummary>(id ? "/recordings/summary" : null, id ? { id } : undefined);
}

export function platformLabel(p?: string) {
  return { qnx: "QNX · saros-ctrl (QEMU TCG)", linux_python: "Linux · py_ctrl baseline", host_fake_ctrl: "Host · fake_ctrl stand-in" }[p ?? ""] ?? (p ?? "unknown");
}

export function useMemoRuns(runs: Run[] | undefined) {
  return useMemo(() => {
    const r = runs ?? [];
    return { all: r, withRec: r.filter((x) => x.recordings?.length), qnx: r.filter((x) => x.platform === "qnx") };
  }, [runs]);
}
