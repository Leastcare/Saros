// Centralised client for the read-only SAROS adapter. Every payload carries `source`.
import { useCallback, useEffect, useRef, useState } from "react";

export type Source = "LIVE" | "RECORDED" | "OFFLINE" | "ERROR" | "GENERATED";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function get<T>(path: string, params?: Record<string, string | number | undefined>): Promise<T> {
  const q = params ? "?" + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined).map(([k, v]) => [k, String(v)])).toString() : "";
  let r: Response;
  try { r = await fetch("/api" + path + q); } catch { throw new ApiError(0, "adapter unreachable (is the SAROS dashboard backend running on :8765?)"); }
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new ApiError(r.status, body?.error ?? r.statusText);
  return body as T;
}

export async function post<T>(path: string, data: unknown): Promise<T> {
  const r = await fetch("/api" + path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new ApiError(r.status, body?.error ?? r.statusText);
  return body as T;
}

export const fileUrl = (path: string) => "/api/file?" + new URLSearchParams({ path }).toString();

export interface Q<T> { data: T | null; error: string | null; loading: boolean; at: number | null; reload: () => void }

/** Fetch once (interval undefined) or poll. Keeps the last good data while a refresh is in flight. */
export function useApi<T>(path: string | null, params?: Record<string, string | number | undefined>, interval?: number): Q<T> {
  const [s, setS] = useState<{ data: T | null; error: string | null; loading: boolean; at: number | null }>({ data: null, error: null, loading: !!path, at: null });
  const key = path ? path + JSON.stringify(params ?? {}) : null;
  const seq = useRef(0);
  const load = useCallback(() => {
    if (!path) return;
    const n = ++seq.current;
    setS((x) => ({ ...x, loading: true }));
    get<T>(path, params)
      .then((d) => n === seq.current && setS({ data: d, error: null, loading: false, at: Date.now() }))
      .catch((e: Error) => n === seq.current && setS((x) => ({ ...x, error: e.message, loading: false })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => {
    setS({ data: null, error: null, loading: !!path, at: null });
    load();
    if (!interval || !path) return;
    const t = setInterval(() => document.visibilityState === "visible" && load(), interval);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, interval]);
  return { ...s, reload: load };
}
