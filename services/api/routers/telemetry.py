"""HTTP adapter for the canonical telemetry service."""

from typing import Any

from fastapi import APIRouter, Body, Depends

from services.api.security import get_current_user
from services.api.telemetry_service import (
    TelemetryBatchResponse,
    process_telemetry_batch,
)
from services.api.user_models import User

router = APIRouter(tags=["telemetry"])


@router.post("/telemetry/events", status_code=200)
def receive_telemetry(
    payload: Any = Body(...),
    current_user: User = Depends(get_current_user),
) -> TelemetryBatchResponse:
    """Validate events independently and persist valid events as one batch."""
    if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="Expected an object containing an events list")
    return process_telemetry_batch(payload["events"], current_user)
