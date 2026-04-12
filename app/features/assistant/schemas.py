from typing import Any, Literal

from pydantic import BaseModel, Field

from app.features.transport.schemas import TripListItem

TravelAdviceKind = Literal["weather", "timing", "pick_trip"]


class TravelAdviceCard(BaseModel):
    kind: TravelAdviceKind
    title: str
    body: str
    icon: str | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class AssistantAnalysis(BaseModel):
    """Exposes NLP / classifier output for transparency in the UI."""

    primary_category: str
    labels: list[str]
    priority: str
    sentiment: str
    department: str
    confidence: float
    model_used: str
    entities: dict[str, Any]
    intents_detected: list[str] = Field(default_factory=list)
    suggested_actions: list[str] = Field(default_factory=list)


class AssistantChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    ticket_id: int | None = Field(default=None, ge=1)
    pasted_ticket_text: str | None = Field(default=None, max_length=16000)


class ParsedBusSearchMeta(BaseModel):
    """Route + date extracted from a natural-language bus query (e.g. Faridpur to Madhukhali)."""

    origin: str
    destination: str
    date: str = Field(description="Travel day as ISO YYYY-MM-DD")
    date_inferred: bool = Field(
        default=False,
        description="True when no explicit date appeared and the server used today's date",
    )


class AssistantChatResponse(BaseModel):
    reply: str
    analysis: AssistantAnalysis
    draft_ticket_title: str | None = None
    draft_ticket_description: str | None = None
    parsed_bus_search: ParsedBusSearchMeta | None = None
    bus_trips: list[TripListItem] | None = None
    travel_advice_cards: list[TravelAdviceCard] | None = None


class AssistantAnalyzeTextRequest(BaseModel):
    """One-shot parse of a pasted ticket email, SMS, or PNR block (no chat history)."""

    text: str = Field(min_length=10, max_length=16000)


class AssistantAnalyzeTextResponse(BaseModel):
    analysis: AssistantAnalysis
    summary_for_user: str
