from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field, computed_field


class TicketCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10)
    passenger_name: str | None = Field(default=None, max_length=255)
    bus_operator_name: str | None = Field(default=None, max_length=255)
    bus_number: str | None = Field(default=None, max_length=50)
    from_location: str | None = Field(default=None, alias="from", max_length=255)
    to_location: str | None = Field(default=None, alias="to", max_length=255)
    journey_date: str | None = Field(default=None, max_length=20)
    departure_time: str | None = Field(default=None, max_length=20)
    arrival_time: str | None = Field(default=None, max_length=20)
    seat_numbers: list[str] = Field(default_factory=list)
    seat_type: str | None = Field(default=None, max_length=30)
    ac_type: str | None = Field(default=None, max_length=20)
    bus_type: str | None = Field(default=None, max_length=30)
    amount: float | None = Field(default=None, gt=0)
    taxes: float | None = Field(default=None, ge=0)
    currency: str = Field(default="BDT", min_length=3, max_length=8)
    payment_status: str | None = Field(default=None, max_length=30)
    payment_method: str | None = Field(default=None, max_length=50)
    passenger_phone: str | None = Field(default=None, max_length=50)
    passenger_email: str | None = Field(default=None, max_length=255)
    passenger_id: str | None = Field(default=None, max_length=100)
    qr_code: str | None = Field(default=None, max_length=500)
    barcode: str | None = Field(default=None, max_length=500)
    booking_source: str | None = Field(default=None, max_length=50)
    agent_details: str | None = Field(default=None, max_length=255)
    cancellation_policy: str | None = Field(default=None, max_length=1000)
    refund_rules: str | None = Field(default=None, max_length=1000)
    boarding_rules: str | None = Field(default=None, max_length=1000)
    luggage_policy: str | None = Field(default=None, max_length=1000)
    live_tracking_url: str | None = Field(default=None, max_length=1000)
    digital_ticket_enabled: bool = True
    notifications_enabled: bool = True
    seat_selection_enabled: bool = True
    operator_contact_number: str | None = Field(default=None, max_length=50)
    support_helpline: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=1000)

    model_config = {"populate_by_name": True}


class TicketUpdateStatus(BaseModel):
    status: str


class TicketOut(BaseModel):
    id: int
    title: str
    description: str
    status: str
    priority: str
    category: str
    ai_labels: list[str] | None = None
    ai_sentiment: str | None = None
    routing_department: str | None = None
    ai_entities: dict[str, Any] | None = None
    ai_confidence: float | None = None
    ai_model_used: str | None = None
    created_by: int
    assigned_to: int | None
    created_at: datetime
    updated_at: datetime

    @computed_field(alias="date")
    @property
    def date(self) -> str:
        return self.created_at.strftime("%Y-%m-%d")

    @computed_field(alias="time")
    @property
    def time(self) -> str:
        return self.created_at.strftime("%H:%M:%S")

    @computed_field(alias="from")
    @property
    def from_datetime(self) -> str:
        return self.created_at.isoformat()

    @computed_field(alias="to")
    @property
    def to_datetime(self) -> str:
        sla_by_priority_hours = {
            "low": 72,
            "medium": 48,
            "high": 24,
            "critical": 4,
        }
        sla_hours = sla_by_priority_hours.get(self.priority.lower(), 48)
        return (self.created_at + timedelta(hours=sla_hours)).isoformat()

    model_config = {"from_attributes": True}


class TicketListPage(BaseModel):
    """Paginated staff ticket directory."""

    items: list[TicketOut]
    total: int
    limit: int
    offset: int
