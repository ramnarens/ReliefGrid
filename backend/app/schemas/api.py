from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any | None = None


class InventoryAdjustRequest(BaseModel):
    owner_type: str = "WAREHOUSE"
    owner_id: str
    resource_id: str
    delta: float
    reason: str = "OPERATOR_ADJUSTMENT"


class ReplenishmentCreateRequest(BaseModel):
    supplier_id: str
    warehouse_id: str
    resource_id: str
    quantity: float = Field(gt=0)


class RoadActionRequest(BaseModel):
    reason: str = "Operator manual update"
    water_depth_m: float = Field(default=1.2, ge=0.0)


class SpeedRequest(BaseModel):
    speed: float = Field(ge=0.5, le=4.0)


class AutonomyRequest(BaseModel):
    autonomy_mode: str  # AUTONOMOUS | APPROVAL


class OrderItemInput(BaseModel):
    resource_id: str
    quantity: float = Field(gt=0)


class OrderCreateRequest(BaseModel):
    camp_id: str
    items: list[OrderItemInput]


class AgentRunRequest(BaseModel):
    trigger: str = "MANUAL_OPERATOR_RUN"
