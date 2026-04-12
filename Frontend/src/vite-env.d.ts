/// <reference types="vite/client" />

/** Injected by `vite.config.ts` (`define`). Production default API host when env is unset. */
declare const __API_ORIGIN__: string;

interface ImportMetaEnv {
  readonly VITE_API_BASE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
