from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field
from typing import Any, Literal, Optional

Status = Literal["intake", "submitted", "approved", "denied", "withdrawn", "stalled"]

class CreatedBy(BaseModel):
    user_id: Optional[str] = None
    role: Optional[str] = None  # broker|mlo|assistant

class Deal(BaseModel):
    purpose: Optional[str] = None
    occupancy: Optional[str] = None
    property_type: Optional[str] = None
    state: Optional[str] = None
    target_close_days: Optional[int] = None

class CaseCreate(BaseModel):
    tenant_id: str = Field(min_length=1)
    created_by: Optional[CreatedBy] = None
    status: Status = "intake"
    deal: Optional[Deal] = None
    payload: dict[str, Any] = Field(default_factory=dict)

class CasePatch(BaseModel):
    status: Optional[Status] = None
    deal: Optional[Deal] = None
    payload: Optional[dict[str, Any]] = None
    calculations: Optional[dict[str, float]] = None
    risk_flags: Optional[list[dict[str, Any]]] = None

class CaseOut(BaseModel):
    case_id: str
    tenant_id: str
    status: Status
    created_at: datetime
    updated_at: datetime
    deal: Optional[Deal] = None
    payload: dict[str, Any] = Field(default_factory=dict)
    calculations: dict[str, Any] = Field(default_factory=dict)
    risk_flags: list[dict[str, Any]] = Field(default_factory=list)