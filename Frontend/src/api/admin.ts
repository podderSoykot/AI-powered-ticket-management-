import { apiFetch } from "./http";
import type {
  BookingAdminListResponse,
  BookingAdminRow,
  DashboardResponse,
  UserOut,
} from "./types";

export async function fetchDashboard(): Promise<DashboardResponse> {
  return apiFetch<DashboardResponse>("/api/v1/admin/dashboard");
}

export async function adminListUsers(role?: string): Promise<UserOut[]> {
  const q = role ? `?role=${encodeURIComponent(role)}` : "";
  return apiFetch<UserOut[]>(`/api/v1/admin/users${q}`);
}

export async function adminCreateStaff(payload: {
  email: string;
  full_name: string;
  password: string;
  role: "admin" | "agent";
}): Promise<UserOut> {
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