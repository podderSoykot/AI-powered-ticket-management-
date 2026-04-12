import asyncio
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_roles
from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import SessionLocal, get_db
from app.features.tickets.model import Ticket
from app.features.transport.models import Booking as TransportBooking
from app.features.transport.models import Bus, Route, Trip
from app.features.transport.schemas import (
    AdminBookingPaymentPatch,
    BookingAdminListResponse,
    BookingAdminRow,
)
from app.features.users.model import AgentProfile, User
from app.features.users.schemas import (
    AgentPhotoUploadOut,
    StaffUserCreate,
    UserAdminUpdate,
    UserListPage,
    UserOut,
    UserRolePatch,
)

router = APIRouter(prefix="/admin", tags=["admin"])

_MAX_AGENT_PHOTO_BYTES = 2 * 1024 * 1024
_ALLOWED_AGENT_PHOTO_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp"})


async def _user_out(db: AsyncSession, user_id: int) -> User:
    row = await db.execute(
        select(User).options(selectinload(User.agent_profile)).where(User.id == user_id)
    )
    return row.scalar_one()


def _route_label(route: Route) -> str:
    mid = route.stops or []
    return " → ".join([route.origin, *mid, route.destination])


def _segment_label(booking: TransportBooking) -> str | None:
    if booking.boarding_stop and booking.alight_stop:
        return f"{booking.boarding_stop} → {booking.alight_stop}"
    return None


def _scalar_count(model, *where):
    q = select(func.count(model.id))
    if where:
        q = q.where(*where)
    return q.scalar_subquery()


@router.get("/dashboard")
async def dashboard(_: User = Depends(require_roles("admin"))):
    """Few DB round-trips: one SELECT of scalar subqueries + two GROUP BYs (parallel on separate sessions)."""
    now = datetime.utcnow()
    week_ago = now - timedelta(days=7)

    dept_label = func.coalesce(Ticket.routing_department, literal("unclassified"))
    dept_stmt = select(dept_label, func.count(Ticket.id)).group_by(dept_label)
    sent_label = func.coalesce(Ticket.ai_sentiment, literal("unknown"))
    sent_stmt = select(sent_label, func.count(Ticket.id)).group_by(sent_label)

    agg_stmt = select(
        _scalar_count(Ticket).label("total_tickets"),
        _scalar_count(Ticket, Ticket.status == "open").label("open_tickets"),
        _scalar_count(Ticket, Ticket.priority.in_(["high", "critical"])).label(
            "high_priority_tickets"
        ),
        _scalar_count(Bus).label("total_buses"),
        _scalar_count(Route).label("total_routes"),
        _scalar_count(Trip).label("total_trips"),
        _scalar_count(Trip, Trip.departs_at >= now).label("upcoming_trips"),
        _scalar_count(TransportBooking).label("total_bookings"),
        select(func.coalesce(func.sum(TransportBooking.total_amount), 0))
        .scalar_subquery()
        .label("revenue"),
        _scalar_count(TransportBooking, TransportBooking.created_at >= week_ago).label("bookings_7d"),
        _scalar_count(User).label("total_users"),
        _scalar_count(User, User.role == "admin").label("users_admin"),
        _scalar_count(User, User.role == "agent").label("users_agent"),
        _scalar_count(User, User.role == "customer").label("users_customer"),
    )

    async def _dashboard_agg_row():
        async with SessionLocal() as s:
            return (await s.execute(agg_stmt)).one()

    async def _ticket_dept_counts() -> dict[str, int]:
        async with SessionLocal() as s:
            r = await s.execute(dept_stmt)
            return {row[0]: int(row[1]) for row in r.all()}

    async def _ticket_sent_counts() -> dict[str, int]:
        async with SessionLocal() as s:
            r = await s.execute(sent_stmt)
            return {row[0]: int(row[1]) for row in r.all()}

    agg_row, tickets_by_department, tickets_by_sentiment = await asyncio.gather(
        _dashboard_agg_row(),
        _ticket_dept_counts(),
        _ticket_sent_counts(),
    )

    m = agg_row._mapping
    return {
        "total_tickets": int(m["total_tickets"] or 0),
        "open_tickets": int(m["open_tickets"] or 0),
        "high_priority_tickets": int(m["high_priority_tickets"] or 0),
        "ticket_insights": {
            "by_department": tickets_by_department,
            "by_sentiment": tickets_by_sentiment,
        },
        "users": {
            "total": int(m["total_users"] or 0),
            "admins": int(m["users_admin"] or 0),
            "agents": int(m["users_agent"] or 0),
            "customers": int(m["users_customer"] or 0),
        },
        "transport": {
            "buses": int(m["total_buses"] or 0),
            "routes": int(m["total_routes"] or 0),
            "trips": int(m["total_trips"] or 0),
            "upcoming_trips": int(m["upcoming_trips"] or 0),
            "bookings": int(m["total_bookings"] or 0),
            "bookings_last_7_days": int(m["bookings_7d"] or 0),
            "total_revenue_bdt": float(m["revenue"] or 0),
        },
    }


# --- User directory & access (brainstorm: staff provisioning, RBAC, audit-friendly IDs) ---


