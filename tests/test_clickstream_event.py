"""Unit tests for the LogPulse clickstream event schema."""

from datetime import datetime, timezone
import json
from typing import Any
import uuid

import pytest

from ingestion.schemas import ClickstreamEvent, EventType, EventValidationError


def _make_base_payload(**overrides: Any) -> dict[str, Any]:
    """Return a valid baseline event dictionary with optional field overrides."""
    payload: dict[str, Any] = {
        "event_id": str(uuid.uuid4()),
        "event_type": "page_view",
        "event_timestamp": "2026-12-08T07:00:00Z",
        "user_id": "user_101",
        "session_id": "sess_abc123",
        "page_url": "/",
    }
    payload.update(overrides)
    return payload


def test_valid_page_view_from_dict() -> None:
    """A minimal valid page_view payload creates a normalized event."""
    payload = _make_base_payload()
    event = ClickstreamEvent.from_dict(payload)

    assert event.event_id == payload["event_id"]
    assert event.event_type is EventType.PAGE_VIEW
    assert event.event_timestamp == datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)
    assert event.user_id == "user_101"
    assert event.session_id == "sess_abc123"
    assert event.page_url == "/"


def test_valid_purchase_and_json_round_trip() -> None:
    """A purchase event serializes cleanly to dict/JSON and reloads identically."""
    payload = _make_base_payload(
        event_type="purchase",
        event_timestamp="2026-12-08T12:30:00+05:30",
        page_url="/checkout/complete",
        product_id="prod_laptop_01",
        category="electronics",
        price=1299,
        quantity=2,
    )
    event = ClickstreamEvent.from_dict(payload)
    serialized = json.loads(event.to_json())

    assert serialized["event_type"] == "purchase"
    assert serialized["event_timestamp"] == "2026-12-08T07:00:00Z"
    assert serialized["price"] == 1299.0
    assert isinstance(serialized["price"], float)
    assert serialized["quantity"] == 2
    assert ClickstreamEvent.from_dict(serialized) == event


def test_valid_search_and_free_item_edge_case() -> None:
    """Search events accept query text, and zero-priced items are valid."""
    search_event = ClickstreamEvent.from_dict(
        _make_base_payload(event_type="search", search_query="  wireless mouse  ")
    )
    assert search_event.search_query == "wireless mouse"

    free_purchase = ClickstreamEvent.from_dict(
        _make_base_payload(
            event_type="purchase",
            product_id="prod_promo_00",
            price=0.0,
            quantity=1,
        )
    )
    assert free_purchase.price == 0.0


@pytest.mark.parametrize(
    "missing_key",
    ["event_id", "event_type", "event_timestamp", "user_id", "session_id"],
)
def test_missing_required_field_raises(missing_key: str) -> None:
    """Omitting any core required field raises EventValidationError."""
    payload = _make_base_payload()
    del payload[missing_key]

    with pytest.raises(EventValidationError, match=missing_key):
        ClickstreamEvent.from_dict(payload)


def test_non_dict_payload_raises() -> None:
    """Passing a non-dictionary payload fails explicitly."""
    with pytest.raises(EventValidationError, match="dictionary"):
        ClickstreamEvent.from_dict(["not", "a", "dict"])  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("overrides", "error_fragment"),
    [
        ({"event_id": "not-a-uuid"}, "event_id"),
        ({"event_type": "hover_button"}, "Unsupported 'event_type'"),
        ({"event_timestamp": "2026-12-08T07:00:00"}, "timezone"),
        ({"event_timestamp": "not-a-timestamp"}, "ISO-8601"),
        ({"user_id": "   "}, "user_id"),
        ({"session_id": ""}, "session_id"),
        ({"page_url": "   "}, "page_url"),
    ],
)
def test_invalid_field_values_raise(
    overrides: dict[str, Any], error_fragment: str
) -> None:
    """Malformed UUIDs, unknown event types, naive timestamps, and blanks fail."""
    payload = _make_base_payload(**overrides)

    with pytest.raises(EventValidationError, match=error_fragment):
        ClickstreamEvent.from_dict(payload)


@pytest.mark.parametrize(
    ("overrides", "error_fragment"),
    [
        ({"event_type": "product_view"}, "product_id"),
        ({"event_type": "add_to_cart"}, "product_id"),
        (
            {"event_type": "purchase", "price": 19.99, "quantity": 1},
            "product_id",
        ),
        (
            {"event_type": "purchase", "product_id": "prod_1", "quantity": 1},
            "price",
        ),
        (
            {"event_type": "purchase", "product_id": "prod_1", "price": 19.99},
            "quantity",
        ),
        ({"event_type": "search"}, "search_query"),
    ],
)
def test_conditional_event_rules_enforced(
    overrides: dict[str, Any], error_fragment: str
) -> None:
    """Event-specific required fields are enforced for product, purchase, and search."""
    payload = _make_base_payload(**overrides)

    with pytest.raises(EventValidationError, match=error_fragment):
        ClickstreamEvent.from_dict(payload)


@pytest.mark.parametrize(
    ("overrides", "error_fragment"),
    [
        ({"price": -1.5}, "price"),
        ({"price": float("nan")}, "price"),
        ({"price": float("inf")}, "price"),
        ({"price": True}, "price"),
        ({"quantity": 0}, "quantity"),
        ({"quantity": -2}, "quantity"),
        ({"quantity": 1.5}, "quantity"),
        ({"quantity": False}, "quantity"),
    ],
)
def test_invalid_numeric_values_raise(
    overrides: dict[str, Any], error_fragment: str
) -> None:
    """Negative, non-finite, boolean, and fractional numeric fields are rejected."""
    payload = _make_base_payload(
        event_type="purchase",
        product_id="prod_1",
        price=10.0,
        quantity=1,
    )
    payload.update(overrides)

    with pytest.raises(EventValidationError, match=error_fragment):
        ClickstreamEvent.from_dict(payload)
