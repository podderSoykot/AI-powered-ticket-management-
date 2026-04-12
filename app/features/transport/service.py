from __future__ import annotations

import base64
import html
import io
import json
import re
import secrets
import uuid

import segno
from collections.abc import Iterable, Sequence
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from app.core.security import get_password_hash
from app.core.timing import async_timed_section
from app.features.transport.models import (
    AgentCommissionPayoutRequest,
    Booking,
    BookingLine,
    Bus,
    Route,
    Trip,
    TripSeat,
)
from app.features.transport.schemas import (
    AdminCommissionPayoutRequestRow,
    AgentCommissionAccountOut,
    AgentWalkInContact,
    BookingLineOut,
    BookingMeOut,
    BookingOut,
    CommissionPayoutRequestOut,
    SeatRow,
    TicketOut,
    TripListItem,
    TripSeatCell,
    TripSeatMapOut,
)
from app.features.media.router import avatar_url_if_file_exists
from app.features.users.model import User

# Normalized spellings treated as the same stop for search and segment checks.
# Include common typos (e.g. ``chitagong``) so NLP search still matches DB routes.
_STOP_SYNONYMS: tuple[frozenset[str], ...] = (
    frozenset({"jessore", "joshore", "jashore", "jessor", "jesshore"}),
    frozenset(
        {
            "chittagong",
            "chattogram",
            "chitagong",
            "chittagang",
            "chatogram",
            "chattagong",
            "chitogram",
            "chittogram",
            "chittogong",
            "chattragram",
        }
    ),
)


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def _canonical_stop_key(place: str) -> str:
    """Map any known synonym / typo variant to a stable token for equality."""
    n = _norm(place)
    for i, g in enumerate(_STOP_SYNONYMS):
        if n in g:
            return f"::__stop_syn_{i}__::"
    return n


def _same_stop(a: str, b: str) -> bool:
    na, nb = _norm(a), _norm(b)
    if na == nb:
        return True
    ca, cb = _canonical_stop_key(a), _canonical_stop_key(b)
    if ca == cb:
        return True
    # Light fuzzy match for long single-token place names (misspellings not in synonym sets).
    if min(len(na), len(nb)) >= 4 and max(len(na), len(nb)) <= 22:
        if SequenceMatcher(None, na, nb).ratio() >= 0.9:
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


async def count_available_seats_batch(
    session: AsyncSession, trip_ids: Sequence[int]
) -> dict[int, int]:
    """One grouped query instead of N per-trip counts (used by search + admin trip lists)."""
    ids = [i for i in trip_ids if i]
    if not ids:
        return {}
    rows = await session.execute(
        select(TripSeat.trip_id, func.count(TripSeat.id))
        .where(TripSeat.trip_id.in_(ids), TripSeat.status == "available")
        .group_by(TripSeat.trip_id)
    )
    return {int(tid): int(c or 0) for tid, c in rows.all()}


def trip_to_list_item_sync(trip: Trip, available_seats: int) -> TripListItem:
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
        available_seats=available_seats,
    )


async def trip_to_list_item(
    session: AsyncSession, trip: Trip, *, available_seats: int | None = None
) -> TripListItem:
    if available_seats is None:
        available_seats = await count_available_seats(session, trip.id)
    return trip_to_list_item_sync(trip, available_seats)


async def trips_to_list_items(
    session: AsyncSession, trips: Sequence[Trip]
) -> list[TripListItem]:
    """Batched seat counts for many trips (avoids N+1 round-trips)."""
    tlist = list(trips)
    if not tlist:
        return []
    counts = await count_available_seats_batch(session, [t.id for t in tlist])
    return [trip_to_list_item_sync(t, counts.get(t.id, 0)) for t in tlist]


async def search_trips(
    session: AsyncSession,
    *,
    frm: str,
    to: str,
    on_date: date,
    result_limit: int = 100,
    day_row_cap: int = 500,
) -> list[TripListItem]:
    # Range filter uses departs_at index; ``cast(..., Date) == ...`` often cannot.
    cap = max(1, min(day_row_cap, 2000))
    lim = max(1, min(result_limit, 500))
    day_start = datetime.combine(on_date, time.min)
    day_end = day_start + timedelta(days=1)

    day_trip_ids = select(Trip.id).where(
        Trip.departs_at >= day_start, Trip.departs_at < day_end
    )
    avail_sq = (
        select(
            TripSeat.trip_id.label("tid"),
            func.count(TripSeat.id).label("acount"),
        )
        .where(
            TripSeat.status == "available",
            TripSeat.trip_id.in_(day_trip_ids),
        )
        .group_by(TripSeat.trip_id)
    ).subquery()

    # One round-trip: trip + route + bus + available seat counts (avoids selectinload + extra COUNT query).
    stmt = (
        select(Trip, func.coalesce(avail_sq.c.acount, 0).label("available_seats"))
        .join(Trip.route)
        .join(Trip.bus)
        .outerjoin(avail_sq, avail_sq.c.tid == Trip.id)
        .options(contains_eager(Trip.route), contains_eager(Trip.bus))
        .where(Trip.departs_at >= day_start, Trip.departs_at < day_end)
        .order_by(Trip.departs_at)
        .limit(cap)
    )

    matching: list[tuple[Trip, int]] = []
    async with async_timed_section("search_trips.load_day_rows", day_cap=cap):
        rows = (await session.execute(stmt)).all()

    async with async_timed_section(
        "search_trips.python_route_filter", loaded=len(rows), result_limit=lim
    ):
        for trip, avail in rows:
            path = trip.route.ordered_path()
            if route_path_matches(path, frm, to):
                matching.append((trip, int(avail)))
                if len(matching) >= lim:
                    break

    if not matching:
        return []
    return [trip_to_list_item_sync(t, a) for t, a in matching]


