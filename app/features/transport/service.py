from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.features.transport.models import Booking, BookingLine, Bus, Route, Trip, TripSeat
from app.features.transport.schemas import (
    BookingLineOut,
    BookingOut,
    SeatRow,
    TicketOut,
    TripListItem,
    TripSeatCell,
    TripSeatMapOut,
)

# Normalized spellings treated as the same stop for search and segment checks.
_STOP_SYNONYMS: tuple[frozenset[str], ...] = (
    frozenset({"jessore", "joshore", "jashore"}),
    frozenset({"chittagong", "chattogram"}),
)


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def _same_stop(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if na == nb:
        return True
    for g in _STOP_SYNONYMS:
        if na in g and nb in g:
            return True
    return False


def _path_index(path: Sequence[str], place: str) -> int:
    for i, p in enumerate(path):
        if _same_stop(p, place):
            return i
    return -1


def parse_travel_date(value: str) -> date:
    """Parse trip date from ISO ``YYYY-MM-DD`` or slash form ``M/D/YY`` / ``M/D/YYYY`` (month first)."""
    v = (value or "").strip()
    if not v:
        raise ValueError("Date is required")
    try:
        return date.fromisoformat(v)
    except ValueError:
        pass
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2}|\d{4})", v)
    if not m:
        raise ValueError(
            "Invalid date. Use ISO YYYY-MM-DD (e.g. 2026-04-11) or M/D/YY (e.g. 4/11/26)."
        )
    month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year < 100:
        year += 2000
    return date(year, month, day)


def route_path_matches(path: Sequence[str], frm: str, to: str) -> bool:
    i = _path_index(path, frm)
    j = _path_index(path, to)
    if i < 0 or j < 0:
        return False
    return i < j


def _status_by_seat(seats: Iterable[TripSeat]) -> dict[int, str]:
    return {s.seat_number: s.status for s in seats}


def build_seat_map(trip_id: int, bus: Bus, seat_rows: list[TripSeat]) -> TripSeatMapOut:
    total = bus.total_seats
    status_map = _status_by_seat(seat_rows)
    rows: list[SeatRow] = []
    for start in range(0, total, 4):
        nums = list(range(start + 1, min(start + 5, total + 1)))
        cells = [
            TripSeatCell(seat_number=n, status=status_map.get(n, "available")) for n in nums
        ]
        left = cells[:2]
        right = cells[2:4]
        rows.append(SeatRow(left=left, right=right))
    return TripSeatMapOut(
        trip_id=trip_id,
        bus_name=bus.name,
        bus_number=bus.bus_number,
        license_number=bus.license_number,
        bus_type=bus.bus_type,
        total_seats=total,
        rows=rows,
    )


def build_seat_map_for_trip(trip: Trip, seats: list[TripSeat]) -> TripSeatMapOut:
    return build_seat_map(trip.id, trip.bus, seats)


async def ensure_trip_seats(session: AsyncSession, trip: Trip, total: int) -> None:
    existing = await session.scalar(select(func.count(TripSeat.id)).where(TripSeat.trip_id == trip.id))
    if existing and existing > 0:
        return
    for n in range(1, total + 1):
        session.add(TripSeat(trip_id=trip.id, seat_number=n, status="available"))


async def count_available_seats(session: AsyncSession, trip_id: int) -> int:
    q = await session.scalar(
        select(func.count(TripSeat.id)).where(
            TripSeat.trip_id == trip_id, TripSeat.status == "available"
        )
    )
    return int(q or 0)


async def trip_to_list_item(session: AsyncSession, trip: Trip) -> TripListItem:
    avail = await count_available_seats(session, trip.id)
    path = trip.route.ordered_path()
    return TripListItem(
        id=trip.id,
        bus_name=trip.bus.name,
        bus_number=trip.bus.bus_number,
        license_number=trip.bus.license_number,
        bus_type=trip.bus.bus_type,
        total_seats=trip.bus.total_seats,
        origin=trip.route.origin,
        destination=trip.route.destination,
        stops=trip.route.stops,
        path=path,
        departs_at=trip.departs_at,
        arrives_at=trip.arrives_at,
        ticket_price=Decimal(str(trip.ticket_price)),
        available_seats=avail,
    )


async def search_trips(
    session: AsyncSession,
    *,
    frm: str,
    to: str,
    on_date: date,
) -> list[TripListItem]:
    result = await session.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(cast(Trip.departs_at, Date) == on_date)
        .order_by(Trip.departs_at)
    )
    trips = result.scalars().unique().all()
    out: list[TripListItem] = []
    for trip in trips:
        path = trip.route.ordered_path()
        if not route_path_matches(path, frm, to):
            continue
        out.append(await trip_to_list_item(session, trip))
    return out


