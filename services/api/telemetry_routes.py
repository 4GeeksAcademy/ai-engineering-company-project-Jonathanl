"""Temporary telemetry ingestion endpoint used to verify event payloads."""

import logging

from fastapi import APIRouter

from services.api.telemetry_models import TelemetryBatch


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/events")
async def receive_events(batch: TelemetryBatch) -> dict[str, int]:
    """Log the received event types and acknowledge the batch without persistence."""
    event_types = [event.event_type for event in batch.events]
    logger.info("Received telemetry batch: count=%d event_types=%s", len(event_types), event_types)
    return {"received": len(batch.events)}