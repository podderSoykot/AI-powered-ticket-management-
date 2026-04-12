import { apiUrl } from "../config";
import { ApiError, apiFetch, getToken } from "./http";
import type {
  AdminCommissionPayoutRequestRow,
  AgentProfileOut,
  BookingAdminListResponse,
  BookingAdminRow,
  CommissionPayoutRequestOut,
  DashboardResponse,
  OffsetPage,
  UserAdminUpdatePayload,
  UserOut,
} from "./types";

export type AdminCreateAgentPayload = {
  email: string;
  full_name: string;
  password: string;
  role: "agent";
  agent_profile: AgentProfileOut;
};

export async function fetchDashboard(): Promise<DashboardResponse> {
  return apiFetch<DashboardResponse>("/api/v1/admin/dashboard");
}

export async function adminListUsers(
  role?: string,
  limit = 500,
  offset = 0
): Promise<OffsetPage<UserOut>> {
  const p = new URLSearchParams();
  if (role) p.set("role", role);
  p.set("limit", String(limit));
  p.set("offset", String(offset));
  return apiFetch<OffsetPage<UserOut>>(`/api/v1/admin/users?${p.toString()}`);
}

export async function adminUploadAgentPhoto(file: File): Promise<{ profile_image_url: string }> {
  const token = getToken();
  if (!token) throw new ApiError("Not logged in", 401);
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(apiUrl("/api/v1/admin/uploads/agent-photo"), {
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
  return data as { profile_image_url: string };
}

export async function adminCreateStaff(
  payload:
    | { email: string; full_name: string; password: string; role: "admin" }
    | AdminCreateAgentPayload
): Promise<UserOut> {
  return apiFetch<UserOut>("/api/v1/admin/users/staff", {
    method: "POST",
    json: payload,
  });
}

export async function adminPatchUserRole(
  userId: number,
  role: "admin" | "agent" | "customer"
): Promise<UserOut> {
  return apiFetch<UserOut>(`/api/v1/admin/users/${userId}/role`, {
    method: "PATCH",
    json: { role },
  });
}

export async function adminUpdateUser(
  userId: number,
  payload: UserAdminUpdatePayload
): Promise<UserOut> {
  return apiFetch<UserOut>(`/api/v1/admin/users/${userId}`, {
    method: "PATCH",
    json: payload,
  });
}

export async function adminDeleteUser(userId: number): Promise<void> {
  await apiFetch<void>(`/api/v1/admin/users/${userId}`, { method: "DELETE" });
}

export async function adminListBookings(params: {
  limit?: number;
  offset?: number;
  payment_status?: string;
}): Promise<BookingAdminListResponse> {
  const sp = new URLSearchParams();
  if (params.limit != null) sp.set("limit", String(params.limit));
  if (params.offset != null) sp.set("offset", String(params.offset));
  if (params.payment_status) sp.set("payment_status", params.payment_status);
  const q = sp.toString();
  return apiFetch<BookingAdminListResponse>(
    `/api/v1/admin/transport/bookings${q ? `?${q}` : ""}`
  );
}

export async function adminPatchBookingPayment(
  bookingId: number,
  payload: { payment_status: string; payment_method?: string | null }
): Promise<BookingAdminRow> {
  return apiFetch<BookingAdminRow>(
    `/api/v1/admin/transport/bookings/${bookingId}/payment`,
    { method: "PATCH", json: payload }
  );
}

export async function adminListCommissionPayoutRequests(
  status?: string
): Promise<AdminCommissionPayoutRequestRow[]> {
  const q = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiFetch<AdminCommissionPayoutRequestRow[]>(
    `/api/v1/admin/transport/commission-payout-requests${q}`
  );
}

export async function adminResolveCommissionPayoutRequest(
  requestId: number,
  payload: { status: "paid" | "rejected"; admin_note?: string }
): Promise<CommissionPayoutRequestOut> {
  return apiFetch<CommissionPayoutRequestOut>(
    `/api/v1/admin/transport/commission-payout-requests/${requestId}`,
    { method: "PATCH", json: payload }
  );
}