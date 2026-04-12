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
    const origin = typeof window !== "undefined" ? window.location.origin : "";
    let hint: string;
    if (e instanceof TypeError) {
      if (prodMissingBase) {
        hint =
          "This site was built without VITE_API_BASE, so requests go to this host (/api) instead of your API. " +
          "In Vercel: Settings → Environment Variables → VITE_API_BASE = https://YOUR-API.onrender.com (no trailing slash, no /api suffix). " +
          "Enable for Production and Preview, then Redeploy. If the project Root Directory is the repo root, use the root vercel.json in this repo or set Root Directory to Frontend.";
      } else if (API_BASE) {
        hint =
          `Could not reach the API at ${API_BASE} (browser blocked the request — often CORS or the API is down). ` +
          `This page's origin is: ${origin || "(unknown)"}. On Render, set CORS_ORIGINS to include that origin exactly (https, no trailing slash). ` +
          `For Vercel preview URLs (*.vercel.app), keep CORS_ORIGIN_REGEX set (see repo .env.example) or add each preview origin. Then redeploy the API.`;
      } else {
        hint =
          "Could not reach the API. For local dev run `npm run dev` so /api is proxied to FastAPI. For production, set VITE_API_BASE and redeploy.";
      }
    } else if (e instanceof Error) {
      hint = e.message;
    } else {
      hint = "Request could not be sent";
    }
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
