import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.features.transport.models import Booking, BookingLine, Trip
from app.features.transport.schemas import BookingCreate, BookingOut, TripDetailOut, TripListItem, TripSeatMapOut
from app.features.transport.service import (
    booking_to_out,
    build_seat_map_for_trip,
    build_ticket_out,
    create_booking,
    parse_travel_date,
    search_trips,
    trip_to_list_item,
)
from app.features.users.model import User
from app.services.cache import get_json_safe, set_json_safe

router = APIRouter(prefix="/transport", tags=["transport"])

_IDEMPOTENCY_KEY_RE = re.compile(r"^[a-zA-Z0-9_-]{8,128}$")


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
    db: AsyncSession = Depends(get_db),
):
    try:
        travel_date = parse_travel_date(date_raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await search_trips(db, frm=frm.strip(), to=to.strip(), on_date=travel_date)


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

    passengers: list[tuple[int, str, str, str | None]] = [
        (p.seat_number, p.passenger_name, p.passenger_phone, p.passenger_email)
        for p in payload.passengers
    ]
    try:
        out = await create_booking(
            db,
            trip_id=payload.trip_id,
            user_id=current_user.id,
            passengers=passengers,
            payment_method=payload.payment_method,
            payment_status=payload.payment_status,
            boarding_stop=payload.boarding_stop,
            alight_stop=payload.alight_stop,
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await db.commit()
    if cache_key is not None:
        await set_json_safe(cache_key, out.model_dump(mode="json"), ttl_seconds=86400)
    return out


@router.get("/bookings/me", response_model=list[BookingOut])
async def list_my_bookings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Booking)
        .options(selectinload(Booking.lines))
        .where(Booking.user_id == current_user.id)
        .order_by(Booking.created_at.desc())
    )
    rows = result.scalars().unique().all()
    return [booking_to_out(b, list(b.lines)) for b in rows]


@router.get("/bookings/{booking_id}/ticket")
async def get_ticket(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(select(Booking).where(Booking.id == booking_id))
    booking = row.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized for this booking")

    trip_row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == booking.trip_id)
    )
    trip = trip_row.scalar_one()
    lines_row = await db.execute(select(BookingLine).where(BookingLine.booking_id == booking_id))
    lines = list(lines_row.scalars().all())
    return build_ticket_out(booking, trip, lines)
