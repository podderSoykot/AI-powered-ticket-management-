import { apiFetch } from "./http";
import type {
  BusOut,
  BusWithScheduleOut,
  OffsetPage,
  RouteOut,
  TripListItem,
} from "./types";

export type BusCreatePayload = {
  name: string;
  bus_number: string;
  license_number: string;
  bus_type: "ac" | "non_ac";
  origin: string;
  destination: string;
  stops: string[];
  departs_at: string;
  arrives_at: string;
  ticket_price: number;
};

/** PATCH body for `/admin/transport/buses/{id}` — all fields optional on the server; send only what changed. */
export type BusUpdatePayload = {
  name?: string;
  bus_number?: string;
  license_number?: string;
  bus_type?: "ac" | "non_ac";
};

export type RouteCreatePayload = {
  origin: string;
  destination: string;
  stops: string[];
};

export type TripCreatePayload = {
  bus_id: number;
  route_id: number;
  departs_at: string;
  arrives_at: string;
  ticket_price: number;
};

export type TripUpdatePayload = {
  bus_id?: number;
  route_id?: number;
  departs_at?: string;
  arrives_at?: string;
  ticket_price?: number;
};

export async function adminListBuses(limit = 500, offset = 0): Promise<OffsetPage<BusOut>> {
  return apiFetch<OffsetPage<BusOut>>(
    `/api/v1/admin/transport/buses?limit=${limit}&offset=${offset}`
  );
}

export async function adminCreateBusWithSchedule(
  payload: BusCreatePayload
): Promise<BusWithScheduleOut> {
  return apiFetch<BusWithScheduleOut>("/api/v1/admin/transport/buses", {
    method: "POST",
    json: payload,
  });
}

export async function adminUpdateBus(
  busId: number,
  payload: BusUpdatePayload
): Promise<BusOut> {
  return apiFetch<BusOut>(`/api/v1/admin/transport/buses/${busId}`, {
    method: "PATCH",
    json: payload,
  });
}

export async function adminDeleteBus(busId: number): Promise<void> {
  await apiFetch<unknown>(`/api/v1/admin/transport/buses/${busId}`, {
    method: "DELETE",
  });
}

export async function adminListRoutes(limit = 500, offset = 0): Promise<OffsetPage<RouteOut>> {
  return apiFetch<OffsetPage<RouteOut>>(
    `/api/v1/admin/transport/routes?limit=${limit}&offset=${offset}`
  );
}

export async function adminCreateRoute(
  payload: RouteCreatePayload
): Promise<RouteOut> {
  return apiFetch<RouteOut>("/api/v1/admin/transport/routes", {
    method: "POST",
    json: payload,
  });
}

export async function adminDeleteRoute(routeId: number): Promise<void> {
  await apiFetch<unknown>(`/api/v1/admin/transport/routes/${routeId}`, {
    method: "DELETE",
  });
}

export async function adminListTrips(limit = 500, offset = 0): Promise<OffsetPage<TripListItem>> {
  return apiFetch<OffsetPage<TripListItem>>(
    `/api/v1/admin/transport/trips?limit=${limit}&offset=${offset}`
  );
}

export async function adminCreateTrip(
  payload: TripCreatePayload
): Promise<TripListItem> {
  return apiFetch<TripListItem>("/api/v1/admin/transport/trips", {
    method: "POST",
    json: payload,
  });
}

export async function adminUpdateTrip(
  tripId: number,
  payload: TripUpdatePayload
): Promise<TripListItem> {
  return apiFetch<TripListItem>(`/api/v1/admin/transport/trips/${tripId}`, {
    method: "PATCH",
    json: payload,
  });
}

export async function adminDeleteTrip(tripId: number): Promise<void> {
  await apiFetch<unknown>(`/api/v1/admin/transport/trips/${tripId}`, {
    method: "DELETE",
  });
}
