import { apiFetch } from "./http";
import type {
  AgentCashConfirmOut,
  AgentCommissionAccountOut,
  BookingCreatePayload,
  BookingMeOut,
  BookingOut,
  CommissionPayoutRequestOut,
  TripDetailOut,
  TripListItem,
} from "./types";

export async function searchTrips(
  fromCity: string,
  toCity: string,
  date: string
): Promise<TripListItem[]> {
  const q = new URLSearchParams({ from: fromCity, to: toCity, date });
  const raw = await apiFetch<unknown>(`/api/v1/transport/trips/search?${q.toString()}`);
  return Array.isArray(raw) ? (raw as TripListItem[]) : [];
}

export async function getTrip(tripId: number): Promise<TripDetailOut> {
  return apiFetch<TripDetailOut>(`/api/v1/transport/trips/${tripId}`);
}

export async function createBooking(
  payload: BookingCreatePayload,
  idempotencyKey: string
): Promise<BookingOut> {
  return apiFetch<BookingOut>("/api/v1/transport/bookings", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    json: payload,
  });
}

export async function listMyBookings(): Promise<BookingMeOut[]> {
  return apiFetch<BookingMeOut[]>("/api/v1/transport/bookings/me");
}

export async function getAgentCommissionAccount(): Promise<AgentCommissionAccountOut> {
  return apiFetch<AgentCommissionAccountOut>("/api/v1/transport/agent/commission-account");
}

export async function createCommissionPayoutRequest(payload: {
  amount_bdt: string;
  agent_note?: string;
}): Promise<CommissionPayoutRequestOut> {
  return apiFetch<CommissionPayoutRequestOut>("/api/v1/transport/agent/commission-account/requests", {
    method: "POST",
    json: payload,
  });
}

export async function confirmAgentCashBooking(bookingId: number): Promise<AgentCashConfirmOut> {
  return apiFetch<AgentCashConfirmOut>(
    `/api/v1/transport/agent/bookings/${bookingId}/confirm-cash`,
    { method: "POST" }
  );
}