def booking_to_out(booking: Booking, lines: list[BookingLine]) -> BookingOut:
    return BookingOut(
        id=booking.id,
        ticket_code=booking.ticket_code,
        trip_id=booking.trip_id,
        total_amount=Decimal(str(booking.total_amount)),
        payment_method=booking.payment_method,
        payment_status=booking.payment_status,
        boarding_stop=booking.boarding_stop,
        alight_stop=booking.alight_stop,
        created_at=booking.created_at,
        lines=[
            BookingLineOut(
                seat_number=ln.seat_number,
                passenger_name=ln.passenger_name,
                passenger_phone=ln.passenger_phone,
                passenger_email=ln.passenger_email,
            )
            for ln in lines
        ],
    )


async def create_booking(
    session: AsyncSession,
    *,
    trip_id: int,
    user_id: int,
    passengers: list[tuple[int, str, str, str | None]],
    payment_method: str,
    payment_status: str,
    boarding_stop: str | None = None,
    alight_stop: str | None = None,
) -> BookingOut:
    trip_result = await session.execute(
        select(Trip).options(selectinload(Trip.bus), selectinload(Trip.route)).where(Trip.id == trip_id)
    )
    trip = trip_result.scalar_one_or_none()
    if not trip:
        raise ValueError("Trip not found")

    path = trip.route.ordered_path()
    if boarding_stop is not None or alight_stop is not None:
        if not boarding_stop or not alight_stop:
            raise ValueError("Provide both boarding_stop and alight_stop, or omit both.")
        if not route_path_matches(path, boarding_stop, alight_stop):
            raise ValueError(
                "boarding_stop and alight_stop must be two stops on this trip's route, "
                "in travel order (same direction as the bus)."
            )

    seat_numbers = [p[0] for p in passengers]
    if len(seat_numbers) != len(set(seat_numbers)):
        raise ValueError("Duplicate seat selection")

    max_seat = trip.bus.total_seats
    for sn in seat_numbers:
        if sn < 1 or sn > max_seat:
            raise ValueError(f"Seat {sn} is out of range for this bus")

    seats_result = await session.execute(
        select(TripSeat)
        .where(
            TripSeat.trip_id == trip_id,
            TripSeat.seat_number.in_(seat_numbers),
        )
        .with_for_update()
    )
    locked = {s.seat_number: s for s in seats_result.scalars().all()}
    if len(locked) != len(seat_numbers):
        raise ValueError("One or more seats are invalid")

    for sn in seat_numbers:
        seat = locked[sn]
        if seat.status != "available":
            raise ValueError(f"Seat {sn} is not available")

    unit = Decimal(str(trip.ticket_price))
    total = unit * len(passengers)

    booking = Booking(
        ticket_code=str(uuid.uuid4()),
        trip_id=trip_id,
        user_id=user_id,
        total_amount=float(total),
        payment_method=payment_method,
        payment_status=payment_status,
        boarding_stop=boarding_stop,
        alight_stop=alight_stop,
    )
    session.add(booking)
    await session.flush()

    for sn, name, phone, email in passengers:
        seat = locked[sn]
        seat.status = "booked"
        session.add(
            BookingLine(
                booking_id=booking.id,
                trip_seat_id=seat.id,
                seat_number=sn,
                passenger_name=name,
                passenger_phone=phone,
                passenger_email=email,
            )
        )

    await session.flush()
    lines_result = await session.execute(
        select(BookingLine).where(BookingLine.booking_id == booking.id)
    )
    lines = list(lines_result.scalars().all())
    return booking_to_out(booking, lines)


def build_ticket_out(booking: Booking, trip: Trip, lines: list[BookingLine]) -> TicketOut:
    route = trip.route
    mid = route.stops or []
    path = " → ".join([route.origin, *mid, route.destination])
    seg: str | None = None
    if booking.boarding_stop and booking.alight_stop:
        seg = f"{booking.boarding_stop} → {booking.alight_stop}"
    return TicketOut(
        ticket_code=booking.ticket_code,
        bus_name=trip.bus.name,
        bus_number=trip.bus.bus_number,
        license_number=trip.bus.license_number,
        seat_numbers=sorted(ln.seat_number for ln in lines),
        departs_at=trip.departs_at,
        arrives_at=trip.arrives_at,
        route_label=path,
        segment_label=seg,
        passengers=[
            BookingLineOut(
                seat_number=ln.seat_number,
                passenger_name=ln.passenger_name,
                passenger_phone=ln.passenger_phone,
                passenger_email=ln.passenger_email,
            )
            for ln in lines
        ],
        total_amount=Decimal(str(booking.total_amount)),
        payment_method=booking.payment_method,
        payment_status=booking.payment_status,
        qr_payload=booking.ticket_code,
    )
