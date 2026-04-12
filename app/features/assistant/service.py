from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence

import httpx

from app.core.config import settings
from app.core.timing import async_timed_section
from app.features.ai.schemas import TicketAIClassification
from app.features.ai.service import classify_support_ticket
from app.features.assistant.chitchat import maybe_chitchat_response
from app.features.assistant.schemas import AssistantAnalysis, ChatMessage
from app.features.assistant.travel_advice import detect_weather_timing_intent
from app.features.tickets.model import Ticket

logger = logging.getLogger(__name__)

_INTENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("refund_request", re.compile(r"\b(refund|money\s*back|chargeback|reversal)\b", re.I)),
    ("cancellation", re.compile(r"\b(cancel|cancellation|void\s*booking|no\s*longer\s*travel)\b", re.I)),
    ("delay_report", re.compile(r"\b(late|delay|behind\s*schedule|waiting|no\s*show)\b", re.I)),
    ("seat_issue", re.compile(r"\b(seat|recline|broken|double\s*booking|wrong\s*seat)\b", re.I)),
    ("payment_issue", re.compile(r"\b(payment|declined|failed|double\s*charge|wallet|card)\b", re.I)),
    ("luggage", re.compile(r"\b(luggage|baggage|lost\s*bag|missing\s*item)\b", re.I)),
    ("complaint_staff", re.compile(r"\b(rude|driver|staff|conductor|harass|attitude)\b", re.I)),
    ("vehicle_safety", re.compile(r"\b(safety|accident|smoke|fire|brake|speeding|danger)\b", re.I)),
    ("where_is_bus", re.compile(r"\b(where\s*is|tracking|location|gps|eta)\b", re.I)),
    ("change_booking", re.compile(r"\b(reschedule|change\s*date|change\s*time|swap)\b", re.I)),
]


def detect_intents(text: str) -> list[str]:
    found: list[str] = []
    for name, pat in _INTENT_PATTERNS:
        if pat.search(text):
            found.append(name)
    if detect_weather_timing_intent(text):
        found.append("weather_timing_advice")
    return list(dict.fromkeys(found))


def _actions_for_classification(clf: TicketAIClassification, intents: Sequence[str]) -> list[str]:
    actions: list[str] = []
    pri = clf.primary_category.lower()
    if "billing" in pri or "refund" in intents or "payment_issue" in intents:
        actions.append("Gather payment reference / transaction ID and contact finance via the filed support ticket.")
    if "delay" in pri or "delay_report" in intents:
        actions.append("Note scheduled vs actual departure times; staff can cross-check trip logs.")
    if "service_issues" in pri or "seat_issue" in intents:
        actions.append("Keep your digital ticket / seat numbers handy for reseating or compensation review.")
    if "vehicle" in pri or "vehicle_safety" in intents:
        actions.append("If you are still on board and feel unsafe, contact local emergency services first, then report details here.")
    if "staff_conduct" in pri or "complaint_staff" in intents:
        actions.append("File a ticket with trip date, route, and seat — customer experience will review.")
    if "where_is_bus" in intents:
        actions.append("Use any live tracking link on your confirmation; otherwise ask operations for the latest ETA.")
    if "weather_timing_advice" in intents:
        actions.insert(
            0,
            "Check an hourly forecast for your origin and destination on travel day; pick a departure in a safer, more comfortable window.",
        )
    if not actions:
        actions.append("Submit a support ticket from this page (when signed in) so an agent can follow up.")
    return actions[:6]


def _kb_paragraph(clf: TicketAIClassification, intents: Sequence[str]) -> str:
    """Deterministic assistant copy when OpenAI chat is unavailable."""
    parts: list[str] = []
    if clf.sentiment == "frustrated":
        parts.append("Sorry you are having a rough experience — here is what usually helps next.")
    else:
        parts.append("Here is a concise read on your message and what you can do next.")

    dept = clf.department.replace("_", " ")
    parts.append(
        f"I have routed this thematically to **{clf.primary_category}** (queue: {dept}, "
        f"priority **{clf.priority}**)."
    )

    ext = clf.extracted
    bits = []
    if ext.bus_name:
        bits.append(f"operator **{ext.bus_name}**")
    if ext.route_label:
        bits.append(f"route **{ext.route_label}**")
    if ext.travel_date:
        bits.append(f"travel date **{ext.travel_date}**")
    if bits:
        parts.append("Detected from your text: " + ", ".join(bits) + ".")

    if intents:
        parts.append("Signals picked up: " + ", ".join(f"`{i}`" for i in intents) + ".")

    parts.append("If this matches your situation, submit a ticket (signed in) so our team can act on it with full context.")
    return "\n\n".join(parts)


def _analysis_from_classification(
    clf: TicketAIClassification, *, intents: list[str], text_for_intents: str
) -> AssistantAnalysis:
    intents = intents or detect_intents(text_for_intents)
    return AssistantAnalysis(
        primary_category=clf.primary_category,
        labels=clf.labels_as_strings(),
        priority=clf.priority,
        sentiment=clf.sentiment,
        department=clf.department,
        confidence=float(clf.confidence),
        model_used=clf.model_used,
        entities=clf.extracted.model_dump(),
        intents_detected=intents,
        suggested_actions=_actions_for_classification(clf, intents),
    )


