from __future__ import annotations

import asyncio
import json
import logging
import re
import httpx

from app.core.config import settings
from app.features.ai.schemas import AILabel, ExtractedEntities, TicketAIClassification

logger = logging.getLogger(__name__)

_URGENT = re.compile(
    r"\b(urgent|emergency|stranded|police|hospital|immediately|right\s*now|life|danger)\b",
    re.I,
)
_FRUSTRATED = re.compile(
    r"\b(furious|terrible|worst|disgusting|angry|unacceptable|ridiculous|sham(e)?|scam|never\s*again)\b",
    re.I,
)
_SATISFIED = re.compile(r"\b(thanks?|thank\s*you|appreciate|great\s*service|well\s*done|excellent)\b", re.I)
_DELAY = re.compile(
    r"\b(late|delay(ed)?|didn'?t\s*depart|waiting\s*hours|miss(ed)?\s*connection|no\s*show)\b",
    re.I,
)
_AC = re.compile(
    r"\b(ac|a\.?\s*c\.?|air\s*condition(ing)?|cooling|not\s*cold|too\s*hot|temperature)\b",
    re.I,
)
_SEAT = re.compile(r"\b(seat|recline|broken\s*seat|uncomfortable)\b", re.I)
_PAYMENT = re.compile(
    r"\b(payment|pay|refund|charged\s*twice|double\s*bill|bkash|nagad|card\s*declined|failed\s*payment)\b",
    re.I,
)
_STAFF = re.compile(r"\b(rude|driver|staff|conductor|behavior|attitude|harass)\b", re.I)
_MAINT = re.compile(
    r"\b(engine|smoke|flat\s*tire|tyre|noise|vibration|breakdown|broken\s*bus|leak)\b",
    re.I,
)
_ROUTE_HINT = re.compile(
    r"\b(from|between)\s+([A-Za-z][A-Za-z\s\-]{2,40})\s+(to|and|→|->)\s+([A-Za-z][A-Za-z\s\-]{2,40})\b",
    re.I,
)
_ISO_DATE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_SLASH_DATE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](20\d{2})\b")


def _merge_extracted(
    ai: ExtractedEntities,
    *,
    bus_operator: str | None,
    from_loc: str | None,
    to_loc: str | None,
    journey_date: str | None,
) -> dict:
    bus = ai.bus_name or (bus_operator.strip() if bus_operator else None)
    route = ai.route_label
    if not route and from_loc and to_loc:
        route = f"{from_loc.strip()} → {to_loc.strip()}"
    elif not route and from_loc:
        route = from_loc.strip()
    date = ai.travel_date or (journey_date.strip() if journey_date else None)
    return {
        "bus_name": bus,
        "route_label": route,
        "travel_date": date,
    }


def _extract_from_text(text: str) -> ExtractedEntities:
    bus = None
    m_route = _ROUTE_HINT.search(text)
    route = None
    if m_route:
        route = f"{m_route.group(2).strip()} → {m_route.group(4).strip()}"
    m_iso = _ISO_DATE.search(text)
    travel = m_iso.group(1) if m_iso else None
    if not travel:
        m_sl = _SLASH_DATE.search(text)
        if m_sl:
            # Interpret as MM/DD/YYYY when year is four digits (US-style common in forms).
            mm, dd, yyyy = m_sl.group(1), m_sl.group(2), m_sl.group(3)
            travel = f"{yyyy}-{int(mm):02d}-{int(dd):02d}"
    # crude operator names (capitalized tokens common in BD bus brands)
    for pat in (r"\b(Green\s*Line|Shyamoli|Hanif|Ena|Soudia|Desh\s*Travels)\b",):
        mx = re.search(pat, text, re.I)
        if mx:
            bus = mx.group(0).strip()
            break
    return ExtractedEntities(bus_name=bus, route_label=route, travel_date=travel)


