// Theme preference (dark default, "Sage & Graphite" light). The attribute is set before first paint by the inline
// script in index.html; this store keeps React in sync and persists the choice in localStorage.
import { useSyncExternalStore } from "react";

export type Theme = "dark" | "light";
const KEY = "saros-theme";
const subs = new Set<() => void>();
const read = (): Theme => (document.documentElement.dataset.theme === "light" ? "light" : "dark");

export const theme = {
  get: read,
  set(t: Theme) {
    document.documentElement.dataset.theme = t;
    document.documentElement.style.colorScheme = t;
    try { localStorage.setItem(KEY, t); } catch { /* private mode: not persisted */ }
    subs.forEach((f) => f());
  },
  toggle() { theme.set(read() === "light" ? "dark" : "light"); },
  subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f); }; },
};
export const useTheme = () => useSyncExternalStore(theme.subscribe, theme.get);
