"""HTTP adapter for the canonical telemetry service."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from services.api.security import get_current_user
from services.api.telemetry_service import (
    TelemetryBatchResponse,
    process_telemetry_batch,
)
from services.api.user_models import User
from services.telemetry.analysis import analyze_telemetry

router = APIRouter(tags=["telemetry"])


@router.post("/telemetry/events", status_code=200)
def receive_telemetry(
    payload: Any = Body(...),
    current_user: User = Depends(get_current_user),
) -> TelemetryBatchResponse:
    """Validate events independently and persist valid events as one batch."""
    if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
        raise HTTPException(status_code=422, detail="Expected an object containing an events list")
    return process_telemetry_batch(payload["events"], current_user)


@router.get("/telemetry/report")
def telemetry_report(
    start: datetime | None = Query(default=None, description="Inicio ISO-8601; por defecto últimas 24 horas."),
    end: datetime | None = Query(default=None, description="Fin ISO-8601; por defecto ahora."),
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Aggregate persisted events for a bounded, timezone-aware interval."""
    end_at = end or datetime.now(timezone.utc)
    start_at = start or end_at - timedelta(hours=24)
    if start_at.tzinfo is None or start_at.utcoffset() is None:
        raise HTTPException(status_code=422, detail="'start' debe incluir zona horaria.")
    if end_at.tzinfo is None or end_at.utcoffset() is None:
        raise HTTPException(status_code=422, detail="'end' debe incluir zona horaria.")
    if start_at >= end_at:
        raise HTTPException(status_code=422, detail="'start' debe ser anterior a 'end'.")
    if end_at - start_at > timedelta(days=365):
        raise HTTPException(status_code=422, detail="El periodo del reporte no puede superar 365 días.")
    try:
        return analyze_telemetry(start_at, end_at)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="No fue posible generar el reporte de telemetría.") from exc
