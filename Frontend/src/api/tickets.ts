import { apiFetch } from "./http";

/** Minimal create payload; extend at call site as needed. */
export type CreateTicketPayload = {
  title: string;
  description: string;
  passenger_name?: string | null;
  from?: string | null;
  to?: string | null;
  journey_date?: string | null;
  bus_operator_name?: string | null;
};

export type TicketOut = {
  id: number;
  title: string;
  description: string;
  status: string;
  priority: string;
  category: string;
};

export async function createSupportTicket(payload: CreateTicketPayload): Promise<TicketOut> {
  return apiFetch("/api/v1/tickets", { method: "POST", json: payload });
}
