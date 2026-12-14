from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, get_db
from app.schemas.auth import (AccountResponse, AuthResponse, DemoLoginRequest, LoginRequest, MessageResponse,
                              RefreshRequest, RegisterRequest)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])
DB = Annotated[Session, Depends(get_db)]


@router.post("/register", response_model=AuthResponse, status_code=201, summary="Create a business account")
def register(data: RegisterRequest, request: Request, session: DB):
    return auth_service.register(session, request.app.state.settings, data)


@router.post("/login", response_model=AuthResponse)
def login(data: LoginRequest, request: Request, session: DB):
    return auth_service.login(session, request.app.state.settings, data)


@router.post("/demo", response_model=AuthResponse, summary="Try the demo as a seller or buyer")
def demo(data: DemoLoginRequest, request: Request, session: DB):
    return auth_service.demo_login(session, request.app.state.settings, data.account_type)


@router.post("/refresh", response_model=AuthResponse, summary="Swap a refresh token for a new pair")
def refresh(data: RefreshRequest, request: Request, session: DB):
    return auth_service.refresh(session, request.app.state.settings, data.refresh_token)


@router.post("/logout", response_model=MessageResponse)
def logout(data: RefreshRequest, session: DB):
    return auth_service.logout(session, data.refresh_token)


@router.get("/me", response_model=AccountResponse)
def me(identity: Actor):
    return auth_service.account(identity.user, identity.organization, identity.membership)
