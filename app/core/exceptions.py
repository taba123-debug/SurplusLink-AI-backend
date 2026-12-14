import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from sqlalchemy.exc import IntegrityError, OperationalError

from app.schemas.response import ErrorDetail, FailureResponse

logger = logging.getLogger(__name__)


class DatabaseUnavailable(Exception):
    pass


def error_response(status: int, code: str, message: str, headers=None, *, request=None, details=None) -> JSONResponse:
    error = ErrorDetail(code=code, message=message, details=details)
    content = {"error": error.model_dump(exclude_none=True)}
    if request is not None:
        prefix = request.app.state.settings.api_v2_prefix
        if request.url.path == prefix or request.url.path.startswith(prefix + "/"):
            content = FailureResponse(message=message, code=code, error=error).model_dump(mode="json")
    return JSONResponse(status_code=status, content=content, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DatabaseUnavailable)
    async def database_error(request: Request, exc: DatabaseUnavailable):
        logger.warning("event=request_failed status=503 code=DATABASE_UNAVAILABLE")
        return error_response(503, "DATABASE_UNAVAILABLE", "Database connection is currently unavailable.", request=request)

    @app.exception_handler(OperationalError)
    async def database_operational_error(request: Request, exc: OperationalError):
        logger.warning("event=request_failed status=503 code=DATABASE_UNAVAILABLE")
        return error_response(503, "DATABASE_UNAVAILABLE", "Database connection is currently unavailable.", request=request)

    @app.exception_handler(IntegrityError)
    async def database_conflict(request: Request, exc: IntegrityError):
        logger.warning("event=request_failed status=409 code=DATABASE_CONFLICT")
        return error_response(409, "DATABASE_CONFLICT", "The operation conflicts with existing data.", request=request)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        logger.warning("event=request_failed status=%s", exc.status_code)
        return error_response(exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail), exc.headers, request=request)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        logger.warning("event=request_failed status=422 code=VALIDATION_ERROR")
        # Avoid echoing submitted input, which may contain secrets.
        return error_response(422, "VALIDATION_ERROR", "Request validation failed.", request=request,
            details=[{"location": list(error["loc"]), "type": error["type"]} for error in exc.errors()])

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("event=unhandled_error status=500", exc_info=app.state.settings.debug)
        return error_response(500, "INTERNAL_SERVER_ERROR", "An unexpected error occurred.", request=request)