def _keyword_classify(title: str, description: str) -> TicketAIClassification:
    text = f"{title}\n{description}".lower()
    labels: list[AILabel] = []

    def add(cat: str, sub: str | None) -> None:
        labels.append(AILabel(category=cat, subcategory=sub))

    if _DELAY.search(text):
        add("service_issues", "delay")
    if _AC.search(text):
        add("equipment", "ac_failure")
    if _SEAT.search(text):
        add("service_issues", "seat_problem")
    if _PAYMENT.search(text):
        add("billing", "payment_failure")
    if _STAFF.search(text):
        add("staff_conduct", "behavior")
    if _MAINT.search(text):
        add("vehicle", "maintenance")

    if not labels:
        add("general", "inquiry")

    primary = labels[0].category
    if any(lb.category == "billing" for lb in labels):
        primary = "billing"
    elif any(lb.category == "vehicle" for lb in labels):
        primary = "vehicle"
    elif any(lb.category == "staff_conduct" for lb in labels):
        primary = "staff_conduct"

    sentiment: str = "neutral"
    if _SATISFIED.search(text):
        sentiment = "satisfied"
    if _FRUSTRATED.search(text) or _URGENT.search(text):
        sentiment = "frustrated"

    priority = "medium"
    if _URGENT.search(text) or (_FRUSTRATED.search(text) and (_PAYMENT.search(text) or _MAINT.search(text))):
        priority = "critical"
    elif _PAYMENT.search(text) or _URGENT.search(text) or (_FRUSTRATED.search(text) and len(labels) > 1):
        priority = "high"
    elif _DELAY.search(text) and _FRUSTRATED.search(text):
        priority = "high"
    elif sentiment == "satisfied":
        priority = "low"

    dept = "general"
    if any(lb.category == "billing" for lb in labels):
        dept = "finance"
    elif any(lb.category == "vehicle" for lb in labels):
        dept = "maintenance"
    elif any(lb.category == "staff_conduct" for lb in labels):
        dept = "customer_experience"
    elif any(lb.category == "service_issues" for lb in labels):
        dept = "operations"

    ext = _extract_from_text(f"{title}\n{description}")
    conf = 0.72 if len(labels) > 1 else 0.65
    if _ISO_DATE.search(description) or _ROUTE_HINT.search(description):
        conf = min(0.95, conf + 0.1)

    return TicketAIClassification(
        primary_category=primary,
        labels=labels,
        priority=priority,  # type: ignore[arg-type]
        sentiment=sentiment,  # type: ignore[arg-type]
        department=dept,  # type: ignore[arg-type]
        confidence=conf,
        extracted=ext,
        model_used=f"keyword:{settings.ai_model_name}",
    )


_OPENAI_JSON_INSTRUCTIONS = """You classify bus-operator customer support tickets (complaints, incidents, questions).
Return a single JSON object with these keys:
- primary_category: short snake_case main theme
- labels: array of { "category": string, "subcategory": string or null } — multi-label, all applicable issues
- priority: one of low, medium, high, critical (critical = safety, severe service failure, payment stuck, urgent medical)
- sentiment: one of frustrated, neutral, satisfied
- department: one of operations, maintenance, finance, customer_experience, general — queue for human staff
- confidence: number 0–1
- extracted: { "bus_name": string or null, "route_label": string or null, "travel_date": "YYYY-MM-DD" or null }

Use subcategories where helpful, e.g. service_issues/delay, equipment/ac_failure, billing/payment_failure.
"""


async def _classify_openai(title: str, description: str, structured_context: str | None) -> TicketAIClassification:
    key = (settings.openai_api_key or "").strip()
    if not key:
        raise RuntimeError("OpenAI API key not configured")

    user_block = f"Title: {title}\n\nDescription:\n{description[:8000]}"
    if structured_context:
        user_block += f"\n\n--- Structured booking / ticket fields ---\n{structured_context[:4000]}"

    model = settings.openai_chat_model
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _OPENAI_JSON_INSTRUCTIONS},
            {"role": "user", "content": user_block},
        ],
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=payload,
        )
        r.raise_for_status()
        body = r.json()
    content = body["choices"][0]["message"]["content"]
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("OpenAI returned non-object JSON")
    out = TicketAIClassification.from_llm_dict(data)
    return out.model_copy(update={"model_used": f"openai:{model}"})


async def classify_support_ticket(
    *,
    title: str,
    description: str,
    structured_context: str | None = None,
    form_bus_operator: str | None = None,
    form_from: str | None = None,
    form_to: str | None = None,
    form_journey_date: str | None = None,
) -> TicketAIClassification:
    """
    Classify a support ticket: multi-label issues, priority, sentiment, department routing, entity extraction.

    Uses OpenAI when ``OPENAI_API_KEY`` is set; otherwise a deterministic keyword + regex fallback.
    """
    await asyncio.sleep(0)  # cooperative yield for tests / event loop

    result: TicketAIClassification
    if (settings.openai_api_key or "").strip():
        try:
            result = await _classify_openai(title, description, structured_context)
        except Exception as exc:
            logger.warning("OpenAI classification failed, using keyword fallback: %s", exc)
            result = _keyword_classify(title, description)
    else:
        result = _keyword_classify(title, description)

    merged_entities = _merge_extracted(
        result.extracted,
        bus_operator=form_bus_operator,
        from_loc=form_from,
        to_loc=form_to,
        journey_date=form_journey_date,
    )
    return result.model_copy(
        update={"extracted": ExtractedEntities.model_validate(merged_entities)}
    )


async def classify_ticket(description: str) -> dict[str, str]:
    """Backward-compatible minimal shape for legacy callers."""
    out = await classify_support_ticket(title="", description=description)
    return {"category": out.primary_category, "priority": out.priority}
