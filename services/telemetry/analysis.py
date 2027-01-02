"""Aggregated operational analysis for Nexova telemetry events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text

from services.api.database import get_sqlmodel_engine_instance


REPORT_SQL = text(
    """
    SELECT
        event_type,
        COUNT(*) AS event_count,
        COALESCE(SUM(CASE WHEN event_type = 'inbound_order_created'
            THEN NULLIF(tags->>'quantity', '')::numeric ELSE 0 END), 0) AS inbound_units,
        COALESCE(SUM(CASE WHEN event_type = 'inbound_order_created' AND tags->>'currency' = 'EUR'
            THEN NULLIF(tags->>'total_cost', '')::numeric ELSE 0 END), 0) AS inbound_cost_eur,
        COALESCE(SUM(CASE WHEN event_type = 'inbound_order_created' AND tags->>'currency' = 'USD'
            THEN NULLIF(tags->>'total_cost', '')::numeric ELSE 0 END), 0) AS inbound_cost_usd,
        COALESCE(SUM(CASE WHEN event_type = 'outbound_order_created'
            THEN NULLIF(tags->>'quantity', '')::numeric ELSE 0 END), 0) AS outbound_units,
        COALESCE(AVG(CASE WHEN event_type = 'api_latency_recorded'
            THEN NULLIF(tags->>'duration_ms', '')::numeric END), 0) AS avg_latency_ms,
        COALESCE(MAX(CASE WHEN event_type = 'api_latency_recorded'
            THEN NULLIF(tags->>'duration_ms', '')::numeric END), 0) AS max_latency_ms,
        COUNT(*) FILTER (WHERE event_type = 'auth_login_attempted'
            AND tags->>'result' = 'success') AS login_successes,
        COUNT(*) FILTER (WHERE event_type = 'auth_login_attempted'
            AND tags->>'result' = 'failure') AS login_failures,
        COUNT(*) FILTER (WHERE event_type = 'frontend_error_reported'
            AND tags->>'severity' IN ('error', 'fatal')) AS frontend_errors
    FROM telemetry_events
    WHERE timestamp >= :start_at AND timestamp < :end_at
    GROUP BY event_type
    ORDER BY event_type
    """
)


def _as_int(value: Any) -> int:
    return int(value or 0)


def _as_float(value: Any) -> float:
    return float(value or 0)


def analyze_telemetry(
    start_at: datetime,
    end_at: datetime,
) -> dict[str, Any]:
    """Return aggregates for [start_at, end_at), without exposing event/user data."""
    if start_at.tzinfo is None or start_at.utcoffset() is None:
        raise ValueError("start_at must include a timezone")
    if end_at.tzinfo is None or end_at.utcoffset() is None:
        raise ValueError("end_at must include a timezone")
    if start_at >= end_at:
        raise ValueError("start_at must be earlier than end_at")

    with get_sqlmodel_engine_instance().connect() as connection:
        rows = connection.execute(
            REPORT_SQL,
            {"start_at": start_at, "end_at": end_at},
        ).mappings().all()

    by_type: dict[str, dict[str, Any]] = {}
    totals: dict[str, Any] = {
        "events": 0,
        "inbound_orders": 0,
        "inbound_units": 0,
        "inbound_cost_by_currency": {"EUR": 0.0, "USD": 0.0},
        "outbound_orders": 0,
        "outbound_units": 0,
        "threshold_crossings": 0,
        "cost_variances": 0,
        "avg_api_latency_ms": 0.0,
        "max_api_latency_ms": 0.0,
        "login_attempts": 0,
        "login_successes": 0,
        "login_failures": 0,
        "frontend_errors": 0,
    }
    for row in rows:
        event_type = str(row["event_type"])
        count = _as_int(row["event_count"])
        inbound_units = _as_int(row["inbound_units"])
        inbound_cost_eur = _as_float(row["inbound_cost_eur"])
        inbound_cost_usd = _as_float(row["inbound_cost_usd"])
        outbound_units = _as_int(row["outbound_units"])
        avg_latency = _as_float(row["avg_latency_ms"])
        max_latency = _as_float(row["max_latency_ms"])
        successes = _as_int(row["login_successes"])
        failures = _as_int(row["login_failures"])
        frontend_errors = _as_int(row["frontend_errors"])

        by_type[event_type] = {"count": count}
        totals["events"] += count
        if event_type == "inbound_order_created":
            totals["inbound_orders"] = count
            totals["inbound_units"] = inbound_units
            costs = {"EUR": round(inbound_cost_eur, 2), "USD": round(inbound_cost_usd, 2)}
            totals["inbound_cost_by_currency"] = costs
            by_type[event_type].update({"units": inbound_units, "total_cost_by_currency": costs})
        elif event_type == "outbound_order_created":
            totals["outbound_orders"] = count
            totals["outbound_units"] = outbound_units
            by_type[event_type]["units"] = outbound_units
        elif event_type == "stock_threshold_triggered":
            totals["threshold_crossings"] = count
        elif event_type == "kit_cost_variance_detected":
            totals["cost_variances"] = count
        elif event_type == "api_latency_recorded":
            totals["avg_api_latency_ms"] = round(avg_latency, 2)
            totals["max_api_latency_ms"] = round(max_latency, 2)
            by_type[event_type].update({
                "avg_duration_ms": round(avg_latency, 2),
                "max_duration_ms": round(max_latency, 2),
            })
        elif event_type == "auth_login_attempted":
            totals["login_successes"] = successes
            totals["login_failures"] = failures
            totals["login_attempts"] = successes + failures
            by_type[event_type].update({"successes": successes, "failures": failures})
        elif event_type == "frontend_error_reported":
            totals["frontend_errors"] = frontend_errors
            by_type[event_type]["error_or_fatal"] = frontend_errors

    # Overall count is maintained as a separate metric, so future event types remain included.
    return {
        "period": {
            "start": start_at.astimezone(timezone.utc).isoformat(),
            "end": end_at.astimezone(timezone.utc).isoformat(),
        },
        "totals": totals,
        "events_by_type": by_type,
        "notes": [
            "Las métricas reflejan solo eventos persistidos dentro del intervalo [start, end).",
            "El costo de entradas se presenta separado por moneda; no se convierten EUR y USD entre sí.",
            "La latencia es promedio y máximo, no percentil; depende de que api_latency_recorded esté instrumentado.",
            "Los conteos no implican cobertura completa ni equivalen a métricas de inventario autoritativas.",
        ],
    }
