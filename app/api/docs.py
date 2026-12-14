"""API documentation pages, protected by their own username and password."""
import secrets
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.core.config import Settings

basic = HTTPBasic(auto_error=False)


def add_docs(app: FastAPI, settings: Settings) -> None:
    username = settings.docs_username
    password = settings.docs_password.get_secret_value() if settings.docs_password else ""
    locked = bool(username and password)
    if not locked and settings.app_env != "development":
        return

    def check(given: Annotated[HTTPBasicCredentials | None, Depends(basic)]) -> None:
        if not locked:
            return
        # Compare both values every time, so timing does not reveal which was wrong.
        name_ok = secrets.compare_digest((given.username if given else "").encode(), username.encode())
        password_ok = secrets.compare_digest((given.password if given else "").encode(), password.encode())
        if not (name_ok and password_ok):
            raise HTTPException(401, "Documentation login required.", headers={"WWW-Authenticate": "Basic"})

    guard = [Depends(check)]

    @app.get("/openapi.json", include_in_schema=False, dependencies=guard)
    def schema():
        return app.openapi()

    @app.get("/docs", include_in_schema=False, dependencies=guard)
    def swagger():
        return get_swagger_ui_html(openapi_url="/openapi.json", title=app.title,
                                   swagger_ui_parameters={"persistAuthorization": True, "filter": True})

    @app.get("/redoc", include_in_schema=False, dependencies=guard)
    def redoc():
        return get_redoc_html(openapi_url="/openapi.json", title=app.title)
