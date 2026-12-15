import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Dev server proxies the read-only SAROS adapter (backend/saros_dash, port 8765).
// Production on Vercel: VITE_API_BASE_URL must be the public https URL of the backend (it is public, never a secret).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const api = (env.VITE_API_BASE_URL ?? "").trim();
  if (process.env.VERCEL && !/^https:\/\/[^\s/]+/.test(api)) {
    throw new Error("VITE_API_BASE_URL must be set to the backend's https:// URL for Vercel builds");
  }
  return {
    plugins: [react(), tailwindcss()],
    server: { host: "127.0.0.1", port: 5173, proxy: { "/api": "http://127.0.0.1:8765" } },
    build: { target: "es2022", chunkSizeWarningLimit: 600, sourcemap: false },
  };
});