def _draft_fields(user_line: str, clf: TicketAIClassification) -> tuple[str, str]:
    title_src = user_line.strip().split("\n")[0].strip()
    if len(title_src) > 120:
        title_src = title_src[:117] + "..."
    title = f"{clf.primary_category}: {title_src}"[:255]
    if len(title) < 3:
        title = f"Support: {clf.primary_category}"[:255]
    desc_parts = [user_line.strip(), "", "--- Assistant auto-summary ---", f"Category: {clf.primary_category}"]
    desc_parts.append(f"Priority: {clf.priority}; Sentiment: {clf.sentiment}; Department: {clf.department}")
    if clf.labels_as_strings():
        desc_parts.append("Labels: " + ", ".join(clf.labels_as_strings()))
    desc = "\n".join(desc_parts)
    if len(desc) < 10:
        desc = desc + "\n" + ("." * (10 - len(desc)))
    return title, desc[:8000]


_ASSISTANT_SYSTEM = """You are a helpful bus-ticketing support assistant for passengers.
You receive: (1) optional pasted ticket / booking text, (2) optional existing support ticket excerpt, (3) recent chat, (4) a JSON block of classifier output (categories, priority, sentiment, routing department, extracted entities).
Be concise (2–4 short paragraphs). Empathize if sentiment is frustrated. Do not invent refund amounts or legal promises.
Suggest practical next steps. If safety is involved, tell them to use local emergency services if immediate danger.
When asked about weather or the best time to travel: recommend checking a trusted forecast for their cities and date; give general bus-travel timing tips (e.g. early departures, monsoon caution). Never invent live °C, % rain, or storm warnings — say you are generalizing unless they pasted a forecast.
"""


async def _openai_assistant_reply(
    *,
    messages: list[ChatMessage],
    analysis: AssistantAnalysis,
    extra_context: str | None,
) -> str | None:
    key = (settings.openai_api_key or "").strip()
    if not key:
        return None
    analysis_block = json.dumps(analysis.model_dump(), indent=2)[:6000]
    ctx = (extra_context or "")[:6000]
    transcript = "\n".join(f"{m.role.upper()}: {m.content}" for m in messages[-12:])
    user_payload = f"{ctx}\n\nClassifier JSON:\n{analysis_block}\n\nConversation:\n{transcript}"

    model = settings.openai_chat_model
    payload = {
        "model": model,
        "temperature": 0.35,
        "messages": [
            {"role": "system", "content": _ASSISTANT_SYSTEM},
            {"role": "user", "content": user_payload},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=75.0) as client:
            r = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=payload,
            )
            r.raise_for_status()
            body = r.json()
        content = body["choices"][0]["message"]["content"]
        return str(content).strip() if content else None
    except Exception as exc:
        logger.warning("OpenAI assistant chat failed: %s", exc)
        return None


async def analyze_text_block(text: str) -> tuple[AssistantAnalysis, TicketAIClassification]:
    async with async_timed_section("assistant.analyze_text.classify"):
        clf = await classify_support_ticket(
            title="Pasted ticket / confirmation",
            description=text[:12000],
            structured_context=None,
        )
    intents = detect_intents(text)
    analysis = _analysis_from_classification(clf, intents=intents, text_for_intents=text)
    return analysis, clf


async def run_chat_turn(
    *,
    messages: list[ChatMessage],
    pasted_ticket_text: str | None,
    ticket: Ticket | None,
    augment_context: str | None = None,
) -> tuple[str, AssistantAnalysis, str | None, str | None]:
    last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
    if not last_user.strip():
        last_user = messages[-1].content

    has_structured = bool((pasted_ticket_text or "").strip() or ticket is not None)
    chit = maybe_chitchat_response(
        last_user,
        has_structured_context=has_structured or bool((augment_context or "").strip()),
    )
    if chit is not None:
        reply, analysis = chit
        return reply, analysis, None, None

    ctx_chunks: list[str] = []
    if pasted_ticket_text:
        ctx_chunks.append("--- Pasted ticket / confirmation ---\n" + pasted_ticket_text.strip()[:8000])
    if ticket:
        ctx_chunks.append(
            f"--- Existing support ticket #{ticket.id} ({ticket.status}) ---\n"
            f"Title: {ticket.title}\n{ticket.description[:4000]}"
        )
    structured = "\n\n".join(ctx_chunks) if ctx_chunks else None

    nlp_body = last_user.strip()
    aug = (augment_context or "").strip()
    prefix_parts: list[str] = []
    if structured:
        prefix_parts.append(structured)
    if aug:
        prefix_parts.append(aug[:2000])
    if prefix_parts:
        nlp_body = "\n\n".join(prefix_parts) + f"\n\n--- Latest passenger message ---\n{nlp_body}"

    async with async_timed_section("assistant.chat.classify_support_ticket"):
        clf = await classify_support_ticket(
            title="Chat: passenger message",
            description=nlp_body[:12000],
            structured_context=structured,
        )
    intents = detect_intents(last_user) + detect_intents(pasted_ticket_text or "")
    intents = list(dict.fromkeys(intents))
    analysis = _analysis_from_classification(clf, intents=intents, text_for_intents=last_user)

    extra_parts: list[str] = []
    if structured:
        extra_parts.append(structured[:6000])
    if aug:
        extra_parts.append(aug[:2000])
    extra = "\n\n".join(extra_parts) if extra_parts else None

    async with async_timed_section("assistant.chat.openai_or_fallback_reply"):
        reply = await _openai_assistant_reply(messages=messages, analysis=analysis, extra_context=extra)
        if not reply:
            reply = _kb_paragraph(clf, intents)

    d_title, d_desc = _draft_fields(last_user, clf)
    return reply, analysis, d_title, d_desc
