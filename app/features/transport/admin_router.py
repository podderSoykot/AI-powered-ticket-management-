from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_roles
from app.db.session import get_db
from app.features.transport.models import Booking, Bus, Route, Trip, TripSeat
from app.features.transport.schemas import (
    AdminCommissionPayoutRequestRow,
    AdminTripSeatPatch,
    BusCreate,
    BusListPage,
    BusOut,
    BusUpdate,
    BusWithScheduleOut,
    CommissionPayoutRequestAdminPatch,
    CommissionPayoutRequestOut,
    RouteCreate,
    RouteListPage,
    RouteOut,
    RouteUpdate,
    TripCreate,
    TripListItem,
    TripListPage,
    TripUpdate,
    seats_for_bus_type,
)
from app.features.transport.service import (
    admin_list_commission_payout_requests,
    admin_resolve_commission_payout_request,
    ensure_trip_seats,
    trip_to_list_item,
    trips_to_list_items,
)
from app.features.users.model import User
from app.services.cache import invalidate_transport_search_cache

router = APIRouter(prefix="/admin/transport", tags=["admin-transport"])


# --- Buses ---
@router.post("/buses", response_model=BusWithScheduleOut)
async def create_bus(
    payload: BusCreate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    total = seats_for_bus_type(payload.bus_type)
    bus = Bus(
        name=payload.name,
        bus_number=payload.bus_number,
        license_number=payload.license_number,
        bus_type=payload.bus_type,
        total_seats=total,
    )
    stops = payload.stops or None
    if stops == []:
        stops = None
    route = Route(
        origin=payload.origin.strip(),
        destination=payload.destination.strip(),
        stops=stops,
    )
    db.add(bus)
    await db.flush()
    db.add(route)
    await db.flush()
    trip = Trip(
        bus_id=bus.id,
        route_id=route.id,
        departs_at=payload.departs_at,
        arrives_at=payload.arrives_at,
        ticket_price=float(payload.ticket_price),
    )
    db.add(trip)
    await db.flush()
    await ensure_trip_seats(db, trip, total)
    await db.commit()
    await invalidate_transport_search_cache()
    await db.refresh(bus)
    await db.refresh(route)
    row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == trip.id)
    )
    t = row.scalar_one()
    return BusWithScheduleOut(
        bus=BusOut.model_validate(bus),
        route=RouteOut.model_validate(route),
        trip=await trip_to_list_item(db, t),
    )


