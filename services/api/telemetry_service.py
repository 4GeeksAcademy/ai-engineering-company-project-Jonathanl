"""Canonical validation and processing for telemetry batches."""

import json
import logging
from datetime import datetime
from math import isfinite
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import text

from services.api.database import get_sqlmodel_engine_instance
from services.api.user_models import User

logger = logging.getLogger(__name__)


class InventoryEventProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    office: str = Field(pattern=r"^(valencia|miami)$")
    product_id: str = Field(min_length=1)
    product_category: str = Field(pattern=r"^(training_kit|certification|onboarding_equipment)$")
    programme_id: str = Field(min_length=1)
    quantity: int = Field(ge=0)
    currency: str = Field(pattern=r"^(EUR|USD)$")

    @model_validator(mode="after")
    def validate_currency(self):
        expected = "EUR" if self.office == "valencia" else "USD"
        if self.currency != expected:
            raise ValueError(f"{self.office} requires {expected}")
        return self


class InboundProperties(InventoryEventProperties):
    quantity: int = Field(ge=1)
    order_id: str = Field(min_length=1)
    supplier_id: str = Field(min_length=1)
    unit_cost: float = Field(ge=0)
    total_cost: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_costs(self):
        if not isfinite(self.unit_cost) or not isfinite(self.total_cost):
            raise ValueError("cost values must be finite")
        return self


class OutboundProperties(InventoryEventProperties):
    quantity: int = Field(ge=1)
    order_id: str = Field(min_length=1)
    delivery_type: str = Field(pattern=r"^(allocation|consumption)$")


class ThresholdProperties(InventoryEventProperties):
    stock_before: int = Field(ge=0)
    minimum_stock: int = Field(ge=1)
    triggering_order_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_crossing(self):
        if not self.stock_before >= self.minimum_stock > self.quantity:
            raise ValueError("event must represent a downward threshold crossing")
        return self


class DirectEditRejectedProperties(InventoryEventProperties):
    stock_before: int = Field(ge=0)
    rejection_reason: str = Field(pattern=r"^direct_edit_not_allowed$")


class KitCostVarianceProperties(InventoryEventProperties):
    quantity: int = Field(ge=1)
    order_id: str = Field(min_length=1)
    supplier_id: str = Field(min_length=1)
    unit_cost: float = Field(ge=0)
    historical_unit_cost: float = Field(gt=0)
    variance_percent: float
    threshold_percent: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_variance(self):
        values = (
            self.unit_cost,
            self.historical_unit_cost,
            self.variance_percent,
            self.threshold_percent,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("cost and variance values must be finite")
        expected = (self.unit_cost - self.historical_unit_cost) / self.historical_unit_cost * 100
        if abs(expected - self.variance_percent) > 1e-6:
            raise ValueError("variance_percent does not match the supplied costs")
        if abs(self.variance_percent) <= self.threshold_percent:
            raise ValueError("variance must exceed threshold")
        return self


class BackofficeSectionViewedProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section: str = Field(pattern=r"^(inventory|incidents|suppliers|profiles|users|reports|other)$")


class FrontendErrorProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error_class: str = Field(pattern=r"^(network|render|validation|runtime|unknown)$")
    area: str = Field(pattern=r"^(inventory|incidents|suppliers|auth|navigation|other)$")
    severity: str = Field(pattern=r"^(warning|error|fatal)$")


class ApiLatencyProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    route_group: str = Field(pattern=r"^(auth|inventory|incidents|suppliers|profiles|users|other)$")
    method: str = Field(pattern=r"^(GET|POST|PUT|PATCH|DELETE|OTHER)$")
    status_class: str = Field(pattern=r"^(2xx|3xx|4xx|5xx)$")
    duration_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_finite_duration(self):
        if not isfinite(self.duration_ms):
            raise ValueError("duration_ms must be finite")
        return self


class AuthLoginAttemptProperties(BaseModel):
    model_config = ConfigDict(extra="forbid")

    result: str = Field(pattern=r"^(success|failure)$")
    reason_code: str = Field(pattern=r"^(authenticated|authentication_failed)$")

    @model_validator(mode="after")
    def validate_reason(self):
        expected = "authenticated" if self.result == "success" else "authentication_failed"
        if self.reason_code != expected:
            raise ValueError("reason_code does not match result")
        return self


EVENT_PROPERTIES_MODELS: dict[str, type[BaseModel]] = {
    "inbound_order_created": InboundProperties,
    "outbound_order_created": OutboundProperties,
    "stock_threshold_triggered": ThresholdProperties,
    "direct_stock_edit_rejected": DirectEditRejectedProperties,
    "kit_cost_variance_detected": KitCostVarianceProperties,
    "backoffice_section_viewed": BackofficeSectionViewedProperties,
    "frontend_error_reported": FrontendErrorProperties,
    "api_latency_recorded": ApiLatencyProperties,
    "auth_login_attempted": AuthLoginAttemptProperties,
}


class TelemetryEvent(BaseModel):
    """Standard Nexova telemetry envelope with allowlisted known event schemas."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    timestamp: datetime
    session_id: str | None
    user_id: str | None
    event_type: str = Field(min_length=1, max_length=100, pattern=r"^[a-z][a-z0-9_]*$")
    schemaVersion: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    requestId: str | None
    properties: dict[str, Any]

    @model_validator(mode="after")
    def validate_event(self):
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        properties_model = EVENT_PROPERTIES_MODELS.get(self.event_type)
        if properties_model is None:
            raise ValueError("event_type is not in the telemetry allowlist")
        properties_model.model_validate(self.properties)
        return self


class TelemetryBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[TelemetryEvent] = Field(max_length=20)


class TelemetryBatchResponse(BaseModel):
    received: int
    stored: int
    rejected: int


TELEMETRY_BULK_INSERT = text(
    """
    INSERT INTO telemetry_events
        (event_id, timestamp, session_id, user_id, event_type, schema_version, request_id, tags)
    VALUES
        (:event_id, :timestamp, :session_id, :user_id, :event_type, :schema_version, :request_id, CAST(:tags AS jsonb))
    """
)


def persist_telemetry_events(events: list[TelemetryEvent]) -> None:
    """Persist validated events with one PostgreSQL executemany/bulk operation."""
    if not events:
        return

    rows = [
        {
            "event_id": str(event.event_id),
            "timestamp": event.timestamp,
            "session_id": event.session_id,
            "user_id": event.user_id,
            "event_type": event.event_type,
            "schema_version": event.schemaVersion,
            "request_id": event.requestId,
            "tags": json.dumps(event.properties, separators=(",", ":")),
        }
        for event in events
    ]
    engine = get_sqlmodel_engine_instance()
    with engine.begin() as connection:
        connection.execute(TELEMETRY_BULK_INSERT, rows)


def process_telemetry_batch(raw_events: list[Any], current_user: User) -> TelemetryBatchResponse:
    """Validate events individually and persist the valid subset atomically."""
    received = len(raw_events)
    valid_events: list[TelemetryEvent] = []
    rejected = 0
    logger.info("Received telemetry batch with %d events", received)

    for raw_event in raw_events:
        try:
            event = TelemetryEvent.model_validate(raw_event)
        except ValidationError:
            rejected += 1
            logger.info("Rejected invalid telemetry event")
            continue

        # The authenticated identity is authoritative; browser-provided user_id is not trusted.
        event.user_id = str(current_user.id)
        valid_events.append(event)

    persist_telemetry_events(valid_events)
    for event in valid_events:
        logger.info("Accepted telemetry event_type=%s", event.event_type)

    return TelemetryBatchResponse(received=received, stored=len(valid_events), rejected=rejected)