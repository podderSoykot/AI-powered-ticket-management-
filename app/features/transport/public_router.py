import hashlib
import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.api.deps import get_current_user, require_roles
from app.db.session import SessionLocal, get_db
from app.features.transport.models import Booking, BookingLine, Trip
from app.features.transport.schemas import (
    AgentCashConfirmOut,
    AgentCommissionAccountOut,
    BookingCreate,
    BookingMeOut,
    BookingOut,
    CommissionPayoutRequestCreate,
    CommissionPayoutRequestOut,
    TripDetailOut,
    TripListItem,
    TripSeatMapOut,
)
from app.features.transport.service import (
    booking_me_to_out,
    booking_to_out,
    build_seat_map_for_trip,
    build_ticket_out,
    confirm_agent_cash_booking,
    create_agent_commission_payout_request,
    create_booking,
    get_agent_commission_account,
    parse_travel_date,
    render_ticket_print_html,
    resolve_or_create_walk_in_customer,
    search_trips,
    trip_to_list_item,
    user_avatar_public_url_for,
)
from app.features.users.model import User
from app.services.cache import get_json_safe, invalidate_transport_search_cache, set_json_safe

router = APIRouter(prefix="/transport", tags=["transport"])

_IDEMPOTENCY_KEY_RE = re.compile(r"^[a-zA-Z0-9_-]{8,128}$")


def _can_view_transport_ticket(
    booking: Booking,
    user: User,
    lines: list[BookingLine] | None = None,
) -> bool:
    if booking.user_id == user.id:
        return True
    if user.role == "admin":
        return True
    if user.role == "agent" and booking.sold_by_user_id == user.id:
        return True
    if lines and (user.email or "").strip():
        want = (user.email or "").strip().lower()
        for ln in lines:
            pe = ln.passenger_email
            if pe and str(pe).strip().lower() == want:
                return True
    return False


@router.get("/trips/search", response_model=list[TripListItem])
async def search_transport_trips(
    frm: Annotated[str, Query(min_length=1, alias="from", description="Origin city")],
    to: Annotated[str, Query(min_length=1, description="Destination city")],
    date_raw: Annotated[
        str,
        Query(
            alias="date",
            description=(
                "Travel calendar day: ISO ``YYYY-MM-DD`` (e.g. 2026-04-11), or slash "
                "``M/D/YYYY`` / ``M/D/YY`` — **month first** (e.g. ``04/11/2026`` → 11 April 2026)."
            ),
        ),
    ],
    limit: int = Query(default=100, ge=1, le=500, description="Max trips returned after route match"),
):
    try:
        travel_date = parse_travel_date(date_raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    cache_key = "trips:search:" + hashlib.sha256(
        f"{frm.strip().lower()}|{to.strip().lower()}|{date_raw}|{limit}".encode()
    ).hexdigest()
    # Redis first — no DB session yet (slow Redis must not hold a pool connection).
    cached = await get_json_safe(cache_key)
    if cached is not None:
        return [TripListItem.model_validate(x) for x in cached]
    async with SessionLocal() as db:
        items = await search_trips(
            db, frm=frm.strip(), to=to.strip(), on_date=travel_date, result_limit=limit
        )
    await set_json_safe(
        cache_key, [x.model_dump(mode="json") for x in items], ttl_seconds=15
    )
    return items


@router.get("/trips/{trip_id}", response_model=TripDetailOut)
async def get_trip_public(
    trip_id: int,
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route), selectinload(Trip.seats))
        .where(Trip.id == trip_id)
    )
    trip = row.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    seats = sorted(trip.seats, key=lambda s: s.seat_number)
    item = await trip_to_list_item(db, trip)
    seat_map = build_seat_map_for_trip(trip, seats)
    return TripDetailOut(**item.model_dump(), seat_map=seat_map)


@router.get("/trips/{trip_id}/seat-map", response_model=TripSeatMapOut)
async def get_seat_map(
    trip_id: int,
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.seats))
        .where(Trip.id == trip_id)
    )
    trip = row.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    seats = sorted(trip.seats, key=lambda s: s.seat_number)
    return build_seat_map_for_trip(trip, seats)


