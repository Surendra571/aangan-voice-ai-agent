"""Healthcheck response schemas."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Standard service health response."""

    status: Literal["ok", "degraded"]
    service: str
    environment: str
    database: Literal["connected", "unavailable", "not_checked"] = "not_checked"
