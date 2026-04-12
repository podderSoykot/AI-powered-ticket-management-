/**
 * API base URL for `fetch`.
 * - Dev, unset: relative `/api/...` → Vite proxy → local FastAPI (see `vite.config.ts`).
 * - Production: `vite.config.ts` injects `__API_ORIGIN__` when `VITE_API_BASE` is missing.
 * Override anywhere: set `VITE_API_BASE` (no trailing slash, no `/api` suffix).
 */
function normalizeApiBase(raw: string | undefined): string {
  let s = (raw ?? "").trim();
  if (!s) return "";
  s = s.replace(/\/+$/, "");
  for (const suffix of ["/api/v1", "/api"]) {
    if (s.toLowerCase().endsWith(suffix)) {
      s = s.slice(0, -suffix.length).replace(/\/+$/, "");
    }
  }
  return s;
}

const rawBase = normalizeApiBase(
  (import.meta.env.VITE_API_BASE as string | undefined)?.trim() || __API_ORIGIN__,
);

export const API_BASE = rawBase;

if (import.meta.env.PROD && typeof window !== "undefined") {
  console.info("[API] fetch base:", API_BASE || "(empty)");
}

export function apiUrl(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return API_BASE ? `${API_BASE}${p}` : p;
}
