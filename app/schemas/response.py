"""Shared, typed HTTP response contracts."""
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ValidationIssue(BaseModel):
    location: list[str | int]
    type: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[ValidationIssue] | None = None


class BaseResponse(BaseModel, Generic[T]):
    message: str
    code: str
    data: T
    error: None = None


class FailureResponse(BaseModel):
    message: str
    code: str
    data: None = None
    error: ErrorDetail