@router.post("/bookings", response_model=BookingOut)
async def book_trip(
    payload: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cache_key: str | None = None
    if idempotency_key is not None:
        ik = idempotency_key.strip()
        if not _IDEMPOTENCY_KEY_RE.fullmatch(ik):
            raise HTTPException(
                status_code=400,
                detail="Idempotency-Key must be 8–128 characters (letters, digits, underscore, hyphen).",
            )
        cache_key = f"transport:booking:idemp:{current_user.id}:{ik}"
        cached = await get_json_safe(cache_key)
        if cached is not None:
            return BookingOut.model_validate(cached)

    effective_user_id = current_user.id
    sold_by_uid: int | None = None
    pay_method = payload.payment_method
    pay_status = payload.payment_status
    walk_in = payload.walk_in_buyer

    if walk_in is not None and current_user.role not in ("agent", "admin"):
        raise HTTPException(
            status_code=400,
            detail="walk_in_buyer is only for staff counter sales (agent or admin desk).",
        )

    if current_user.role == "agent":
        counter_sale = payload.buyer_user_id is not None or walk_in is not None
        if counter_sale and len(payload.passengers) > 5:
            raise HTTPException(
                status_code=400,
                detail="Counter sales are limited to 5 seats per booking.",
            )
        if payload.buyer_user_id is not None:
            effective_user_id = payload.buyer_user_id
            sold_by_uid = current_user.id
            pay_method = "pay_later"
            pay_status = "pending"
        elif walk_in is not None:
            try:
                effective_user_id = await resolve_or_create_walk_in_customer(db, walk_in)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            sold_by_uid = current_user.id
            pay_method = "pay_later"
            pay_status = "pending"
        else:
            # No buyer / walk-in: agent books like a customer (e.g. public trip page).
            effective_user_id = current_user.id
            sold_by_uid = None
    elif current_user.role == "admin" and walk_in is not None:
        if len(payload.passengers) > 5:
            raise HTTPException(
                status_code=400,
                detail="Counter sales are limited to 5 seats per booking.",
            )
        try:
            effective_user_id = await resolve_or_create_walk_in_customer(db, walk_in)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        sold_by_uid = current_user.id
        pay_method = "pay_later"
        pay_status = "pending"
    elif payload.buyer_user_id is not None:
        if current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Only an admin may set buyer_user_id.")
        effective_user_id = payload.buyer_user_id

    if effective_user_id != current_user.id:
        buyer_row = await db.execute(select(User).where(User.id == effective_user_id))
        if buyer_row.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Buyer user not found")

    if walk_in is not None and current_user.role in ("agent", "admin"):
        email_norm = str(walk_in.email).strip().lower()
        passengers: list[tuple[int, str, str, str | None]] = [
            (
                p.seat_number,
                walk_in.full_name.strip(),
                walk_in.phone.strip(),
                email_norm,
            )
            for p in payload.passengers
        ]
    else:
        passengers = [
            (p.seat_number, p.passenger_name, p.passenger_phone, p.passenger_email)
            for p in payload.passengers
        ]

    # Self-service web bookings (customer or staff booking for themselves): no cash; paid only via e-wallets/card.
    self_service = (
        sold_by_uid is None
        and walk_in is None
        and effective_user_id == current_user.id
    )
    if self_service:
        if pay_method == "cash":
            raise HTTPException(
                status_code=400,
                detail="Cash is only for counter sales. Choose pay later or an electronic method (e.g. bKash).",
            )
        if pay_status == "paid" and pay_method not in ("bkash", "nagad", "card"):
            raise HTTPException(
                status_code=400,
                detail="Paid self-service bookings must use bKash, Nagad, or card (not pay_later).",
            )

    try:
        out = await create_booking(
            db,
            trip_id=payload.trip_id,
            user_id=effective_user_id,
            passengers=passengers,
            payment_method=pay_method,
            payment_status=pay_status,
            boarding_stop=payload.boarding_stop,
            alight_stop=payload.alight_stop,
            sold_by_user_id=sold_by_uid,
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await db.commit()
    await invalidate_transport_search_cache()
    if cache_key is not None:
        await set_json_safe(cache_key, out.model_dump(mode="json"), ttl_seconds=86400)
    return out


@router.get("/bookings/me", response_model=list[BookingMeOut])
async def list_my_bookings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bookings you own, counter sales you recorded as agent/admin, or tickets listing your email on a seat."""
    uid = current_user.id
    email_norm = (current_user.email or "").strip().lower()

    visibility = [
        Booking.user_id == uid,
        Booking.sold_by_user_id == uid,
    ]
    if email_norm:
        visibility.append(
            exists(
                select(1)
                .select_from(BookingLine)
                .where(
                    BookingLine.booking_id == Booking.id,
                    func.lower(BookingLine.passenger_email) == email_norm,
                )
            )
        )

    # joinedload: one SQL round-trip (selectinload would issue extra queries per remote DB RTT).
    result = await db.execute(
        select(Booking)
        .options(
            joinedload(Booking.lines),
            joinedload(Booking.trip).joinedload(Trip.bus),
            joinedload(Booking.trip).joinedload(Trip.route),
        )
        .where(or_(*visibility))
        .order_by(Booking.created_at.desc())
        .limit(300)
    )
    rows = result.unique().scalars().all()
    return [booking_me_to_out(b, list(b.lines), b.trip) for b in rows]


@router.get("/bookings/{booking_id}/ticket")
async def get_ticket(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(
        select(Booking).options(selectinload(Booking.lines)).where(Booking.id == booking_id)
    )
    booking = row.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    lines = list(booking.lines)
    if not _can_view_transport_ticket(booking, current_user, lines):
        raise HTTPException(status_code=403, detail="Not authorized for this booking")

    trip_row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == booking.trip_id)
    )
    trip = trip_row.scalar_one()
    av = await user_avatar_public_url_for(db, booking.user_id)
    return build_ticket_out(booking, trip, lines, buyer_avatar_url=av)


@router.get("/bookings/{booking_id}/ticket/print", response_class=HTMLResponse)
async def print_ticket_html(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(
        select(Booking).options(selectinload(Booking.lines)).where(Booking.id == booking_id)
    )
    booking = row.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    lines = list(booking.lines)
    if not _can_view_transport_ticket(booking, current_user, lines):
        raise HTTPException(status_code=403, detail="Not authorized for this booking")
    trip_row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == booking.trip_id)
    )
    trip = trip_row.scalar_one()
    av = await user_avatar_public_url_for(db, booking.user_id)
    ticket = build_ticket_out(booking, trip, lines, buyer_avatar_url=av)
    return HTMLResponse(
        render_ticket_print_html(
            ticket,
            booking_id,
            trip_id=booking.trip_id,
            buyer_user_id=booking.user_id,
            sold_by_user_id=booking.sold_by_user_id,
        )
    )


@router.get("/agent/commission-account", response_model=AgentCommissionAccountOut)
async def agent_commission_account(
    staff: User = Depends(require_roles("agent", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Counter staff: total commission from cash-confirmed sales, reserved by payout requests, and history."""
    return await get_agent_commission_account(db, staff.id)


@router.post("/agent/commission-account/requests", response_model=CommissionPayoutRequestOut)
async def agent_request_commission_payout(
    payload: CommissionPayoutRequestCreate,
    staff: User = Depends(require_roles("agent", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Submit a request to the admin to release commission (up to your available balance)."""
    try:
        out = await create_agent_commission_payout_request(
            db,
            agent_user_id=staff.id,
            amount_bdt=payload.amount_bdt,
            agent_note=payload.agent_note,
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await db.commit()
    return out


@router.post("/agent/bookings/{booking_id}/confirm-cash", response_model=AgentCashConfirmOut)
async def agent_confirm_cash_sale(
    booking_id: int,
    staff: User = Depends(require_roles("agent", "admin")),
    db: AsyncSession = Depends(get_db),
):
    """Mark a pending counter sale as paid in cash and record a 10% commission for the seller."""
    try:
        ticket, comm = await confirm_agent_cash_booking(
            db, booking_id=booking_id, agent_user_id=staff.id
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await db.commit()
    await invalidate_transport_search_cache()
    return AgentCashConfirmOut(ticket=ticket, agent_commission_bdt=comm)
