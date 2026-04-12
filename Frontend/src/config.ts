/**
 * API origin for browser requests.
 * - Empty: same-origin `/api/...` (Vite dev server proxies `/api` → FastAPI).
 * - Production on Vercel: set `VITE_API_BASE` to your API origin (e.g. `https://….onrender.com`)
 *   in Vercel → Project → Settings → Environment Variables, then redeploy.
 */
const rawBase = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

if (import.meta.env.PROD && !rawBase.trim()) {
  console.error(
    "[API] VITE_API_BASE is missing. The UI will call /api on this host and requests will fail. " +
      "Add VITE_API_BASE=https://your-api-host in Vercel env (Production) and redeploy.",
  );
}

export const API_BASE = rawBase;

export function apiUrl(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return API_BASE ? `${API_BASE}${p}` : p;
}