async def resolve_or_create_walk_in_customer(db: AsyncSession, contact: AgentWalkInContact) -> int:
    """Return ``users.id`` for an existing customer with this email, or create a minimal customer row."""
    email_norm = str(contact.email).strip().lower()
    row = await db.execute(select(User).where(User.email == email_norm))
    existing = row.scalar_one_or_none()
    if existing is not None:
        if existing.role != "customer":
            raise ValueError(
                "That email is already used by a staff account. Use a different email or buyer_user_id."
            )
        return existing.id
    user = User(
        email=email_norm,
        full_name=contact.full_name.strip(),
        role="customer",
        hashed_password=get_password_hash(secrets.token_urlsafe(24)),
    )
    db.add(user)
    await db.flush()
    return user.id


def booking_to_out(booking: Booking, lines: list[BookingLine]) -> BookingOut:
    ac = getattr(booking, "agent_commission_bdt", None)
    return BookingOut(
        id=booking.id,
        ticket_code=booking.ticket_code,
        trip_id=booking.trip_id,
        total_amount=Decimal(str(booking.total_amount)),
        payment_method=booking.payment_method,
        payment_status=booking.payment_status,
        boarding_stop=booking.boarding_stop,
        alight_stop=booking.alight_stop,
        sold_by_user_id=getattr(booking, "sold_by_user_id", None),
        agent_commission_bdt=Decimal(str(ac)) if ac is not None else None,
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


def booking_me_to_out(booking: Booking, lines: list[BookingLine], trip: Trip) -> BookingMeOut:
    base = booking_to_out(booking, lines)
    route = trip.route
    mid = route.stops or []
    route_label = " → ".join([route.origin, *mid, route.destination])
    dep = trip.departs_at
    arr = trip.arrives_at
    start_time = dep.time().isoformat(timespec="seconds")
    names = list(dict.fromkeys(ln.passenger_name for ln in lines))
    customer_name = ", ".join(names) if names else ""
    phones = list(dict.fromkeys(ln.passenger_phone for ln in lines))
    customer_phone = ", ".join(phones) if phones else ""
    emails = [ln.passenger_email for ln in lines if ln.passenger_email]
    customer_email = str(emails[0]).strip() if emails else None
    return BookingMeOut(
        id=base.id,
        ticket_code=base.ticket_code,
        trip_id=base.trip_id,
        total_amount=base.total_amount,
        payment_method=base.payment_method,
        payment_status=base.payment_status,
        boarding_stop=base.boarding_stop,
        alight_stop=base.alight_stop,
        sold_by_user_id=base.sold_by_user_id,
        agent_commission_bdt=base.agent_commission_bdt,
        created_at=base.created_at,
        lines=base.lines,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_email=customer_email,
        route_label=route_label,
        bus_name=trip.bus.name,
        bus_number=trip.bus.bus_number,
        license_number=trip.bus.license_number,
        departs_at=dep,
        arrives_at=arr,
        start_time=start_time,
        travel_date=dep.date(),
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
    sold_by_user_id: int | None = None,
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
        sold_by_user_id=sold_by_user_id,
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


async def user_avatar_public_url_for(session: AsyncSession, user_id: int) -> str | None:
    raw = await session.scalar(select(User.avatar_url).where(User.id == user_id))
    return avatar_url_if_file_exists(raw)


def build_ticket_out(
    booking: Booking,
    trip: Trip,
    lines: list[BookingLine],
    *,
    buyer_avatar_url: str | None = None,
) -> TicketOut:
    route = trip.route
    mid = route.stops or []
    path = " → ".join([route.origin, *mid, route.destination])
    seg: str | None = None
    if booking.boarding_stop and booking.alight_stop:
        seg = f"{booking.boarding_stop} → {booking.alight_stop}"
    ac = getattr(booking, "agent_commission_bdt", None)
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
        buyer_avatar_url=buyer_avatar_url,
        qr_payload=booking.ticket_code,
        agent_commission_bdt=Decimal(str(ac)) if ac is not None else None,
    )


def _ticket_dt_display(dt: datetime) -> str:
    return dt.strftime("%a %d %b %Y · %H:%M")


def _payment_badges_html(method: str, status: str) -> str:
    st = (status or "").strip().lower()
    cls = "badge"
    if st == "paid":
        cls += " badge--paid"
    elif st == "pending":
        cls += " badge--pending"
    else:
        cls += " badge--neutral"
    return (
        f'<span class="badge badge--method">{html.escape(method)}</span>'
        f'<span class="{cls}">{html.escape(status)}</span>'
    )


_QR_COMPANY_PAYLOAD_MAX = 1900


def _qr_svg_data_url(payload: str, *, scale: int = 3, error: str = "m") -> str:
    q = segno.make(payload, error=error)
    buf = io.BytesIO()
    q.save(buf, kind="svg", scale=scale, xmldecl=False)
    inner = base64.standard_b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{inner}"


def _company_manifest_qr_payload(
    ticket: TicketOut,
    *,
    booking_id: int,
    trip_id: int,
    buyer_user_id: int,
    sold_by_user_id: int | None,
) -> str:
    """Minified JSON string for the company-copy QR (not printed on the page)."""
    comm = ticket.agent_commission_bdt
    manifest: dict = {
        "schema": "busko.ticket.manifest/v1",
        "booking_id": booking_id,
        "trip_id": trip_id,
        "ticket_code": ticket.ticket_code,
        "buyer_user_id": buyer_user_id,
        "sold_by_user_id": sold_by_user_id,
        "departs_at": ticket.departs_at.isoformat(),
        "arrives_at": ticket.arrives_at.isoformat(),
        "route_label": ticket.route_label,
        "segment_label": ticket.segment_label,
        "bus": {
            "name": ticket.bus_name,
            "number": ticket.bus_number,
            "license": ticket.license_number,
        },
        "seats": ticket.seat_numbers,
        "total_amount_bdt": str(ticket.total_amount),
        "payment_method": ticket.payment_method,
        "payment_status": ticket.payment_status,
        "agent_commission_bdt": str(comm) if comm is not None else None,
        "passengers": [
            {
                "seat": ln.seat_number,
                "name": ln.passenger_name,
                "phone": ln.passenger_phone,
                "email": ln.passenger_email,
            }
            for ln in ticket.passengers
        ],
    }
    full = json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
    if len(full) <= _QR_COMPANY_PAYLOAD_MAX:
        return full
    mini = {
        "schema": "busko.ticket.manifest/v1",
        "booking_id": booking_id,
        "trip_id": trip_id,
        "ticket_code": ticket.ticket_code,
        "note": "manifest_truncated_for_qr",
    }
    return json.dumps(mini, ensure_ascii=False, separators=(",", ":"))


def render_ticket_print_html(
    ticket: TicketOut,
    booking_id: int,
    *,
    trip_id: int,
    buyer_user_id: int,
    sold_by_user_id: int | None,
) -> str:
    """Printable HTML: passenger copy + company copy with scannable QRs (company manifest JSON is QR-only)."""
    photo_block = ""
    if ticket.buyer_avatar_url:
        src = html.escape(ticket.buyer_avatar_url, quote=True)
        photo_block = (
            f'<div class="ticket-photo"><img class="ticket-photo__img" src="{src}" alt="" width="112" height="112"/></div>'
        )
    seats_plain = ", ".join(str(s) for s in ticket.seat_numbers)
    seat_pills = "".join(f'<span class="seat-pill">{s}</span>' for s in ticket.seat_numbers)
    pax_rows = "".join(
        f"<tr><td>{html.escape(p.passenger_name)}</td>"
        f"<td>{html.escape(p.passenger_phone)}</td>"
        f"<td class=\"num\">{p.seat_number}</td></tr>"
        for p in ticket.passengers
    )
    seg_block = ""
    if ticket.segment_label:
        seg_block = (
            f'<p class="route-seg"><span class="route-seg__label">Your segment</span>'
            f'{html.escape(ticket.segment_label)}</p>'
        )
    sold_line = ""
    if sold_by_user_id is not None:
        sold_line = (
            f'<div class="kv"><span class="kv__k">Sold by (user id)</span>'
            f'<span class="kv__v mono">{sold_by_user_id}</span></div>'
        )
    company_qr_text = _company_manifest_qr_payload(
        ticket,
        booking_id=booking_id,
        trip_id=trip_id,
        buyer_user_id=buyer_user_id,
        sold_by_user_id=sold_by_user_id,
    )
    passenger_qr_text = f"BTP1|{ticket.ticket_code}"
    qr_passenger = _qr_svg_data_url(passenger_qr_text, scale=3)
    qr_company = _qr_svg_data_url(
        company_qr_text,
        scale=4,
        error="l" if len(company_qr_text) > 800 else "m",
    )
    dep_s = html.escape(_ticket_dt_display(ticket.departs_at))
    arr_s = html.escape(_ticket_dt_display(ticket.arrives_at))
    badges = _payment_badges_html(ticket.payment_method, ticket.payment_status)
    qr_passenger_block = (
        f'<div class="qr-card qr-card--passenger"><p class="qr-card__title">Boarding</p>'
        f'<img class="qr-card__img" src="{html.escape(qr_passenger, quote=True)}" alt="" width="168" height="168"/>'
        f'<p class="qr-card__hint">Scan at the gate</p></div>'
    )
    qr_company_block = (
        f'<div class="qr-card qr-card--dark"><p class="qr-card__title">Manifest QR</p>'
        f'<div class="qr-card__quiet"><img class="qr-card__img qr-card__img--company" '
        f'src="{html.escape(qr_company, quote=True)}" alt="Company manifest QR code" '
        f'width="200" height="200"/></div>'
        f'<p class="qr-card__hint">Black-on-white for scanning · ops</p></div>'
    )
    issued_s = html.escape(
        datetime.now(timezone.utc).strftime("%d %b %Y · %H:%M UTC"),
    )
    detail_block = f"""<article class="sheet sheet--passenger">
  <header class="sheet__head sheet__head--passenger">
    <h1 class="sheet__title">Your ticket</h1>
    <span class="pill">Keep this section</span>
  </header>
  <div class="pax-top">
    <div class="pax-hero">
      <div class="sheet__route-block sheet__route-block--tight">
        <p class="sheet__route">{html.escape(ticket.route_label)}</p>
        {seg_block}
        <div class="time-pair">
          <div class="time-pair__item">
            <span class="time-pair__label">Departs</span>
            <span class="time-pair__value">{dep_s}</span>
          </div>
          <div class="time-pair__item">
            <span class="time-pair__label">Arrives</span>
            <span class="time-pair__value">{arr_s}</span>
          </div>
        </div>
      </div>
      <div class="pax-key">
        <p class="pax-key__label">Ticket code</p>
        <p class="pax-key__code mono">{html.escape(ticket.ticket_code)}</p>
        <p class="pax-key__issued">Issued {issued_s}</p>
        <p class="pax-bus"><span class="pax-bus__label">Vehicle</span>
          {html.escape(ticket.bus_name)} · {html.escape(ticket.bus_number)} · {html.escape(ticket.license_number)}</p>
        <div class="fact-strip">
          <div class="fact-strip__item">
            <span class="fact-strip__label">Seats</span>
            <div class="seat-list">{seat_pills}</div>
          </div>
          <div class="fact-strip__item">
            <span class="fact-strip__label">Fare</span>
            <span class="amount">৳{html.escape(str(ticket.total_amount))}</span>
          </div>
          <div class="fact-strip__item fact-strip__item--wide">
            <span class="fact-strip__label">Payment</span>
            <div class="badges-wrap">{badges}</div>
          </div>
        </div>
        <table class="data-table data-table--pax">
          <thead><tr><th>Passenger</th><th>Phone</th><th class="num">Seat</th></tr></thead>
          <tbody>{pax_rows}</tbody>
        </table>
        <p class="pax-foot">Boarding: show this QR or give your ticket code. Bring a valid photo ID. For changes or refunds, contact the operator and quote your ticket code.</p>
      </div>
    </div>
    <aside class="pax-aside">
      {qr_passenger_block}
      {photo_block}
    </aside>
  </div>
</article>"""
    company_rows = "".join(
        f"<tr><td class=\"num\">{p.seat_number}</td><td>{html.escape(p.passenger_name)}</td>"
        f"<td>{html.escape(p.passenger_phone)}</td></tr>"
        for p in ticket.passengers
    )
    company_block = f"""<article class="sheet sheet--company">
  <header class="sheet__head sheet__head--company">
    <div class="sheet__head-text">
      <p class="sheet__eyebrow">Internal</p>
      <h1 class="sheet__title">Company / driver copy</h1>
    </div>
    <div class="sheet__head-aside">
      <span class="pill pill--company">Retain for records</span>
    </div>
  </header>
  <div class="company-summary">
    <div class="kv"><span class="kv__k">Booking</span><span class="kv__v mono">#{booking_id}</span></div>
    <div class="kv"><span class="kv__k">Trip</span><span class="kv__v mono">#{trip_id}</span></div>
    <div class="kv"><span class="kv__k">Buyer user</span><span class="kv__v mono">{buyer_user_id}</span></div>
    {sold_line}
    <div class="kv"><span class="kv__k">Ticket code</span><span class="kv__v mono">{html.escape(ticket.ticket_code)}</span></div>
    <div class="kv"><span class="kv__k">Seats</span><span class="kv__v">{html.escape(seats_plain)}</span></div>
    <div class="kv"><span class="kv__k">Total</span><span class="kv__v amount">৳{html.escape(str(ticket.total_amount))}</span></div>
    <div class="kv"><span class="kv__k">Payment</span><span class="kv__v badges-wrap">{badges}</span></div>
  </div>
  <p class="machine-hint">Manifest data is encoded in the QR only (scan for operations).</p>
  <div class="company-qr-wrap">{qr_company_block}</div>
  <table class="data-table data-table--compact">
    <thead><tr><th class="num">Seat</th><th>Name</th><th>Phone</th></tr></thead>
    <tbody>{company_rows}</tbody>
  </table>
</article>"""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/><title>Ticket {html.escape(ticket.ticket_code)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
  :root {{
    --ink: #0f172a;
    --muted: #64748b;
    --line: #e2e8f0;
    --surface: #f8fafc;
    --passenger-top: #0c4a6e;
    --passenger-top-2: #075985;
    --passenger-tint: #e0f2fe;
    --company-top: #3730a3;
    --company-top-2: #4338ca;
    --company-tint: #eef2ff;
    --card: #ffffff;
    --shadow: 0 1px 3px rgba(15, 23, 42, 0.08), 0 4px 14px rgba(15, 23, 42, 0.06);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    margin: 0;
    padding: 1.25rem 1rem 2rem;
    color: var(--ink);
    background: linear-gradient(180deg, #f1f5f9 0%, #e2e8f0 100%);
    line-height: 1.45;
    -webkit-font-smoothing: antialiased;
  }}
  .mono {{ font-family: ui-monospace, "Cascadia Code", "Segoe UI Mono", monospace; font-size: 0.92em; }}
  .no-print {{ margin-bottom: 1rem; }}
  .no-print button {{
    font: inherit;
    padding: 0.5rem 1rem;
    border-radius: 0.5rem;
    border: none;
    background: linear-gradient(180deg, var(--passenger-top), var(--passenger-top-2));
    color: #fff;
    cursor: pointer;
    font-weight: 600;
    box-shadow: var(--shadow);
  }}
  .no-print button:hover {{ filter: brightness(1.06); }}
  .sheet {{
    max-width: 52rem;
    margin: 0 auto 1.25rem;
    background: var(--card);
    border-radius: 1rem;
    overflow: hidden;
    box-shadow: var(--shadow);
    border: 1px solid var(--line);
  }}
  .sheet--company {{ border-color: #c7d2fe; }}
  .sheet__head {{
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.75rem 1rem;
    padding: 1rem 1.25rem 1.1rem;
    color: #fff;
  }}
  .sheet__head--passenger {{
    background: linear-gradient(115deg, var(--passenger-top) 0%, var(--passenger-top-2) 55%, #0369a1 100%);
  }}
  .sheet__head--company {{
    background: linear-gradient(115deg, var(--company-top) 0%, var(--company-top-2) 50%, #4f46e5 100%);
  }}
  .sheet__eyebrow {{
    margin: 0 0 0.2rem;
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    opacity: 0.88;
  }}
  .sheet__title {{
    margin: 0;
    font-size: 1.35rem;
    font-weight: 700;
    letter-spacing: -0.02em;
  }}
  .pill {{
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 600;
    padding: 0.35rem 0.65rem;
    border-radius: 999px;
    background: rgba(255,255,255,0.2);
    border: 1px solid rgba(255,255,255,0.35);
  }}
  .pax-top {{
    display: grid;
    grid-template-columns: 1fr 12.5rem;
    gap: 1.25rem 1.5rem;
    align-items: start;
    padding: 0 1.25rem 1.25rem;
  }}
  .pax-hero {{ min-width: 0; }}
  .pax-aside {{
    position: sticky;
    top: 0.5rem;
    text-align: center;
  }}
  .pax-aside .ticket-photo {{ margin-top: 1rem; }}
  .sheet__route-block {{
    padding: 1.1rem 1.25rem 1rem;
    background: linear-gradient(180deg, var(--passenger-tint) 0%, #fff 100%);
  }}
  .sheet__route-block--tight {{
    margin: 0 -1.25rem 1rem;
    padding: 1rem 1.25rem 1.05rem;
    border-bottom: 1px solid var(--line);
  }}
  .pax-key__label {{
    margin: 0 0 0.25rem;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }}
  .pax-key__code {{
    margin: 0 0 0.35rem;
    font-size: 0.95rem;
    font-weight: 700;
    word-break: break-all;
    line-height: 1.35;
    letter-spacing: -0.02em;
    color: var(--ink);
  }}
  .pax-key__issued {{
    margin: 0 0 0.85rem;
    font-size: 0.72rem;
    color: var(--muted);
  }}
  .pax-bus {{
    margin: 0 0 0.5rem;
    font-size: 0.92rem;
    line-height: 1.45;
    font-weight: 500;
  }}
  .pax-bus__label {{
    display: block;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    margin-bottom: 0.2rem;
    font-weight: 600;
  }}
  .fact-strip {{
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 1rem 1.75rem;
    padding: 0.75rem 0;
    margin: 0 0 1rem;
    border-top: 1px solid var(--line);
    border-bottom: 1px solid var(--line);
  }}
  .fact-strip__item {{ min-width: 4.5rem; }}
  .fact-strip__item--wide {{ flex: 1 1 8rem; min-width: 10rem; }}
  .fact-strip__label {{
    display: block;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    margin-bottom: 0.25rem;
  }}
  .data-table--pax {{ margin-top: 0; }}
  .pax-foot {{
    margin: 1rem 0 0;
    padding-top: 0.85rem;
    border-top: 1px solid var(--line);
    font-size: 0.78rem;
    color: var(--muted);
    line-height: 1.55;
  }}
  .sheet--company .sheet__route-block {{
    background: linear-gradient(180deg, var(--company-tint) 0%, #fff 100%);
  }}
  .sheet__route {{
    margin: 0 0 0.5rem;
    font-size: 1.05rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    line-height: 1.35;
  }}
  .route-seg {{
    margin: 0 0 0.85rem;
    font-size: 0.88rem;
    color: var(--muted);
  }}
  .route-seg__label {{
    display: block;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--passenger-top);
    margin-bottom: 0.2rem;
  }}
  .sheet--company .route-seg__label {{ color: var(--company-top); }}
  .time-pair {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.75rem;
  }}
  .time-pair__item {{
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 0.65rem;
    padding: 0.65rem 0.85rem;
  }}
  .time-pair__label {{
    display: block;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    margin-bottom: 0.25rem;
  }}
  .time-pair__value {{
    font-weight: 600;
    font-size: 0.92rem;
  }}
  .company-qr-wrap {{
    display: flex;
    justify-content: center;
    padding: 0.5rem 1.25rem 1rem;
  }}
  @media (max-width: 42rem) {{
    .pax-top {{ grid-template-columns: 1fr; }}
    .pax-aside {{ position: static; order: -1; max-width: 16rem; margin: 0 auto; }}
  }}
  .id-strip {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 1rem;
  }}
  .id-strip__block {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 0.5rem;
    padding: 0.5rem 0.75rem;
    min-width: 6rem;
  }}
  .id-strip__block--grow {{ flex: 1 1 12rem; }}
  .id-strip__label {{
    display: block;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    margin-bottom: 0.15rem;
  }}
  .id-strip__value {{ font-weight: 600; word-break: break-all; }}
  .ticket-code {{ font-size: 0.82rem; }}
  .meta-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.65rem 1rem;
    margin: 0 0 1rem;
  }}
  .meta-grid__cell {{ margin: 0; }}
  .meta-grid__cell--wide {{ grid-column: 1 / -1; }}
  .meta-grid dt {{
    margin: 0;
    font-size: 0.65rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
  }}
  .meta-grid dd {{ margin: 0.2rem 0 0; font-weight: 500; }}
  .amount {{ font-weight: 700; font-size: 1.05rem; letter-spacing: -0.02em; }}
  .seat-list {{ display: flex; flex-wrap: wrap; gap: 0.35rem; }}
  .seat-pill {{
    display: inline-block;
    min-width: 2rem;
    text-align: center;
    padding: 0.2rem 0.45rem;
    font-size: 0.8rem;
    font-weight: 700;
    background: var(--passenger-tint);
    color: var(--passenger-top);
    border-radius: 0.35rem;
    border: 1px solid #bae6fd;
  }}
  .sheet--company .seat-pill {{
    background: var(--company-tint);
    color: var(--company-top);
    border-color: #c7d2fe;
  }}
  .badges-wrap {{ display: flex; flex-wrap: wrap; gap: 0.35rem; align-items: center; }}
  .badge {{
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 600;
    padding: 0.2rem 0.5rem;
    border-radius: 0.35rem;
    text-transform: capitalize;
  }}
  .badge--method {{ background: var(--surface); border: 1px solid var(--line); color: var(--ink); }}
  .badge--paid {{ background: #d1fae5; color: #065f46; border: 1px solid #6ee7b7; }}
  .badge--pending {{ background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }}
  .badge--neutral {{ background: #e2e8f0; color: #334155; border: 1px solid #cbd5e1; }}
  .callout {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding: 0.55rem 0.75rem;
    border-radius: 0.5rem;
    margin-bottom: 1rem;
    border: 1px solid var(--line);
    background: #fffbeb;
  }}
  .callout__label {{ font-size: 0.8rem; color: var(--muted); }}
  .callout__value {{ font-weight: 700; }}
  .ticket-photo {{ margin-bottom: 1rem; }}
  .ticket-photo__img {{
    display: block;
    width: 7rem;
    height: 7rem;
    object-fit: cover;
    border-radius: 0.65rem;
    border: 2px solid #fff;
    box-shadow: 0 0 0 1px var(--line), var(--shadow);
  }}
  .data-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88rem;
    border-radius: 0.5rem;
    overflow: hidden;
    border: 1px solid var(--line);
  }}
  .data-table th, .data-table td {{
    padding: 0.5rem 0.65rem;
    text-align: left;
    border-bottom: 1px solid var(--line);
  }}
  .data-table th {{
    background: var(--surface);
    font-size: 0.68rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    font-weight: 600;
  }}
  .data-table tbody tr:last-child td {{ border-bottom: none; }}
  .data-table tbody tr:nth-child(even) {{ background: #fafafa; }}
  .data-table--compact {{ font-size: 0.85rem; margin: 0 1.25rem 1.25rem; width: calc(100% - 2.5rem); }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .qr-card {{
    text-align: center;
    padding: 0.85rem 0.65rem;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 0.75rem;
  }}
  .qr-card--passenger {{ width: 100%; }}
  .qr-card--dark {{
    background: linear-gradient(160deg, #1e293b 0%, #0f172a 100%);
    border-color: #334155;
    color: #e2e8f0;
  }}
  .qr-card__title {{
    margin: 0 0 0.5rem;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }}
  .qr-card--dark .qr-card__title {{ color: #94a3b8; }}
  .qr-card__quiet {{
    display: inline-block;
    margin: 0 auto;
    background: #ffffff;
    padding: 0.65rem;
    border-radius: 0.55rem;
    border: 1px solid #cbd5e1;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.35);
    line-height: 0;
  }}
  .qr-card__img {{ display: block; margin: 0 auto; width: 10.5rem; height: 10.5rem; }}
  .qr-card__img--company {{ width: 12.5rem; height: 12.5rem; }}
  .qr-card__hint {{
    margin: 0.5rem 0 0;
    font-size: 0.72rem;
    color: var(--muted);
  }}
  .qr-card--dark .qr-card__hint {{ color: #94a3b8; }}
  .cut-line {{
    max-width: 52rem;
    margin: 1.75rem auto;
    padding: 0.85rem 1rem;
    text-align: center;
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--muted);
    border-top: 2px dashed #94a3b8;
    border-bottom: 2px dashed #94a3b8;
    background: repeating-linear-gradient(
      90deg,
      transparent,
      transparent 6px,
      rgba(148, 163, 184, 0.25) 6px,
      rgba(148, 163, 184, 0.25) 8px
    );
  }}
  .company-summary {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(11rem, 1fr));
    gap: 0.5rem 1rem;
    padding: 1rem 1.25rem;
    background: var(--surface);
    border-bottom: 1px solid var(--line);
  }}
  .kv {{ display: flex; flex-direction: column; gap: 0.15rem; }}
  .kv__k {{ font-size: 0.65rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }}
  .kv__v {{ font-weight: 600; font-size: 0.88rem; word-break: break-word; }}
  .machine-hint {{
    margin: 0;
    padding: 0.75rem 1.25rem;
    font-size: 0.78rem;
    color: var(--muted);
    line-height: 1.5;
    border-bottom: 1px solid var(--line);
  }}
  @media print {{
    body {{
      padding: 0;
      background: #fff;
      print-color-adjust: exact;
      -webkit-print-color-adjust: exact;
    }}
    .no-print {{ display: none !important; }}
    .sheet {{
      box-shadow: none;
      border-radius: 0;
      border: 1px solid #ccc;
      page-break-inside: avoid;
      margin-bottom: 0.5rem;
    }}
    .pax-aside {{ position: static; }}
    .qr-card {{ position: static; }}
    .cut-line {{
      margin: 1rem auto;
      background: #fff;
      border-color: #999;
    }}
  }}
</style></head><body>
  <p class="no-print"><button type="button" onclick="window.print()">Print ticket</button></p>
  {detail_block}
  <div class="cut-line" role="separator" aria-label="Cut between passenger and company copies">Cut here — passenger above · company below</div>
  {company_block}
</body></html>"""


async def confirm_agent_cash_booking(
    session: AsyncSession,
    *,
    booking_id: int,
    agent_user_id: int,
) -> tuple[TicketOut, Decimal]:
    row = await session.execute(select(Booking).where(Booking.id == booking_id).with_for_update())
    booking = row.scalar_one_or_none()
    if not booking:
        raise ValueError("Booking not found")
    if booking.sold_by_user_id != agent_user_id:
        raise ValueError("Only the staff member who created this sale can confirm cash for this booking")
    if booking.payment_status == "paid":
        raise ValueError("Booking is already marked paid")
    total = Decimal(str(booking.total_amount))
    comm = (total * Decimal("0.1")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    booking.payment_method = "cash"
    booking.payment_status = "paid"
    booking.agent_commission_bdt = float(comm)
    await session.flush()
    trip_row = await session.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == booking.trip_id)
    )
    trip = trip_row.scalar_one()
    lines_result = await session.execute(select(BookingLine).where(BookingLine.booking_id == booking_id))
    lines = list(lines_result.scalars().all())
    await session.refresh(booking)
    av = await user_avatar_public_url_for(session, booking.user_id)
    return build_ticket_out(booking, trip, lines, buyer_avatar_url=av), comm


_COMMISSION_PAYOUT_RESERVED_STATUSES = ("pending", "paid")


async def _agent_commission_balances(
    session: AsyncSession, agent_user_id: int
) -> tuple[Decimal, Decimal, Decimal]:
    total_raw = await session.scalar(
        select(func.coalesce(func.sum(Booking.agent_commission_bdt), 0)).where(
            Booking.sold_by_user_id == agent_user_id,
            Booking.agent_commission_bdt.isnot(None),
        )
    )
    reserved_raw = await session.scalar(
        select(func.coalesce(func.sum(AgentCommissionPayoutRequest.amount_bdt), 0)).where(
            AgentCommissionPayoutRequest.agent_user_id == agent_user_id,
            AgentCommissionPayoutRequest.status.in_(_COMMISSION_PAYOUT_RESERVED_STATUSES),
        )
    )
    total = Decimal(str(total_raw or 0)).quantize(Decimal("0.01"))
    reserved = Decimal(str(reserved_raw or 0)).quantize(Decimal("0.01"))
    available = (total - reserved).quantize(Decimal("0.01"))
    if available < 0:
        available = Decimal("0")
    return total, reserved, available


def _payout_req_to_out(row: AgentCommissionPayoutRequest) -> CommissionPayoutRequestOut:
    return CommissionPayoutRequestOut(
        id=row.id,
        amount_bdt=Decimal(str(row.amount_bdt)),
        agent_note=row.agent_note,
        status=row.status,  # type: ignore[arg-type]
        admin_note=row.admin_note,
        created_at=row.created_at,
        resolved_at=row.resolved_at,
    )


async def get_agent_commission_account(
    session: AsyncSession, agent_user_id: int
) -> AgentCommissionAccountOut:
    total, reserved, available = await _agent_commission_balances(session, agent_user_id)
    r = await session.execute(
        select(AgentCommissionPayoutRequest)
        .where(AgentCommissionPayoutRequest.agent_user_id == agent_user_id)
        .order_by(AgentCommissionPayoutRequest.created_at.desc())
        .limit(50)
    )
    requests = [_payout_req_to_out(x) for x in r.scalars().all()]
    return AgentCommissionAccountOut(
        total_earned_bdt=total,
        reserved_bdt=reserved,
        available_bdt=available,
        requests=requests,
    )


async def create_agent_commission_payout_request(
    session: AsyncSession,
    *,
    agent_user_id: int,
    amount_bdt: Decimal,
    agent_note: str | None,
) -> CommissionPayoutRequestOut:
    amount_bdt = amount_bdt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount_bdt <= 0:
        raise ValueError("Amount must be greater than zero")
    _, _, available = await _agent_commission_balances(session, agent_user_id)
    if amount_bdt > available:
        raise ValueError(f"Amount exceeds available balance (৳{available} available)")
    row = AgentCommissionPayoutRequest(
        agent_user_id=agent_user_id,
        amount_bdt=float(amount_bdt),
        agent_note=agent_note,
        status="pending",
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return _payout_req_to_out(row)


async def admin_list_commission_payout_requests(
    session: AsyncSession, *, status: str | None = None
) -> list[AdminCommissionPayoutRequestRow]:
    stmt = (
        select(AgentCommissionPayoutRequest, User.email, User.full_name)
        .join(User, User.id == AgentCommissionPayoutRequest.agent_user_id)
        .order_by(AgentCommissionPayoutRequest.created_at.desc())
    )
    if status:
        stmt = stmt.where(AgentCommissionPayoutRequest.status == status)
    res = await session.execute(stmt)
    rows: list[AdminCommissionPayoutRequestRow] = []
    for pr, email, full_name in res.all():
        base = _payout_req_to_out(pr)
        rows.append(
            AdminCommissionPayoutRequestRow(
                id=base.id,
                amount_bdt=base.amount_bdt,
                agent_note=base.agent_note,
                status=base.status,
                admin_note=base.admin_note,
                created_at=base.created_at,
                resolved_at=base.resolved_at,
                agent_user_id=pr.agent_user_id,
                agent_email=email,
                agent_full_name=full_name,
            )
        )
    return rows


async def admin_resolve_commission_payout_request(
    session: AsyncSession,
    *,
    request_id: int,
    admin_user_id: int,
    new_status: str,
    admin_note: str | None,
) -> CommissionPayoutRequestOut:
    r = await session.execute(
        select(AgentCommissionPayoutRequest)
        .where(AgentCommissionPayoutRequest.id == request_id)
        .with_for_update()
    )
    row = r.scalar_one_or_none()
    if not row:
        raise ValueError("Request not found")
    if row.status != "pending":
        raise ValueError("Only pending requests can be resolved")
    if new_status not in ("paid", "rejected"):
        raise ValueError("Invalid status")
    row.status = new_status
    row.admin_note = admin_note
    row.resolved_at = datetime.utcnow()
    row.resolved_by_user_id = admin_user_id
    await session.flush()
    await session.refresh(row)
    return _payout_req_to_out(row)
