from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator, model_validator

from app.core.datetime_util import to_naive_utc

BusType = Literal["ac", "non_ac"]
SeatStatus = Literal["available", "booked", "reserved"]
PaymentMethod = Literal["pay_later", "bkash", "nagad", "card", "cash"]
PaymentStatus = Literal["pending", "paid", "failed"]


def seats_for_bus_type(bus_type: str) -> int:
    if bus_type == "ac":
        return 28
    if bus_type == "non_ac":
        return 40
    raise ValueError("Invalid bus_type")


# --- Bus ---
class BusCreate(BaseModel):
    """Create a bus together with its route and first scheduled trip."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "GreenLine AC",
                "bus_number": "GL-1024",
                "license_number": "DH-Metro-11-1234",
                "bus_type": "ac",
                "origin": "Dhaka",
                "destination": "Rajshahi",
                "stops": ["Bogra"],
                "departs_at": "2026-05-15T22:00:00",
                "arrives_at": "2026-05-16T03:00:00",
                "ticket_price": 800,
            }
        }
    )

    name: str = Field(min_length=1, max_length=255)
    bus_number: str = Field(min_length=1, max_length=64, description="Fleet / display bus number")
    license_number: str = Field(min_length=1, max_length=64, description="Official licence plate number")
    bus_type: BusType
    origin: str = Field(min_length=1, max_length=255, description="Route start, e.g. Dhaka")
    destination: str = Field(min_length=1, max_length=255, description="Route end, e.g. Rajshahi")
    stops: list[str] = Field(default_factory=list, description="Optional intermediate stops")
    departs_at: datetime = Field(description="Scheduled departure (date and time)")
    arrives_at: datetime = Field(description="Scheduled arrival (date and time)")
    ticket_price: Decimal = Field(gt=0, description="Price per seat for this trip")

    @field_validator("departs_at", "arrives_at")
    @classmethod
    def schedule_times_naive_utc(cls, v: datetime) -> datetime:
        """JSON often sends ``...Z`` (aware); DB columns are naive UTC."""
        return to_naive_utc(v)

    @field_validator("bus_number", "license_number")
    @classmethod
    def strip_registration(cls, v: str) -> str:
        return v.strip()

    @field_validator("bus_type", mode="before")
    @classmethod
    def normalize_bus_type(cls, v: str) -> str:
        if isinstance(v, str):
            return v.lower().strip()
        return v

    @model_validator(mode="after")
    def validate_schedule_times(self) -> Self:
        if self.arrives_at <= self.departs_at:
            raise ValueError(
                "Arrival must be after departure (arrives_at later than departs_at). "
                "Use a later arrival date or a later clock time."
            )
        return self


class BusUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    bus_number: str | None = Field(default=None, min_length=1, max_length=64)
    license_number: str | None = Field(default=None, min_length=1, max_length=64)
    bus_type: BusType | None = None

    @field_validator("bus_number", "license_number")
    @classmethod
    def strip_registration_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        return s or None


class BusOut(BaseModel):
    id: int
    name: str
    bus_number: str
    license_number: str
    bus_type: str
    total_seats: int
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Route ---
class RouteCreate(BaseModel):
    origin: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
    stops: list[str] = Field(default_factory=list)


class RouteUpdate(BaseModel):
    origin: str | None = Field(default=None, min_length=1, max_length=255)
    destination: str | None = Field(default=None, min_length=1, max_length=255)
    stops: list[str] | None = None


class RouteOut(BaseModel):
    id: int
    origin: str
    destination: str
    stops: list[str] | None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Trip ---
class TripCreate(BaseModel):
    bus_id: int
    route_id: int
    departs_at: datetime
    arrives_at: datetime
    ticket_price: Decimal = Field(gt=0)

    @field_validator("departs_at", "arrives_at")
    @classmethod
    def schedule_times_naive_utc(cls, v: datetime) -> datetime:
        return to_naive_utc(v)

    @model_validator(mode="after")
    def validate_schedule_times(self) -> Self:
        if self.arrives_at <= self.departs_at:
            raise ValueError(
                "Arrival must be after departure. Use a later arrival date or a later clock time."
            )
        return self


class TripUpdate(BaseModel):
    """Partial update for an existing scheduled trip (admin). Times are normalized to naive UTC for storage."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "departs_at": "2026-06-02T22:00:00+00:00",
                "arrives_at": "2026-06-03T05:30:00+00:00",
                "ticket_price": 750,
            }
        }
    )

    bus_id: int | None = Field(default=None, description="Change assigned bus (blocked if any seat is booked)")
    route_id: int | None = Field(default=None, description="Attach a different route")
    departs_at: datetime | None = Field(default=None, description="New scheduled departure")
    arrives_at: datetime | None = Field(default=None, description="New scheduled arrival (must remain after departure)")
    ticket_price: Decimal | None = Field(default=None, gt=0, description="Price per seat for this trip")

    @field_validator("departs_at", "arrives_at")
    @classmethod
    def schedule_times_naive_utc(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return None
        return to_naive_utc(v)


class TripListItem(BaseModel):
    id: int
    bus_name: str
    bus_number: str
    license_number: str
    bus_type: str
    total_seats: int
    origin: str
    destination: str
    stops: list[str] | None
    path: list[str] = Field(
        description="Ordered waypoints: origin, intermediate stops, destination",
    )
    departs_at: datetime
    arrives_at: datetime
    ticket_price: Decimal
    available_seats: int

    @computed_field
    @property
    def start_time(self) -> str:
        """Departure clock time (``HH:MM:SS``), same instant as ``departs_at``."""
        return self.departs_at.time().isoformat(timespec="seconds")


class BusWithScheduleOut(BaseModel):
    bus: BusOut
    route: RouteOut
    trip: TripListItem


class TripSeatCell(BaseModel):
    seat_number: int
    status: str


class SeatRow(BaseModel):
    left: list[TripSeatCell]
    right: list[TripSeatCell]


class TripSeatMapOut(BaseModel):
    trip_id: int
    bus_name: str
    bus_number: str
    license_number: str
    bus_type: str
    total_seats: int
    rows: list[SeatRow]


class TripDetailOut(TripListItem):
    seat_map: TripSeatMapOut


# --- Booking ---
class BookingPassengerIn(BaseModel):
    seat_number: int = Field(ge=1, le=40)
    passenger_name: str = Field(min_length=1, max_length=255)
    passenger_phone: str = Field(min_length=5, max_length=50)
    passenger_email: str | None = Field(default=None, max_length=255)


class AgentWalkInContact(BaseModel):
    """Passenger identity for agent counter sales when no registered buyer id is used."""

    full_name: str = Field(min_length=2, max_length=255)
    phone: str = Field(min_length=10, max_length=20)
    email: EmailStr

    @field_validator("full_name", "phone", mode="before")
    @classmethod
    def strip_contact(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v


class BookingCreate(BaseModel):
    trip_id: int
    passengers: list[BookingPassengerIn] = Field(min_length=1)
    payment_method: PaymentMethod = "pay_later"
    payment_status: PaymentStatus = "pending"
    buyer_user_id: int | None = Field(
        default=None,
        description="Existing customer **user id** that owns the booking (optional if ``walk_in_buyer`` is set).",
    )
    walk_in_buyer: AgentWalkInContact | None = Field(
        default=None,
        description="**Agent only:** passenger name, phone, and email — finds or creates a customer account.",
    )
    boarding_stop: str | None = Field(
        default=None,
        max_length=255,
        description="Boarding point on the route (use with alight_stop)",
    )
    alight_stop: str | None = Field(
        default=None,
        max_length=255,
        description="Alighting point on the route (use with boarding_stop)",
    )

    @model_validator(mode="after")
    def segment_both_or_neither(self) -> Self:
        b = (self.boarding_stop or "").strip() or None
        a = (self.alight_stop or "").strip() or None
        if (b is None) != (a is None):
            raise ValueError("Set both boarding_stop and alight_stop, or leave both unset.")
        object.__setattr__(self, "boarding_stop", b)
        object.__setattr__(self, "alight_stop", a)
        return self

    @model_validator(mode="after")
    def buyer_or_walk_in_xor(self) -> Self:
        if self.buyer_user_id is not None and self.walk_in_buyer is not None:
            raise ValueError("Use either buyer_user_id or walk_in_buyer, not both.")
        return self


class BookingLineOut(BaseModel):
    seat_number: int
    passenger_name: str
    passenger_phone: str
    passenger_email: str | None

    model_config = {"from_attributes": True}


class BookingOut(BaseModel):
    id: int
    ticket_code: str
    trip_id: int
    total_amount: Decimal
    payment_method: str
    payment_status: str
    boarding_stop: str | None = None
    alight_stop: str | None = None
    sold_by_user_id: int | None = None
    agent_commission_bdt: Decimal | None = None
    created_at: datetime
    lines: list[BookingLineOut]

    model_config = {"from_attributes": True}


class BookingMeOut(BookingOut):
    """``GET /transport/bookings/me`` — booking plus trip + passenger summary for the UI."""

    customer_name: str = Field(description="Passenger name(s) from ticket lines")
    customer_phone: str = Field(description="Phone on ticket (first or combined)")
    customer_email: str | None = Field(default=None, description="Email on ticket when present")
    route_label: str = Field(description="Origin → … → destination")
    bus_name: str
    bus_number: str = Field(description="Fleet / course bus number")
    license_number: str
    departs_at: datetime
    arrives_at: datetime
    start_time: str = Field(description="Departure clock time HH:MM:SS")
    travel_date: date = Field(description="Trip departure calendar date")


class TicketOut(BaseModel):
    ticket_code: str
    bus_name: str
    bus_number: str
    license_number: str
    seat_numbers: list[int]
    departs_at: datetime
    arrives_at: datetime
    route_label: str
    segment_label: str | None = Field(
        default=None,
        description="When set, passenger segment board → alight on the same scheduled route",
    )
    passengers: list[BookingLineOut]
    total_amount: Decimal
    payment_method: str
    payment_status: str
    buyer_avatar_url: str | None = Field(
        default=None,
        description="Profile photo of the booking owner, shown on printable tickets when set.",
    )
    qr_payload: str
    agent_commission_bdt: Decimal | None = Field(
        default=None,
        description="10% commission recorded when an agent confirms cash payment",
    )

    @computed_field
    @property
    def start_time(self) -> str:
        return self.departs_at.time().isoformat(timespec="seconds")


class AgentCashConfirmOut(BaseModel):
    """After an agent confirms cash, the printable ticket payload plus commission earned."""

    ticket: TicketOut
    agent_commission_bdt: Decimal


CommissionPayoutStatus = Literal["pending", "paid", "rejected"]


class CommissionPayoutRequestCreate(BaseModel):
    amount_bdt: Decimal = Field(gt=0, description="Amount in BDT (must not exceed available balance)")
    agent_note: str | None = Field(default=None, max_length=2000)


class CommissionPayoutRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount_bdt: Decimal
    agent_note: str | None
    status: CommissionPayoutStatus
    admin_note: str | None
    created_at: datetime
    resolved_at: datetime | None


class AgentCommissionAccountOut(BaseModel):
    """Earnings from confirmed cash counter sales minus payout requests (pending + completed)."""

    total_earned_bdt: Decimal
    reserved_bdt: Decimal
    available_bdt: Decimal
    requests: list[CommissionPayoutRequestOut]


class AdminCommissionPayoutRequestRow(CommissionPayoutRequestOut):
    agent_user_id: int
    agent_email: str
    agent_full_name: str


class CommissionPayoutRequestAdminPatch(BaseModel):
    status: Literal["paid", "rejected"]
    admin_note: str | None = Field(default=None, max_length=2000)


class AdminTripSeatPatch(BaseModel):
    status: SeatStatus


class BookingAdminRow(BaseModel):
    """Booking row for admin operations desk."""

    id: int
    ticket_code: str
    trip_id: int
    user_id: int
    user_email: str
    bus_name: str
    bus_number: str
    license_number: str
    route_label: str
    segment_label: str | None = None
    departs_at: datetime
    total_amount: Decimal
    payment_method: str
    payment_status: str
    seat_count: int
    created_at: datetime

    @computed_field
    @property
    def start_time(self) -> str:
        return self.departs_at.time().isoformat(timespec="seconds")


class BookingAdminListResponse(BaseModel):
    items: list[BookingAdminRow]
    total: int
    limit: int
    offset: int


class AdminBookingPaymentPatch(BaseModel):
    payment_status: PaymentStatus
    payment_method: PaymentMethod | None = None


class BusListPage(BaseModel):
    items: list[BusOut]
    total: int
    limit: int
    offset: int


class RouteListPage(BaseModel):
    items: list[RouteOut]
    total: int
    limit: int
    offset: int


class TripListPage(BaseModel):
    items: list[TripListItem]
    total: int
    limit: int
    offset: int
