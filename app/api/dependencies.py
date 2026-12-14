"""Request dependencies: database session, logged-in identity and access rules."""
from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import Identity, read_access_token, unauthorized
from app.models import Organization, OrganizationMembership, RefreshToken, User
from app.services.deal_service import expire_unpaid

bearer = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login.")

def get_db(request: Request) -> Generator[Session, None, None]:
    with request.app.state.session_factory() as session:
        # close rolls back uncommitted work; services explicitly commit transactions.
        yield session


def get_identity(request: Request, session: Annotated[Session, Depends(get_db)],
                 credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> Identity:
    if credentials is None:
        raise unauthorized()
    user_id, organization_id, session_id = read_access_token(request.app.state.settings, credentials.credentials)
    # Checked on every request, so logout takes effect immediately.
    alive = session.scalar(select(RefreshToken.id).where(
        RefreshToken.session_id == session_id, RefreshToken.user_id == user_id,
        RefreshToken.revoked_at.is_(None), RefreshToken.used_at.is_(None), RefreshToken.expires_at > func.now()).limit(1))
    if alive is None:
        raise unauthorized("Your session has ended. Please log in again.")
    organization = session.get(Organization, organization_id)
    user = session.get(User, user_id)
    membership = session.scalar(select(OrganizationMembership).where(
        OrganizationMembership.user_id == user_id, OrganizationMembership.organization_id == organization_id,
        OrganizationMembership.is_active.is_(True)))
    if not organization or not organization.is_active or not user or not user.is_active or not membership:
        raise HTTPException(403, "An active business membership is required.")
    return Identity(user, organization, membership)


Actor = Annotated[Identity, Depends(get_identity)]


def release_unpaid(session: Annotated[Session, Depends(get_db)]) -> None:
    """Free stock held by unpaid deals before anyone reads or trades it."""
    expire_unpaid(session)


def get_org(identity: Actor) -> Organization:
    """Any logged-in business, any role."""
    return identity.organization


def get_manager_org(identity: Actor) -> Organization:
    return identity.require_manager()


def get_seller(identity: Actor) -> Organization:
    return identity.require_account("SELLER")


def get_seller_manager(identity: Actor) -> Organization:
    identity.require_account("SELLER")
    return identity.require_manager()


def get_buyer(identity: Actor) -> Organization:
    return identity.require_account("BUYER")


def get_buyer_manager(identity: Actor) -> Organization:
    identity.require_account("BUYER")
    return identity.require_manager()
