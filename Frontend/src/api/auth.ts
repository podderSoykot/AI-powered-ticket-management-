import { apiUrl } from "../config";
import { ApiError, apiFetch, getToken } from "./http";
import type { TokenResponse, UserOut, UserSelfUpdatePayload } from "./types";

export async function login(email: string, password: string): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    json: { email, password },
  });
}

export async function staffLogin(email: string, password: string): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/api/v1/auth/staff/login", {
    method: "POST",
    json: { email, password },
  });
}

export async function register(
  email: string,
  full_name: string,
  password: string
): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/api/v1/auth/register", {
    method: "POST",
    json: { email, full_name, password },
  });
}

export async function fetchMe(): Promise<UserOut> {
  return apiFetch<UserOut>("/api/v1/users/me");
}

export async function patchMe(payload: UserSelfUpdatePayload): Promise<UserOut> {
  return apiFetch<UserOut>("/api/v1/users/me", { method: "PATCH", json: payload });
}

export async function uploadMyAvatar(file: File): Promise<UserOut> {
  const token = getToken();
  if (!token) throw new ApiError("Not logged in", 401);
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(apiUrl("/api/v1/users/me/avatar"), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body,
  });
  const text = await res.text();
  let data: unknown;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    data = text;
  }
  if (!res.ok) {
    let msg = res.statusText;
    if (typeof data === "object" && data !== null && "detail" in data) {
      const d = (data as { detail: unknown }).detail;
      msg = typeof d === "string" ? d : JSON.stringify(d);
    } else if (typeof data === "string") msg = data;
    throw new ApiError(msg || "Upload failed", res.status, data);
  }
  return data as UserOut;
}
