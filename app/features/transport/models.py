from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Bus(Base):
    __tablename__ = "buses"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    bus_number: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    license_number: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    bus_type: Mapped[str] = mapped_column(String(20), nullable=False)  # ac | non_ac
    total_seats: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    trips: Mapped[list["Trip"]] = relationship(back_populates="bus")


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    origin: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    destination: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    stops: Mapped[list | None] = mapped_column(JSONB, nullable=True)  # ordered middle stops only
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    trips: Mapped[list["Trip"]] = relationship(back_populates="route")

    def ordered_path(self) -> list[str]:
        mid = self.stops or []
        return [self.origin, *mid, self.destination]


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    bus_id: Mapped[int] = mapped_column(ForeignKey("buses.id"), nullable=False, index=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id"), nullable=False, index=True)
    departs_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    arrives_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ticket_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    bus: Mapped["Bus"] = relationship(back_populates="trips")
    route: Mapped["Route"] = relationship(back_populates="trips")
    seats: Mapped[list["TripSeat"]] = relationship(back_populates="trip", cascade="all, delete-orphan")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="trip")


class TripSeat(Base):
    __tablename__ = "trip_seats"

    __table_args__ = (UniqueConstraint("trip_id", "seat_number", name="uq_trip_seat_number"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    seat_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="available", nullable=False)  # available|booked|reserved

    trip: Mapped["Trip"] = relationship(back_populates="seats")
    booking_lines: Mapped[list["BookingLine"]] = relationship(back_populates="trip_seat")


class Booking(Base):
    __tablename__ = "transport_bookings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    ticket_code: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(50), default="pay_later", nullable=False)
    payment_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    boarding_stop: Mapped[str | None] = mapped_column(String(255), nullable=True)
    alight_stop: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sold_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    agent_commission_bdt: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="bookings")
    lines: Mapped[list["BookingLine"]] = relationship(
        back_populates="booking", cascade="all, delete-orphan"
    )


class AgentCommissionPayoutRequest(Base):
    """Agent asks admin to release earned counter-sale commission (cash confirmations)."""

    __tablename__ = "agent_commission_payout_requests"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    agent_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    amount_bdt: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    agent_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending | paid | rejected
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class BookingLine(Base):
    __tablename__ = "booking_lines"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("transport_bookings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trip_seat_id: Mapped[int] = mapped_column(ForeignKey("trip_seats.id"), nullable=False)
    seat_number: Mapped[int] = mapped_column(Integer, nullable=False)
    passenger_name: Mapped[str] = mapped_column(String(255), nullable=False)
    passenger_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    passenger_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    booking: Mapped["Booking"] = relationship(back_populates="lines")
    trip_seat: Mapped["TripSeat"] = relationship(back_populates="booking_lines")
