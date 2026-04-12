from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_user
from app.core.timing import async_timed_section
from app.db.session import get_db
from app.features.assistant.schemas import (
    AssistantAnalyzeTextRequest,
    AssistantAnalyzeTextResponse,
    AssistantChatRequest,
    AssistantChatResponse,
    ParsedBusSearchMeta,
)
from app.features.assistant.service import analyze_text_block, run_chat_turn
from app.features.assistant.travel_advice import (
    build_travel_advice_cards,
    detect_weather_timing_intent,
    format_advice_cards_markdown,
)
from app.features.assistant.travel_nl import (
    format_nl_bus_reply,
    parse_natural_bus_query,
    should_run_live_bus_search,
)
from app.features.tickets.model import Ticket
from app.features.transport.service import search_trips
from app.features.users.model import User

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/analyze-text", response_model=AssistantAnalyzeTextResponse)
async def analyze_pasted_ticket_text(payload: AssistantAnalyzeTextRequest):
    """
    Parse pasted booking confirmation / ticket text: NLP classification, intents, and suggested actions.
    Does not require authentication.
    """
    analysis, clf = await analyze_text_block(payload.text)
    summary = (
        f"Detected theme **{clf.primary_category}** with priority **{clf.priority}**. "
        f"Suggested queue: **{clf.department.replace('_', ' ')}**."
    )
    return AssistantAnalyzeTextResponse(analysis=analysis, summary_for_user=summary)


@router.post("/chat", response_model=AssistantChatResponse)
async def assistant_chat(
    payload: AssistantChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    """
    Conversational support: combines your last messages with optional pasted ticket text and
    optional linked support ticket (owner-only). Returns an answer plus structured NLP analysis.
    """
    ticket_row: Ticket | None = None
    if payload.ticket_id is not None:
        if user is None:
            raise HTTPException(status_code=401, detail="Sign in to link a support ticket")
        async with async_timed_section(
            "assistant_chat.ticket_lookup", ticket_id=payload.ticket_id
        ):
            row = await db.execute(select(Ticket).where(Ticket.id == payload.ticket_id))
            ticket_row = row.scalar_one_or_none()
        if not ticket_row:
            raise HTTPException(status_code=404, detail="Ticket not found")
        if ticket_row.created_by != user.id:
            raise HTTPException(status_code=403, detail="Not authorized for this ticket")

    last_user = next((m.content for m in reversed(payload.messages) if m.role == "user"), "")
    parsed_nl = parse_natural_bus_query(last_user)
    weather = detect_weather_timing_intent(last_user)
    augment = (
        "Passenger is asking about good travel timing and/or weather for bus travel. "
        "Give practical guidance and defer precise conditions to a real forecast."
        if weather
        else None
    )

    async with async_timed_section("assistant_chat.run_chat_turn"):
        reply, analysis, d_title, d_desc = await run_chat_turn(
            messages=payload.messages,
            pasted_ticket_text=payload.pasted_ticket_text,
            ticket=ticket_row,
            augment_context=augment,
        )

    bus_trips: list | None = None
    bus_meta: ParsedBusSearchMeta | None = None
    bus_searched = False
    if parsed_nl and should_run_live_bus_search(last_user):
        bus_searched = True
        async with async_timed_section(
            "assistant_chat.search_trips",
            origin=parsed_nl.frm,
            destination=parsed_nl.to,
            date=str(parsed_nl.on_date),
        ):
            bus_trips = await search_trips(
                db,
                frm=parsed_nl.frm,
                to=parsed_nl.to,
                on_date=parsed_nl.on_date,
                result_limit=20,
            )
        bus_meta = ParsedBusSearchMeta(
            origin=parsed_nl.frm,
            destination=parsed_nl.to,
            date=parsed_nl.on_date.isoformat(),
            date_inferred=not parsed_nl.date_explicit,
        )
        if "bus_schedule_lookup" not in analysis.intents_detected:
            analysis = analysis.model_copy(
                update={
                    "intents_detected": analysis.intents_detected + ["bus_schedule_lookup"],
                }
            )

    travel_cards = None
    prefix_parts: list[str] = []
    if weather:
        trips_found = len(bus_trips) if bus_searched else None
        travel_cards = build_travel_advice_cards(
            origin=parsed_nl.frm if parsed_nl else None,
            destination=parsed_nl.to if parsed_nl else None,
            trips_found=trips_found,
        )
        prefix_parts.append(format_advice_cards_markdown(travel_cards))
    if bus_searched and parsed_nl is not None:
        prefix_parts.append(format_nl_bus_reply(parsed_nl, bus_trips or []))

    if prefix_parts:
        reply = "".join(prefix_parts) + reply

    return AssistantChatResponse(
        reply=reply,
        analysis=analysis,
        draft_ticket_title=d_title,
        draft_ticket_description=d_desc,
        parsed_bus_search=bus_meta,
        bus_trips=bus_trips,
        travel_advice_cards=travel_cards,
    )
