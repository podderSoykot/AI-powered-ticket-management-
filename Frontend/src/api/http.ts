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

  const url = apiUrl(path);
  const fetchInit: RequestInit = {
    ...rest,
    headers,
    body: json !== undefined ? JSON.stringify(json) : rest.body,
    credentials: rest.credentials ?? "omit",
    mode: rest.mode ?? "cors",
  };

  let res: Response;
  try {
    // Render cold starts can make the first cross-origin request fail with TypeError; retry briefly.
    res = await (async (): Promise<Response> => {
      const maxAttempts = API_BASE ? 3 : 1;
      for (let attempt = 0; attempt < maxAttempts; attempt++) {
        try {
          return await fetch(url, fetchInit);
        } catch (e) {
          if (
            attempt + 1 < maxAttempts &&
            e instanceof TypeError &&
            API_BASE &&
            typeof navigator !== "undefined" &&
            navigator.onLine !== false
          ) {
            await new Promise((r) => setTimeout(r, 350 * (attempt + 1)));
            continue;
          }
          throw e;
        }
      }
      throw new Error("fetch retry exhausted");
    })();
  } catch (e) {
    const origin = typeof window !== "undefined" ? window.location.origin : "";
    const prodMissingBase = import.meta.env.PROD && !API_BASE;
    let hint: string;
    if (e instanceof TypeError) {
      if (prodMissingBase) {
        hint =
          "This production build has no API base URL. Redeploy from the current repo (vite.config.ts embeds a default), or set VITE_API_BASE on Vercel for Production and Preview, then redeploy.";
      } else if (API_BASE) {
        const cause = e instanceof Error && e.message ? ` (${e.message})` : "";
        hint =
          `Request to ${API_BASE} failed from origin ${origin || "(unknown)"}${cause}. ` +
          `If this is a browser app on another host, add that exact origin to CORS_ORIGINS on the API (and CORS_ORIGIN_REGEX for *.vercel.app previews). ` +
          `If the API host is wrong, set VITE_API_BASE and rebuild. ` +
          `Check .env for duplicate CORS_ORIGINS keys — the last one wins.`;
      } else if (import.meta.env.DEV) {
        hint =
          "Cannot reach the API. From the repo root run: uvicorn main:app --reload --port 8000 (or set VITE_DEV_PROXY_TARGET in Frontend/.env.local). " +
          "Or set VITE_API_BASE=https://your-api.onrender.com in Frontend/.env.local and restart npm run dev.";
      } else {
        hint =
          "Cannot reach the API. Redeploy the frontend from an up-to-date clone, or set VITE_API_BASE on your host.";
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
      } else if (typeof d === "string") msg = d;
      else msg = JSON.stringify(d);
    }
    throw new ApiError(msg || "Request failed", res.status, data);
  }
  return data as T;
}
