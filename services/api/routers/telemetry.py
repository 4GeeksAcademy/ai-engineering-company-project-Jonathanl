"""HTTP adapter for the canonical telemetry service."""

from fastapi import APIRouter, Depends

from services.api.security import get_current_user
from services.api.telemetry_service import (
    TelemetryBatch,
    TelemetryBatchResponse,
    process_telemetry_batch,
)
from services.api.user_models import User

router = APIRouter(tags=["telemetry"])


@router.post("/telemetry/events", status_code=200)
async def receive_telemetry(
    batch: TelemetryBatch,
    current_user: User = Depends(get_current_user),
) -> TelemetryBatchResponse:
    """Validate the request at the boundary and delegate processing."""
    return process_telemetry_batch(batch, current_user)
