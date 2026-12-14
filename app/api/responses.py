"""Build the v2 contract from existing endpoints without duplicating rules."""
from functools import wraps
from inspect import iscoroutinefunction, signature

from fastapi import APIRouter
from fastapi.routing import APIRoute

from app.schemas.response import BaseResponse, FailureResponse


def enveloped_endpoint(endpoint, status_code):
    code = "CREATED" if status_code == 201 else "OK"
    message = "Resource created." if status_code == 201 else "Request completed."

    def payload(result):
        return {"message": message, "code": code, "data": result, "error": None}

    if iscoroutinefunction(endpoint):
        @wraps(endpoint)
        async def wrapped(**kwargs):
            return payload(await endpoint(**kwargs))
    else:
        @wraps(endpoint)
        def wrapped(**kwargs):
            return payload(endpoint(**kwargs))
    # Resolve annotations in the original module, preserving Depends and bodies.
    wrapped.__signature__ = signature(endpoint, eval_str=True)
    return wrapped


def enveloped_router(source: APIRouter) -> APIRouter:
    result = APIRouter()
    for route in source.routes:
        if not isinstance(route, APIRoute):
            raise TypeError("Only HTTP API routes can use the response envelope")
        if route.response_model is None:
            raise TypeError(f"Missing response DTO: {route.path}")
        responses = {status: {"model": FailureResponse} for status in (400, 401, 403, 404, 409, 422, 429, 500, 502, 503, 504)}
        responses.update(route.responses)
        result.add_api_route(
            route.path, enveloped_endpoint(route.endpoint, route.status_code),
            methods=route.methods, response_model=BaseResponse[route.response_model],
            status_code=route.status_code, tags=route.tags, dependencies=route.dependencies,
            summary=route.summary, description=route.description, responses=responses,
            name=route.name, deprecated=route.deprecated,
            include_in_schema=route.include_in_schema,
        )
    return result
