"""Clickstream event schema and validation for LogPulse."""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import json
import math
from typing import Any
from uuid import UUID


class EventValidationError(ValueError):
    """Raised when an incoming clickstream event violates the schema."""


class EventType(str, Enum):
    """Supported e-commerce clickstream event types."""

    PAGE_VIEW = "page_view"
    PRODUCT_VIEW = "product_view"
    SEARCH = "search"
    ADD_TO_CART = "add_to_cart"
    CHECKOUT_START = "checkout_start"
    PURCHASE = "purchase"


PRODUCT_REQUIRED_EVENT_TYPES = frozenset(
    {
        EventType.PRODUCT_VIEW,
        EventType.ADD_TO_CART,
        EventType.PURCHASE,
    }
)


def _require_non_empty_text(value: object, field_name: str) -> str:
    """Validate that a required field is a non-empty string."""
    if not isinstance(value, str):
        raise EventValidationError(f"'{field_name}' must be a string.")
    cleaned = value.strip()
    if not cleaned:
        raise EventValidationError(f"'{field_name}' must not be empty.")
    return cleaned


def _validate_optional_text(value: object, field_name: str) -> str | None:
    """Validate an optional string field when provided."""
    if value is None:
        return None
    return _require_non_empty_text(value, field_name)


def _validate_uuid(value: object, field_name: str) -> str:
    """Validate that a value is a canonical UUID string."""
    raw = _require_non_empty_text(value, field_name)
    try:
        parsed = UUID(raw)
    except ValueError as exc:
        raise EventValidationError(f"'{field_name}' must be a valid UUID.") from exc
    return str(parsed)


def _parse_event_type(value: object) -> EventType:
    """Convert a string or EventType into a validated EventType."""
    if isinstance(value, EventType):
        return value
    if not isinstance(value, str):
        raise EventValidationError("'event_type' must be a valid event type string.")
    try:
        return EventType(value.strip())
    except ValueError as exc:
        allowed = ", ".join(member.value for member in EventType)
        raise EventValidationError(
            f"Unsupported 'event_type': {value!r}. Expected one of: {allowed}."
        ) from exc


def _parse_utc_timestamp(value: object) -> datetime:
    """Validate a timezone-aware timestamp and normalize it to UTC."""
    if isinstance(value, str):
        text = _require_non_empty_text(value, "event_timestamp")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise EventValidationError(
                "'event_timestamp' must be a valid ISO-8601 timestamp."
            ) from exc
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise EventValidationError(
            "'event_timestamp' must be an ISO-8601 string or datetime."
        )

    # Naive timestamps cannot be safely compared across distributed services.
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EventValidationError(
            "'event_timestamp' must include timezone information (e.g., 'Z' or '+00:00')."
        )
    return parsed.astimezone(timezone.utc)


def _validate_optional_price(value: object) -> float | None:
    """Validate that price, when present, is a finite non-negative number."""
    if value is None:
        return None
    # Reject booleans explicitly because bool is a subclass of int in Python.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EventValidationError("'price' must be a number.")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0:
        raise EventValidationError("'price' must be a finite non-negative number.")
    return numeric


def _validate_optional_quantity(value: object) -> int | None:
    """Validate that quantity, when present, is a positive integer."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise EventValidationError("'quantity' must be an integer.")
    if value < 1:
        raise EventValidationError("'quantity' must be at least 1.")
    return value


@dataclass(frozen=True, slots=True)
class ClickstreamEvent:
    """Validated clickstream event representing one user action."""

    event_id: str
    event_type: EventType
    event_timestamp: datetime
    user_id: str
    session_id: str
    page_url: str | None = None
    product_id: str | None = None
    category: str | None = None
    price: float | None = None
    quantity: int | None = None
    search_query: str | None = None

    def __post_init__(self) -> None:
        """Validate and normalize all event fields after initialization."""
        object.__setattr__(self, "event_id", _validate_uuid(self.event_id, "event_id"))
        object.__setattr__(self, "event_type", _parse_event_type(self.event_type))
        object.__setattr__(
            self, "event_timestamp", _parse_utc_timestamp(self.event_timestamp)
        )
        object.__setattr__(self, "user_id", _require_non_empty_text(self.user_id, "user_id"))
        object.__setattr__(
            self, "session_id", _require_non_empty_text(self.session_id, "session_id")
        )
        object.__setattr__(
            self, "page_url", _validate_optional_text(self.page_url, "page_url")
        )
        object.__setattr__(
            self, "product_id", _validate_optional_text(self.product_id, "product_id")
        )
        object.__setattr__(
            self, "category", _validate_optional_text(self.category, "category")
        )
        object.__setattr__(self, "price", _validate_optional_price(self.price))
        object.__setattr__(self, "quantity", _validate_optional_quantity(self.quantity))
        object.__setattr__(
            self,
            "search_query",
            _validate_optional_text(self.search_query, "search_query"),
        )
        self._validate_event_rules()

    def _validate_event_rules(self) -> None:
        """Enforce cross-field requirements based on event_type."""
        if self.event_type in PRODUCT_REQUIRED_EVENT_TYPES and self.product_id is None:
            raise EventValidationError(
                f"'product_id' is required for '{self.event_type.value}' events."
            )
        if self.event_type is EventType.PURCHASE:
            if self.price is None:
                raise EventValidationError("'price' is required for 'purchase' events.")
            if self.quantity is None:
                raise EventValidationError("'quantity' is required for 'purchase' events.")
        if self.event_type is EventType.SEARCH and self.search_query is None:
            raise EventValidationError("'search_query' is required for 'search' events.")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ClickstreamEvent":
        """Build and validate a ClickstreamEvent from a JSON-style dictionary."""
        if not isinstance(payload, dict):
            raise EventValidationError("Event payload must be a dictionary.")

        required_keys = (
            "event_id",
            "event_type",
            "event_timestamp",
            "user_id",
            "session_id",
        )
        for key in required_keys:
            if key not in payload:
                raise EventValidationError(f"Missing required field: '{key}'.")

        return cls(
            event_id=payload["event_id"],
            event_type=payload["event_type"],
            event_timestamp=payload["event_timestamp"],
            user_id=payload["user_id"],
            session_id=payload["session_id"],
            page_url=payload.get("page_url"),
            product_id=payload.get("product_id"),
            category=payload.get("category"),
            price=payload.get("price"),
            quantity=payload.get("quantity"),
            search_query=payload.get("search_query"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the event into a JSON-compatible dictionary."""
        utc_iso = (
            self.event_timestamp.astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "event_timestamp": utc_iso,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "page_url": self.page_url,
            "product_id": self.product_id,
            "category": self.category,
            "price": self.price,
            "quantity": self.quantity,
            "search_query": self.search_query,
        }

    def to_json(self) -> str:
        """Serialize the event into a JSON string."""
        return json.dumps(self.to_dict())
