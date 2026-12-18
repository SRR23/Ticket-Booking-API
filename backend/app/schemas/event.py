from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.core.time import utc_now
from app.models.enums import EventStatus

# All money fields are integers in minor units (paisa): 150000 = 1,500.00 BDT.
MAX_PRICE = 100_000_000
MAX_SEATS_PER_TICKET_TYPE = 100_000


def _ensure_future(value: datetime) -> datetime:
    if value <= utc_now():
        raise ValueError("must be in the future")
    return value


FutureDatetime = Annotated[AwareDatetime, AfterValidator(_ensure_future)]


class TicketTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50, examples=["VIP"])
    price: int = Field(ge=0, le=MAX_PRICE, description="Price in minor units (paisa)")
    total_quantity: int = Field(gt=0, le=MAX_SEATS_PER_TICKET_TYPE)


class TicketTypeUpdate(BaseModel):
    """Price changes only affect new bookings (existing ones keep their snapshot)."""

    price: int | None = Field(default=None, ge=0, le=MAX_PRICE)
    total_quantity: int | None = Field(default=None, gt=0, le=MAX_SEATS_PER_TICKET_TYPE)


class TicketTypeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    name: str
    price: int
    total_quantity: int
    available_quantity: int
    reserved_quantity: int
    sold_quantity: int


class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    venue: str = Field(min_length=2, max_length=200)
    starts_at: FutureDatetime
    # Optional convenience: create the ticket types together with the event.
    ticket_types: list[TicketTypeCreate] = Field(default_factory=list, max_length=10)

    @field_validator("ticket_types")
    @classmethod
    def ticket_type_names_unique(cls, ticket_types: list[TicketTypeCreate]) -> list[TicketTypeCreate]:
        names = [ticket_type.name.strip().lower() for ticket_type in ticket_types]
        if len(names) != len(set(names)):
            raise ValueError("ticket type names must be unique within an event")
        return ticket_types


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    venue: str | None = Field(default=None, min_length=2, max_length=200)
    starts_at: FutureDatetime | None = None


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organizer_id: int
    title: str
    description: str
    venue: str
    starts_at: datetime
    status: EventStatus
    created_at: datetime
    ticket_types: list[TicketTypeResponse]
