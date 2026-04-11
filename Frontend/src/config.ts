/**
 * API origin for browser requests.
 * - Empty: same-origin `/api/...` (Vite dev server proxies `/api` → FastAPI).
 * - Set `VITE_API_BASE` for production / cross-origin (e.g. `https://your-api.onrender.com`).
 */
export const API_BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

export function apiUrl(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return API_BASE ? `${API_BASE}${p}` : p;
}
