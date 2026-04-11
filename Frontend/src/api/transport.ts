import { apiFetch } from "./http";
import type { BookingCreatePayload, BookingOut, TripDetailOut, TripListItem } from "./types";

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

export async function listMyBookings(): Promise<BookingOut[]> {
  return apiFetch<BookingOut[]>("/api/v1/transport/bookings/me");
}
