import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field


logger = logging.getLogger(__name__)
router = APIRouter(tags=["telemetry"])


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


class TelemetryBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[TelemetryEvent]


@router.post("/telemetry/events", status_code=200)
async def receive_telemetry(batch: TelemetryBatch) -> dict[str, int]:
    logger.info("Received telemetry batch with %d events", len(batch.events))
    for event in batch.events:
        logger.info("Received telemetry event_type=%s", event.event_type)
    return {"received": len(batch.events)}