from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_roles
from app.core.security import get_password_hash
from app.db.session import get_db
from app.features.tickets.model import Ticket
from app.features.transport.models import Booking as TransportBooking
from app.features.transport.models import Bus, Route, Trip
from app.features.transport.schemas import (
    AdminBookingPaymentPatch,
    BookingAdminListResponse,
    BookingAdminRow,
)
from app.features.users.model import User
from app.features.users.schemas import StaffUserCreate, UserOut, UserRolePatch

router = APIRouter(prefix="/admin", tags=["admin"])


def _route_label(route: Route) -> str:
    mid = route.stops or []
    return " → ".join([route.origin, *mid, route.destination])


def _segment_label(booking: TransportBooking) -> str | None:
    if booking.boarding_stop and booking.alight_stop:
        return f"{booking.boarding_stop} → {booking.alight_stop}"
    return None


@router.get("/dashboard")
async def dashboard(
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    total_tickets = await db.scalar(select(func.count(Ticket.id)))
    open_tickets = await db.scalar(
        select(func.count(Ticket.id)).where(Ticket.status == "open")
    )
    high_priority_tickets = await db.scalar(
        select(func.count(Ticket.id)).where(Ticket.priority.in_(["high", "critical"]))
    )

    now = datetime.utcnow()
    total_buses = await db.scalar(select(func.count(Bus.id)))
    total_routes = await db.scalar(select(func.count(Route.id)))
    total_trips = await db.scalar(select(func.count(Trip.id)))
    upcoming_trips = await db.scalar(
        select(func.count(Trip.id)).where(Trip.departs_at >= now)
    )
    total_bookings = await db.scalar(select(func.count(TransportBooking.id)))
    revenue = await db.scalar(
        select(func.coalesce(func.sum(TransportBooking.total_amount), 0))
    )
    week_ago = now - timedelta(days=7)
    bookings_7d = await db.scalar(
        select(func.count(TransportBooking.id)).where(TransportBooking.created_at >= week_ago)
    )

    total_users = await db.scalar(select(func.count(User.id)))
    users_admin = await db.scalar(select(func.count(User.id)).where(User.role == "admin"))
    users_agent = await db.scalar(select(func.count(User.id)).where(User.role == "agent"))
    users_customer = await db.scalar(select(func.count(User.id)).where(User.role == "customer"))

    return {
        "total_tickets": total_tickets or 0,
        "open_tickets": open_tickets or 0,
        "high_priority_tickets": high_priority_tickets or 0,
        "users": {
            "total": total_users or 0,
            "admins": users_admin or 0,
            "agents": users_agent or 0,
            "customers": users_customer or 0,
        },
        "transport": {
            "buses": total_buses or 0,
            "routes": total_routes or 0,
            "trips": total_trips or 0,
            "upcoming_trips": upcoming_trips or 0,
            "bookings": total_bookings or 0,
            "bookings_last_7_days": bookings_7d or 0,
            "total_revenue_bdt": float(revenue or 0),
        },
    }


# --- User directory & access (brainstorm: staff provisioning, RBAC, audit-friendly IDs) ---


@router.get("/users", response_model=list[UserOut])
async def admin_list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User).order_by(User.id)
    if role:
        stmt = stmt.where(User.role == role.strip())
    rows = await db.execute(stmt)
    return list(rows.scalars().all())


@router.post("/users/staff", response_model=UserOut)
async def admin_create_staff_user(
    payload: StaffUserCreate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=str(payload.email),
        full_name=payload.full_name,
        role=payload.role,
        hashed_password=get_password_hash(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.patch("/users/{user_id}/role", response_model=UserOut)
async def admin_update_user_role(
    user_id: int,
    payload: UserRolePatch,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    if user_id == current_user.id and payload.role != "admin":
        raise HTTPException(
            status_code=400,
            detail="You cannot demote yourself while logged in; ask another admin.",
        )

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role == "admin" and payload.role != "admin":
        admin_count = await db.scalar(select(func.count(User.id)).where(User.role == "admin"))
        if (admin_count or 0) <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot remove the last admin account.",
            )

    user.role = payload.role
    await db.commit()
    await db.refresh(user)
    return user


# --- Transport: operations desk (brainstorm: all bookings, payment reconciliation) ---


@router.get("/transport/bookings", response_model=BookingAdminListResponse)
async def admin_list_transport_bookings(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    payment_status: str | None = Query(default=None),
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if payment_status:
        filters.append(TransportBooking.payment_status == payment_status.strip())

    base = select(TransportBooking).options(
        selectinload(TransportBooking.trip).selectinload(Trip.bus),
        selectinload(TransportBooking.trip).selectinload(Trip.route),
        selectinload(TransportBooking.lines),
    )
    if filters:
        base = base.where(*filters)

    count_stmt = select(func.count(TransportBooking.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = await db.scalar(count_stmt)

    result = await db.execute(
        base.order_by(TransportBooking.created_at.desc()).limit(limit).offset(offset)
    )
    bookings = list(result.scalars().unique().all())
    user_ids = {b.user_id for b in bookings}
    user_map: dict[int, User] = {}
    if user_ids:
        urows = await db.execute(select(User).where(User.id.in_(user_ids)))
        user_map = {u.id: u for u in urows.scalars().all()}

    items: list[BookingAdminRow] = []
    for b in bookings:
        trip = b.trip
        route = trip.route
        bus = trip.bus
        u = user_map.get(b.user_id)
        items.append(
            BookingAdminRow(
                id=b.id,
                ticket_code=b.ticket_code,
                trip_id=b.trip_id,
                user_id=b.user_id,
                user_email=u.email if u else "",
                bus_name=bus.name,
                bus_number=bus.bus_number,
                license_number=bus.license_number,
                route_label=_route_label(route),
                segment_label=_segment_label(b),
                departs_at=trip.departs_at,
                total_amount=Decimal(str(b.total_amount)),
                payment_method=b.payment_method,
                payment_status=b.payment_status,
                seat_count=len(b.lines),
                created_at=b.created_at,
            )
        )

    return BookingAdminListResponse(
        items=items,
        total=int(total or 0),
        limit=limit,
        offset=offset,
    )


@router.patch("/transport/bookings/{booking_id}/payment", response_model=BookingAdminRow)
async def admin_patch_booking_payment(
    booking_id: int,
    payload: AdminBookingPaymentPatch,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TransportBooking)
        .options(
            selectinload(TransportBooking.trip).selectinload(Trip.bus),
            selectinload(TransportBooking.trip).selectinload(Trip.route),
            selectinload(TransportBooking.lines),
        )
        .where(TransportBooking.id == booking_id)
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.payment_status = payload.payment_status
    if payload.payment_method is not None:
        booking.payment_method = payload.payment_method
    await db.commit()
    await db.refresh(booking)

    urow = await db.execute(select(User).where(User.id == booking.user_id))
    u = urow.scalar_one_or_none()
    trip = booking.trip
    return BookingAdminRow(
        id=booking.id,
        ticket_code=booking.ticket_code,
        trip_id=booking.trip_id,
        user_id=booking.user_id,
        user_email=u.email if u else "",
        bus_name=trip.bus.name,
        bus_number=trip.bus.bus_number,
        license_number=trip.bus.license_number,
        route_label=_route_label(trip.route),
        segment_label=_segment_label(booking),
        departs_at=trip.departs_at,
        total_amount=Decimal(str(booking.total_amount)),
        payment_method=booking.payment_method,
        payment_status=booking.payment_status,
        seat_count=len(booking.lines),
        created_at=booking.created_at,
    )
