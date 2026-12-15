/// <reference types="vite/client" />
interface ImportMetaEnv {
  /** Public URL of the SAROS backend (e.g. the Render service). Empty = same origin. Never a secret. */
  readonly VITE_API_BASE_URL?: string;
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
