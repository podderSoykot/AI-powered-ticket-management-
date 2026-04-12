import { apiFetch } from "./http";
import type { TripListItem } from "./types";

export type ChatRole = "user" | "assistant";

export type ChatMessage = { role: ChatRole; content: string };

export type AssistantAnalysis = {
  primary_category: string;
  labels: string[];
  priority: string;
  sentiment: string;
  department: string;
  confidence: number;
  model_used: string;
  entities: Record<string, unknown>;
  intents_detected: string[];
  suggested_actions: string[];
};

export type ParsedBusSearchMeta = {
  origin: string;
  destination: string;
  date: string;
  date_inferred: boolean;
};

export type TravelAdviceCard = {
  kind: "weather" | "timing" | "pick_trip";
  title: string;
  body: string;
  icon?: string | null;
};

export type AssistantChatResponse = {
  reply: string;
  analysis: AssistantAnalysis;
  draft_ticket_title: string | null;
  draft_ticket_description: string | null;
  parsed_bus_search: ParsedBusSearchMeta | null;
  bus_trips: TripListItem[] | null;
  travel_advice_cards: TravelAdviceCard[] | null;
};

export async function analyzePastedTicketText(text: string): Promise<{
  analysis: AssistantAnalysis;
  summary_for_user: string;
}> {
  return apiFetch("/api/v1/assistant/analyze-text", {
    method: "POST",
    json: { text },
  });
}

export async function assistantChat(body: {
  messages: ChatMessage[];
  ticket_id?: number | null;
  pasted_ticket_text?: string | null;
}): Promise<AssistantChatResponse> {
  return apiFetch("/api/v1/assistant/chat", { method: "POST", json: body });
}
