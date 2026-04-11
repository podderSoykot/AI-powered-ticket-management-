import { apiFetch } from "./http";
import type { TokenResponse, UserOut } from "./types";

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
