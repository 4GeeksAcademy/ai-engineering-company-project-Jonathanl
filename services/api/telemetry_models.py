"""Pydantic models for the telemetry event envelope and batch endpoint."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TelemetryEvent(BaseModel):
    """A single event using Nexova's standard telemetry envelope."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    timestamp: datetime
    session_id: str | None = Field(..., min_length=1)
    user_id: str | None = Field(..., min_length=1)
    event_type: str = Field(..., min_length=1)
    schemaVersion: str = Field(..., pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    requestId: str | None = Field(..., min_length=1)
    properties: dict[str, Any]

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_include_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value

    @field_validator("event_type")
    @classmethod
    def event_type_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("event_type must not be blank")
        return value


class TelemetryBatch(BaseModel):
    """A batch accepted by the temporary telemetry capture endpoint."""

    model_config = ConfigDict(extra="forbid")

    events: list[TelemetryEvent]