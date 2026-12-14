from typing import Literal

from pydantic import BaseModel
from app.schemas.response import ErrorDetail


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["surpluslink-api"] = "surpluslink-api"


class ReadinessResponse(BaseModel):
    status: Literal["ready"] = "ready"
    database: Literal["connected"] = "connected"


class PingResponse(BaseModel):
    message: str = "SurplusLink API v1 is running"


class ErrorResponse(BaseModel):
    error: ErrorDetail