@router.get("/users", response_model=UserListPage)
async def admin_list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if role:
        filters.append(User.role == role.strip())
    count_stmt = select(func.count(User.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = await db.scalar(count_stmt)

    stmt = select(User).order_by(User.id)
    if filters:
        stmt = stmt.where(*filters)
    stmt = stmt.options(selectinload(User.agent_profile)).limit(limit).offset(offset)
    rows = await db.execute(stmt)
    items = list(rows.scalars().unique().all())
    return UserListPage(
        items=items,
        total=int(total or 0),
        limit=limit,
        offset=offset,
    )


@router.post("/uploads/agent-photo", response_model=AgentPhotoUploadOut)
async def admin_upload_agent_photo(
    file: UploadFile = File(...),
    _: User = Depends(require_roles("admin")),
):
    """Save a profile photo from the admin's device; returns a path to store on the agent profile."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing file name")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in _ALLOWED_AGENT_PHOTO_EXTS:
        raise HTTPException(
            status_code=400, detail="Allowed image types: JPEG, PNG, WebP",
        )
    ctype = (file.content_type or "").lower()
    if not ctype.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    data = await file.read()
    if len(data) > _MAX_AGENT_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="Image too large (max 2 MB)")

    if data.startswith(b"\xff\xd8\xff"):
        pass
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        pass
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        pass
    else:
        raise HTTPException(status_code=400, detail="Unrecognized image data (JPEG, PNG, or WebP)")

    stored_suffix = ".jpg" if suffix == ".jpeg" else suffix
    name = f"{uuid.uuid4()}{stored_suffix}"
    dest = settings.agent_photos_path / name
    settings.agent_photos_path.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    url = f"/api/v1/media/agent-photos/{name}"
    return AgentPhotoUploadOut(profile_image_url=url)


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
    await db.flush()
    if payload.role == "agent" and payload.agent_profile is not None:
        ap = payload.agent_profile
        db.add(
            AgentProfile(
                user_id=user.id,
                profile_image_url=ap.profile_image_url.strip(),
                national_id=ap.national_id.strip(),
                date_of_birth=ap.date_of_birth,
                voter_id=ap.voter_id.strip(),
                area=ap.area.strip(),
                thana=ap.thana.strip(),
                post_office=ap.post_office.strip(),
                mobile_number=ap.mobile_number.strip(),
            )
        )
    await db.commit()
    return await _user_out(db, user.id)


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

    if payload.role == "agent" and user.role == "customer":
        raise HTTPException(
            status_code=400,
            detail=(
                "Passenger accounts cannot be promoted to agent here. "
                "Create a dedicated agent login from Admin → Users with the full agent profile."
            ),
        )

    if user.role == "admin" and payload.role != "admin":
        admin_count = await db.scalar(select(func.count(User.id)).where(User.role == "admin"))
        if (admin_count or 0) <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot remove the last admin account.",
            )

    if user.role == "agent" and payload.role != "agent":
        prof = await db.get(AgentProfile, user_id)
        if prof is not None:
            await db.delete(prof)

    user.role = payload.role
    await db.commit()
    return await _user_out(db, user_id)


@router.patch("/users/{user_id}", response_model=UserOut)
async def admin_update_user(
    user_id: int,
    payload: UserAdminUpdate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.email is not None:
        new_email = str(payload.email).strip()
        clash = await db.execute(
            select(User).where(User.email == new_email, User.id != user_id)
        )
        if clash.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")
        user.email = new_email

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()

    if payload.password is not None:
        user.hashed_password = get_password_hash(payload.password)

    if payload.agent_profile is not None:
        ap_patch = payload.agent_profile.model_dump(exclude_unset=True)
        if not ap_patch:
            raise HTTPException(
                status_code=400,
                detail="agent_profile must include at least one field to change",
            )
        if user.role != "agent":
            raise HTTPException(
                status_code=400,
                detail="agent_profile updates apply only to users with the agent role",
            )
        prof = await db.get(AgentProfile, user_id)
        if prof is None:
            raise HTTPException(
                status_code=400,
                detail="This agent has no profile record; recreate the account or contact support.",
            )
        for key, val in ap_patch.items():
            if val is None:
                continue
            setattr(prof, key, val)

    await db.commit()
    return await _user_out(db, user_id)


@router.delete("/users/{user_id}", status_code=204)
async def admin_delete_user(
    user_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot delete your own account while logged in.",
        )

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role == "admin":
        admin_count = await db.scalar(select(func.count(User.id)).where(User.role == "admin"))
        if (admin_count or 0) <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete the last admin account.",
            )

    booking_count = await db.scalar(
        select(func.count(TransportBooking.id)).where(TransportBooking.user_id == user_id)
    )
    if booking_count:
        raise HTTPException(
            status_code=400,
            detail="User has transport bookings; remove or reassign bookings before delete.",
        )

    ticket_count = await db.scalar(
        select(func.count(Ticket.id)).where(
            or_(Ticket.created_by == user_id, Ticket.assigned_to == user_id)
        )
    )
    if ticket_count:
        raise HTTPException(
            status_code=400,
            detail="User is linked to support tickets; reassign or delete those tickets first.",
        )

    await db.delete(user)
    await db.commit()
    return Response(status_code=204)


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
