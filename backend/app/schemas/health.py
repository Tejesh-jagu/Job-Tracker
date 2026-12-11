"""Health check response schemas."""

from typing import Literal

from pydantic import BaseModel


class HealthStatus(BaseModel):
    """Liveness response payload."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str


class DatabaseHealthStatus(BaseModel):
    """Database readiness response payload."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    database: Literal["connected", "disconnected"]

