/**
 * API origin for browser requests.
 * - Empty: same-origin `/api/...` (Vite dev server proxies `/api` → FastAPI).
 * - Production on Vercel: set `VITE_API_BASE` to your API origin (e.g. `https://….onrender.com`)
 *   in Vercel → Settings → Environment Variables, **and** redeploy. Optional fallback in `vercel.json` `build.env`.
 */
function normalizeApiBase(raw: string | undefined): string {
  let s = (raw ?? "").trim();
  if (!s) return "";
  s = s.replace(/\/+$/, "");
  // Common mistake: paste full API prefix — paths already include `/api/v1`
  for (const suffix of ["/api/v1", "/api"]) {
    if (s.toLowerCase().endsWith(suffix)) {
      s = s.slice(0, -suffix.length).replace(/\/+$/, "");
    }
  }
  return s;
}

const rawBase = normalizeApiBase(import.meta.env.VITE_API_BASE as string | undefined);

if (import.meta.env.PROD && !rawBase.trim()) {
  console.error(
    "[API] VITE_API_BASE is missing. The UI will call /api on this host and requests will fail. " +
      "Add VITE_API_BASE=https://your-api-host in Vercel env (Production + Preview), then redeploy.",
  );
}

export const API_BASE = rawBase;

if (import.meta.env.PROD && typeof window !== "undefined") {
  console.info(
    "[API] VITE_API_BASE at build time:",
    API_BASE || "(empty — browser will call /api on this host; set env on Vercel and redeploy)",
  );
}

export function apiUrl(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return API_BASE ? `${API_BASE}${p}` : p;
}