@router.get("/buses", response_model=BusListPage)
async def list_buses(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(select(func.count(Bus.id)))
    rows = await db.execute(select(Bus).order_by(Bus.id).limit(limit).offset(offset))
    items = list(rows.scalars().all())
    return BusListPage(
        items=items,
        total=int(total or 0),
        limit=limit,
        offset=offset,
    )


@router.get("/buses/{bus_id}", response_model=BusOut)
async def get_bus(
    bus_id: int,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    bus = await db.get(Bus, bus_id)
    if not bus:
        raise HTTPException(status_code=404, detail="Bus not found")
    return bus


@router.patch("/buses/{bus_id}", response_model=BusOut)
async def update_bus(
    bus_id: int,
    payload: BusUpdate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    bus = await db.get(Bus, bus_id)
    if not bus:
        raise HTTPException(status_code=404, detail="Bus not found")
    trip_cnt = await db.scalar(select(func.count(Trip.id)).where(Trip.bus_id == bus_id))
    if trip_cnt and (payload.bus_type is not None and payload.bus_type != bus.bus_type):
        raise HTTPException(
            status_code=400,
            detail="Cannot change bus type while trips reference this bus",
        )
    if payload.name is not None:
        bus.name = payload.name
    if payload.bus_number is not None:
        bus.bus_number = payload.bus_number.strip()
    if payload.license_number is not None:
        bus.license_number = payload.license_number.strip()
    if payload.bus_type is not None:
        bus.bus_type = payload.bus_type
        bus.total_seats = seats_for_bus_type(payload.bus_type)
    await db.commit()
    await invalidate_transport_search_cache()
    await db.refresh(bus)
    return bus


@router.delete("/buses/{bus_id}", status_code=204)
async def delete_bus(
    bus_id: int,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    bus = await db.get(Bus, bus_id)
    if not bus:
        raise HTTPException(status_code=404, detail="Bus not found")
    trip_cnt = await db.scalar(select(func.count(Trip.id)).where(Trip.bus_id == bus_id))
    if trip_cnt:
        n = int(trip_cnt or 0)
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot delete this bus: {n} scheduled trip(s) still use it. "
                "Delete those trips first."
            ),
        )
    await db.delete(bus)
    await db.commit()
    await invalidate_transport_search_cache()


# --- Routes ---
@router.post("/routes", response_model=RouteOut)
async def create_route(
    payload: RouteCreate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    stops = payload.stops or None
    if stops == []:
        stops = None
    route = Route(origin=payload.origin.strip(), destination=payload.destination.strip(), stops=stops)
    db.add(route)
    await db.commit()
    await db.refresh(route)
    return route


@router.get("/routes", response_model=RouteListPage)
async def list_routes(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(select(func.count(Route.id)))
    rows = await db.execute(select(Route).order_by(Route.id).limit(limit).offset(offset))
    items = list(rows.scalars().all())
    return RouteListPage(
        items=items,
        total=int(total or 0),
        limit=limit,
        offset=offset,
    )


@router.get("/routes/{route_id}", response_model=RouteOut)
async def get_route(
    route_id: int,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    route = await db.get(Route, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    return route


@router.patch("/routes/{route_id}", response_model=RouteOut)
async def update_route(
    route_id: int,
    payload: RouteUpdate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    route = await db.get(Route, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    if payload.origin is not None:
        route.origin = payload.origin.strip()
    if payload.destination is not None:
        route.destination = payload.destination.strip()
    if payload.stops is not None:
        route.stops = payload.stops if payload.stops else None
    await db.commit()
    await invalidate_transport_search_cache()
    await db.refresh(route)
    return route


@router.delete("/routes/{route_id}", status_code=204)
async def delete_route(
    route_id: int,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    route = await db.get(Route, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    trip_cnt = await db.scalar(select(func.count(Trip.id)).where(Trip.route_id == route_id))
    if trip_cnt:
        n = int(trip_cnt or 0)
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot delete this route: {n} scheduled trip(s) still use it. "
                "Delete those trips (or point them to another route) first."
            ),
        )
    await db.delete(route)
    await db.commit()
    await invalidate_transport_search_cache()


# --- Trips (schedules) ---
@router.post("/trips", response_model=TripListItem)
async def create_trip(
    payload: TripCreate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    bus = await db.get(Bus, payload.bus_id)
    if not bus:
        raise HTTPException(status_code=404, detail="Bus not found")
    route = await db.get(Route, payload.route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    if payload.arrives_at <= payload.departs_at:
        raise HTTPException(status_code=400, detail="Arrival must be after departure")

    trip = Trip(
        bus_id=payload.bus_id,
        route_id=payload.route_id,
        departs_at=payload.departs_at,
        arrives_at=payload.arrives_at,
        ticket_price=float(payload.ticket_price),
    )
    db.add(trip)
    await db.flush()
    await ensure_trip_seats(db, trip, bus.total_seats)
    await db.commit()
    await invalidate_transport_search_cache()
    trip_loaded = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == trip.id)
    )
    t = trip_loaded.scalar_one()
    return await trip_to_list_item(db, t)


@router.get("/trips", response_model=TripListPage)
async def list_trips_admin(
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(select(func.count(Trip.id)))
    rows = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .order_by(Trip.departs_at)
        .limit(limit)
        .offset(offset)
    )
    trips = list(rows.scalars().unique().all())
    items = await trips_to_list_items(db, trips)
    return TripListPage(
        items=items,
        total=int(total or 0),
        limit=limit,
        offset=offset,
    )


@router.get("/trips/{trip_id}", response_model=TripListItem)
async def get_trip_admin(
    trip_id: int,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == trip_id)
    )
    trip = row.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return await trip_to_list_item(db, trip)


@router.patch(
    "/trips/{trip_id}",
    response_model=TripListItem,
    summary="Update trip schedule or assignment",
    description=(
        "Reschedule departure/arrival, change ticket price, swap route, or assign a different bus. "
        "Arrival must remain strictly after departure. Changing ``bus_id`` is rejected if any seat is already booked."
    ),
)
async def update_trip(
    trip_id: int,
    payload: TripUpdate,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    row = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == trip_id)
    )
    trip = row.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    if payload.bus_id is not None and payload.bus_id != trip.bus_id:
        new_bus = await db.get(Bus, payload.bus_id)
        if not new_bus:
            raise HTTPException(status_code=404, detail="Bus not found")
        booked = await db.scalar(
            select(func.count(TripSeat.id)).where(
                TripSeat.trip_id == trip_id, TripSeat.status == "booked"
            )
        )
        if booked:
            raise HTTPException(status_code=400, detail="Cannot change bus after seats are booked")
        old_seats = await db.execute(select(TripSeat).where(TripSeat.trip_id == trip_id))
        for s in old_seats.scalars().all():
            await db.delete(s)
        trip.bus_id = payload.bus_id
        await db.flush()
        await ensure_trip_seats(db, trip, new_bus.total_seats)

    if payload.route_id is not None:
        route = await db.get(Route, payload.route_id)
        if not route:
            raise HTTPException(status_code=404, detail="Route not found")
        trip.route_id = payload.route_id

    if payload.departs_at is not None:
        trip.departs_at = payload.departs_at
    if payload.arrives_at is not None:
        trip.arrives_at = payload.arrives_at
    if payload.ticket_price is not None:
        trip.ticket_price = float(payload.ticket_price)

    dep, arr = trip.departs_at, trip.arrives_at
    if arr <= dep:
        raise HTTPException(status_code=400, detail="Arrival must be after departure")

    await db.commit()
    await invalidate_transport_search_cache()
    row2 = await db.execute(
        select(Trip)
        .options(selectinload(Trip.bus), selectinload(Trip.route))
        .where(Trip.id == trip.id)
    )
    fresh = row2.scalar_one()
    return await trip_to_list_item(db, fresh)


@router.delete("/trips/{trip_id}", status_code=204)
async def delete_trip(
    trip_id: int,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    trip = await db.get(Trip, trip_id)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    booking_cnt = await db.scalar(select(func.count(Booking.id)).where(Booking.trip_id == trip_id))
    if booking_cnt:
        raise HTTPException(status_code=400, detail="Cannot delete trip with bookings")
    await db.delete(trip)
    await db.commit()
    await invalidate_transport_search_cache()


@router.patch("/trips/{trip_id}/seats/{seat_number}")
async def patch_trip_seat(
    trip_id: int,
    seat_number: int,
    payload: AdminTripSeatPatch,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    if payload.status == "booked":
        raise HTTPException(status_code=400, detail="Seat becomes booked only through a booking")

    trip_row = await db.execute(select(Trip).options(selectinload(Trip.bus)).where(Trip.id == trip_id))
    trip = trip_row.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    bus = trip.bus
    if seat_number < 1 or seat_number > bus.total_seats:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid seat number {seat_number}: this bus ({bus.bus_type}) has "
                f"{bus.total_seats} seats (use 1–{bus.total_seats})."
            ),
        )

    row = await db.execute(
        select(TripSeat).where(TripSeat.trip_id == trip_id, TripSeat.seat_number == seat_number)
    )
    seat = row.scalar_one_or_none()
    if not seat:
        raise HTTPException(
            status_code=404,
            detail="Seat row missing for this trip (data inconsistency); try recreating the trip.",
        )

    if payload.status == "reserved" and seat.status != "available":
        raise HTTPException(status_code=400, detail="Can only reserve an available seat")
    if payload.status == "available" and seat.status == "booked":
        raise HTTPException(status_code=400, detail="Cannot free a booked seat")

    seat.status = payload.status
    await db.commit()
    await invalidate_transport_search_cache()
    return {"trip_id": trip_id, "seat_number": seat_number, "status": seat.status}


@router.get("/commission-payout-requests", response_model=list[AdminCommissionPayoutRequestRow])
async def list_commission_payout_requests(
    status: str | None = None,
    _: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Review agent requests to withdraw earned counter-sale commission."""
    if status is not None and status not in ("pending", "paid", "rejected"):
        raise HTTPException(status_code=400, detail="Invalid status filter")
    return await admin_list_commission_payout_requests(db, status=status)


@router.patch(
    "/commission-payout-requests/{request_id}",
    response_model=CommissionPayoutRequestOut,
)
async def resolve_commission_payout_request(
    request_id: int,
    payload: CommissionPayoutRequestAdminPatch,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    """Mark a payout request as paid (money handed to agent) or rejected."""
    try:
        out = await admin_resolve_commission_payout_request(
            db,
            request_id=request_id,
            admin_user_id=admin.id,
            new_status=payload.status,
            admin_note=payload.admin_note,
        )
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await db.commit()
    return out
