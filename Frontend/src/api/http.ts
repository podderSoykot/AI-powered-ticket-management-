import { API_BASE, apiUrl } from "../config";

const TOKEN_KEY = "access_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public body?: unknown
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit & { json?: unknown } = {}
): Promise<T> {
  const { json, headers: h, ...rest } = init;
  const headers = new Headers(h);
  if (json !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let res: Response;
  try {
    res = await fetch(apiUrl(path), {
      ...rest,
      headers,
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  } catch (e) {
    const prodMissingBase = import.meta.env.PROD && !API_BASE;
    const hint =
      e instanceof TypeError
        ? prodMissingBase
          ? "This site was built without VITE_API_BASE, so the browser never calls your backend. In Vercel: Project → Settings → Environment Variables → add VITE_API_BASE = https://YOUR-API.onrender.com (no trailing slash), apply to Production, then redeploy."
          : "Could not reach the API (network/CORS). On Vercel: set VITE_API_BASE for Production *and* Preview, then redeploy. The API must allow this page's origin (preview URLs like *-abc123.vercel.app need CORS regex or an updated allow-list). For local dev run `npm run dev` so /api is proxied."
        : e instanceof Error
          ? e.message
          : "Request could not be sent";
    throw new ApiError(hint, 0, e);
  }

  const text = await res.text();
  let data: unknown = undefined;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      data = text;
    }
  }

  if (!res.ok) {
    let msg = res.statusText;
    if (typeof data === "object" && data !== null && "detail" in data) {
      const d = (data as { detail: unknown }).detail;
      if (Array.isArray(d)) {
        msg = d
          .map((x) => {
            if (x && typeof x === "object" && "msg" in x) {
              return String((x as { msg: unknown }).msg);
            }
            return JSON.stringify(x);
          })
          .join("; ");
      }
      else if (typeof d === "string") msg = d;
      else msg = JSON.stringify(d);
    }
    throw new ApiError(msg || "Request failed", res.status, data);
  }
  return data as T;
}
