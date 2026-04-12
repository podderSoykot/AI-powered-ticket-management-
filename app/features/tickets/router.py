from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.features.ai.service import classify_support_ticket
from app.features.tickets.model import Ticket
from app.features.tickets.schemas import TicketCreate, TicketListPage, TicketOut, TicketUpdateStatus
from app.features.users.model import User
from app.services.cache import delete_key, delete_keys_match, get_json_safe, set_json_safe

router = APIRouter(prefix="/tickets", tags=["tickets"])


def _build_booking_details(payload: TicketCreate) -> str:
    details: list[str] = []
    booking_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    details.append(f"Booking Date Time: {booking_time}")
    if payload.passenger_name:
        details.append(f"Passenger Name: {payload.passenger_name}")
    if payload.bus_operator_name:
        details.append(f"Bus Operator: {payload.bus_operator_name}")
    if payload.bus_number:
        details.append(f"Bus Number: {payload.bus_number}")
    if payload.seat_numbers:
        details.append(f"Seats: {', '.join(payload.seat_numbers)}")
    if payload.seat_type:
        details.append(f"Seat Type: {payload.seat_type}")
    if payload.ac_type:
        details.append(f"AC Type: {payload.ac_type}")
    if payload.bus_type:
        details.append(f"Bus Type: {payload.bus_type}")
    if payload.amount is not None:
        details.append(f"Amount: {payload.amount} {payload.currency}")
    if payload.taxes is not None:
        details.append(f"Taxes: {payload.taxes} {payload.currency}")
    if payload.payment_status:
        details.append(f"Payment Status: {payload.payment_status}")
    if payload.payment_method:
        details.append(f"Payment Method: {payload.payment_method}")
    if payload.from_location:
        details.append(f"From: {payload.from_location}")
    if payload.to_location:
        details.append(f"To: {payload.to_location}")
    if payload.journey_date:
        details.append(f"Journey Date: {payload.journey_date}")
    if payload.departure_time:
        details.append(f"Departure Time: {payload.departure_time}")
    if payload.arrival_time:
        details.append(f"Arrival Time: {payload.arrival_time}")
    if payload.passenger_phone:
        details.append(f"Phone: {payload.passenger_phone}")
    if payload.passenger_email:
        details.append(f"Passenger Email: {payload.passenger_email}")
    if payload.passenger_id:
        details.append(f"Passenger ID: {payload.passenger_id}")
    if payload.qr_code:
        details.append(f"QR Code: {payload.qr_code}")
    if payload.barcode:
        details.append(f"Barcode: {payload.barcode}")
    if payload.booking_source:
        details.append(f"Booking Source: {payload.booking_source}")
    if payload.agent_details:
        details.append(f"Agent Details: {payload.agent_details}")
    if payload.cancellation_policy:
        details.append(f"Cancellation Policy: {payload.cancellation_policy}")
    if payload.refund_rules:
        details.append(f"Refund Rules: {payload.refund_rules}")
    if payload.boarding_rules:
        details.append(f"Boarding Rules: {payload.boarding_rules}")
    if payload.luggage_policy:
        details.append(f"Luggage Policy: {payload.luggage_policy}")
    if payload.live_tracking_url:
        details.append(f"Live Tracking URL: {payload.live_tracking_url}")
    details.append(f"Digital Ticket Enabled: {payload.digital_ticket_enabled}")
    details.append(f"Notifications Enabled: {payload.notifications_enabled}")
    details.append(f"Seat Selection Enabled: {payload.seat_selection_enabled}")
    if payload.operator_contact_number:
        details.append(f"Operator Contact: {payload.operator_contact_number}")
    if payload.support_helpline:
        details.append(f"Support Helpline: {payload.support_helpline}")
    if payload.notes:
        details.append(f"Notes: {payload.notes}")
    return "\n".join(details)


@router.post("", response_model=TicketOut)
async def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking_details = _build_booking_details(payload)
    full_description = payload.description
    if booking_details:
        full_description = f"{payload.description}\n\n--- Booking Details ---\n{booking_details}"

    ai = await classify_support_ticket(
        title=payload.title,
        description=payload.description,
        structured_context=booking_details or None,
        form_bus_operator=payload.bus_operator_name,
        form_from=payload.from_location,
        form_to=payload.to_location,
        form_journey_date=payload.journey_date,
    )
    entities = ai.extracted.model_dump()

    ticket = Ticket(
        title=payload.title,
        description=full_description,
        created_by=current_user.id,
        category=ai.primary_category,
        priority=ai.priority,
        ai_labels=ai.labels_as_strings(),
        ai_sentiment=ai.sentiment,
        routing_department=ai.department,
        ai_entities=entities,
        ai_confidence=float(ai.confidence),
        ai_model_used=ai.model_used,
    )
    db.add(ticket)
    await db.commit()
    await db.refresh(ticket)
    await delete_key("tickets:list")
    await delete_keys_match("tickets:list:*")
    return ticket


@router.get("", response_model=TicketListPage)
async def list_tickets(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("admin", "agent")),
    db: AsyncSession = Depends(get_db),
):
    cache_key = f"tickets:list:{limit}:{offset}"
    cached = await get_json_safe(cache_key)
    if cached is not None:
        return TicketListPage.model_validate(cached)

    total = await db.scalar(select(func.count(Ticket.id)))
    rows = await db.execute(
        select(Ticket).order_by(Ticket.created_at.desc()).limit(limit).offset(offset)
    )
    tickets = rows.scalars().all()
    items = [TicketOut.model_validate(t) for t in tickets]
    page = TicketListPage(
        items=items,
        total=int(total or 0),
        limit=limit,
        offset=offset,
    )
    await set_json_safe(cache_key, page.model_dump(mode="json"), ttl_seconds=20)
    return page


@router.get("/{ticket_id}", response_model=TicketOut)
async def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = row.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == "customer" and ticket.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized for this ticket")
    return ticket


@router.patch("/{ticket_id}/status", response_model=TicketOut)
async def update_ticket_status(
    ticket_id: int,
    payload: TicketUpdateStatus,
    _: User = Depends(require_roles("admin", "agent")),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = row.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    ticket.status = payload.status
    await db.commit()
    await db.refresh(ticket)
    await delete_key("tickets:list")
    await delete_keys_match("tickets:list:*")
    return ticket
