"""Event schema definitions and validation helpers."""

from ingestion.schemas.clickstream_event import (
    ClickstreamEvent,
    EventType,
    EventValidationError,
)

__all__ = [
    "ClickstreamEvent",
    "EventType",
    "EventValidationError",
]
