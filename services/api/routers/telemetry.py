import logging
from math import isfinite
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator

from services.api.security import get_current_user
from services.api.user_models import User

logger = logging.getLogger(__name__)
router = APIRouter(tags=["telemetry"])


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
        if not all(isfinite(value) for value in (
            self.unit_cost,
            self.historical_unit_cost,
            self.variance_percent,
            self.threshold_percent,
        )):
            raise ValueError("cost and variance values must be finite")
        expected = (self.unit_cost - self.historical_unit_cost) / self.historical_unit_cost * 100
        if abs(expected - self.variance_percent) > 1e-6:
            raise ValueError("variance_percent does not match the supplied costs")
        if abs(self.variance_percent) <= self.threshold_percent:
            raise ValueError("variance must exceed threshold")
        return self


class TelemetryEvent(BaseModel):
    """Standard Nexova telemetry envelope; event-specific validation is deferred."""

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
    def validate_known_inventory_event(self):
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        schemas = {
            "inbound_order_created": InboundProperties,
            "outbound_order_created": OutboundProperties,
            "stock_threshold_triggered": ThresholdProperties,
            "direct_stock_edit_rejected": DirectEditRejectedProperties,
            "kit_cost_variance_detected": KitCostVarianceProperties,
        }
        schema = schemas.get(self.event_type)
        if schema is not None:
            schema.model_validate(self.properties)
        return self


class TelemetryBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[TelemetryEvent] = Field(max_length=20)


class TelemetryBatchResponse(BaseModel):
    received: int
    events: list[TelemetryEvent]


@router.post("/telemetry/events", status_code=200)
async def receive_telemetry(
    batch: TelemetryBatch,
    current_user: User = Depends(get_current_user),
) -> TelemetryBatchResponse:
    logger.info("Received telemetry batch with %d events", len(batch.events))
    for event in batch.events:
        # Never trust an identity supplied by the browser; derive it from the validated JWT.
        event.user_id = str(current_user.id)
        logger.info("Received telemetry event_type=%s user_id=%s", event.event_type, event.user_id)
    return TelemetryBatchResponse(received=len(batch.events), events=batch.events)