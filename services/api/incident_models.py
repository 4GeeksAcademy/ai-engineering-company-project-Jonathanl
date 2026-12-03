"""Validated data models for Nexova incidents."""

from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


IncidentCategory = Literal[
    "technical_failure",
    "process_error",
    "client_complaint",
    "candidate_issue",
    "staff_issue",
    "sla_breach",
    "data_quality",
    "other",
]
IncidentStatus = Literal["open", "in_progress", "resolved", "discarded"]
IncidentOrigin = Literal["customer", "branch", "internal"]
IncidentBranch = Literal[
    "central",
    "valencia_operations",
    "miami_office",
    "remote",
]

class IncidentCreate(BaseModel):
    """Fields supplied when creating an incident; generated fields are excluded."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    category: IncidentCategory
    status: IncidentStatus
    origin: IncidentOrigin
    branch: IncidentBranch

    @field_validator("title", "description")
    @classmethod
    def reject_whitespace_only(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El campo no puede estar vacío.")
        return value


class Incident(IncidentCreate):
    """Persisted incident with an automatically generated UUID and UTC timestamps."""

    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class IncidentListItem(BaseModel):
    """Campos usados por el listado; omite updated_at, que la UI no muestra."""

    id: UUID
    title: str
    description: str
    category: IncidentCategory
    status: IncidentStatus
    origin: IncidentOrigin
    branch: IncidentBranch
    created_at: datetime


class IncidentSummary(BaseModel):
    total: int = Field(ge=0)
    by_status: dict[IncidentStatus, int]
    by_category: dict[IncidentCategory, int]
    by_origin: dict[IncidentOrigin, int]
    by_branch: dict[IncidentBranch, int]


class IncidentStatusResponse(BaseModel):
    id: UUID
    status: IncidentStatus
    updated_at: datetime


class IncidentCreateResponse(BaseModel):
    id: UUID
    title: str
    status: IncidentStatus
    created_at: datetime
