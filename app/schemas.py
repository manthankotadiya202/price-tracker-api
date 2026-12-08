"""Request and response models. Prices are integer cents everywhere."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    TypeAdapter,
    field_validator,
)

MAX_PRICE_CENTS = 1_000_000_000  # $10M, a sanity limit for one price

PriceCents = Annotated[int, Field(gt=0, le=MAX_PRICE_CENTS, examples=[12999])]
Currency = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{3}$"),
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


_http_url = TypeAdapter(HttpUrl)


def _validate_url(value: object) -> object:
    """Validates as an http(s) URL but keeps it as a plain string."""
    if value is None:
        return None
    return str(_http_url.validate_python(value))


OptionalUrl = Annotated[str | None, BeforeValidator(_validate_url), Field(max_length=2048)]


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    url: OptionalUrl = None
    currency: Currency = "CAD"
    target_price_cents: PriceCents | None = None


class ItemUpdate(BaseModel):
    """Partial update. Only fields that are sent are changed; send null to clear the target."""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    url: OptionalUrl = None
    currency: Currency | None = None
    target_price_cents: PriceCents | None = None

    @field_validator("name", "currency")
    @classmethod
    def not_null(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("cannot be null")
        return value


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str | None
    currency: str
    target_price_cents: int | None
    latest_price_cents: int | None = None
    latest_observed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ItemPage(BaseModel):
    items: list[ItemRead]
    total: int
    limit: int
    offset: int


# Allow a little clock drift between the client and the server.
FUTURE_TOLERANCE = timedelta(minutes=5)


class PriceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_cents: PriceCents
    observed_at: AwareDatetime | None = Field(
        default=None,
        description="When the price was seen. Defaults to now. Must include a timezone.",
    )

    @field_validator("observed_at")
    @classmethod
    def not_in_future(cls, value: datetime | None) -> datetime | None:
        if value is not None and value > datetime.now(UTC) + FUTURE_TOLERANCE:
            raise ValueError("observed_at cannot be in the future")
        return value


class PriceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    price_cents: int
    observed_at: datetime


class PriceStats(BaseModel):
    item_id: int
    currency: str
    days: int = Field(description="Size of the window the stats cover, ending now.")
    count: int
    latest_price_cents: int | None
    lowest_price_cents: int | None
    lowest_observed_at: datetime | None
    highest_price_cents: int | None
    average_price_cents: int | None = Field(description="Rounded half up to whole cents.")
    change_cents: int | None = Field(
        description="Latest price minus the first price in the window."
    )
    change_percent: float | None
    target_price_cents: int | None
    below_target: bool | None = Field(description="Null when there is no target or no price yet.")


class AlertRead(BaseModel):
    item_id: int
    name: str
    url: str | None
    currency: str
    target_price_cents: int
    latest_price_cents: int
    latest_observed_at: datetime
    savings_cents: int
    percent_below_target: float
