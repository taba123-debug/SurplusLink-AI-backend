"""Sign-up, login and refresh-token sessions. Sessions live in Postgres."""
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update

from app.core import security
from app.models import Organization, OrganizationMembership, RefreshToken, User
from app.seed import demo_id, seed
from app.services.demo_data import renew_demo_data
from app.services.marketplace import now

MAX_FAILED_LOGINS = 10
LOCK_TIME = timedelta(minutes=15)
INVALID_LOGIN = "Email or password is incorrect."


def account(user, organization, membership) -> dict:
    return {"account_type": security.account_type(organization), "role": membership.role,
            "user": {"id": user.id, "full_name": user.full_name, "email": user.email},
            "organization": {"id": organization.id, "name": organization.name, "city": organization.city}}


def issue(session, settings, user, organization, membership, session_id=None) -> dict:
    """Add one refresh token to a session and return both tokens. Caller commits."""
    session_id = session_id or uuid4()
    refresh_token = security.new_refresh_token()
    session.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.expires_at <= func.now()))
    session.add(RefreshToken(user_id=user.id, organization_id=organization.id, session_id=session_id,
                             token_hash=security.token_hash(refresh_token),
                             expires_at=now() + timedelta(days=settings.refresh_token_days)))
    session.flush()
    return account(user, organization, membership) | {
        "access_token": security.create_access_token(settings, user.id, organization.id, session_id),
        "refresh_token": refresh_token, "expires_in": settings.access_token_minutes * 60}


def active_membership(session, user, organization_id=None):
    query = (select(OrganizationMembership, Organization).join(Organization, Organization.id == OrganizationMembership.organization_id)
             .where(OrganizationMembership.user_id == user.id, OrganizationMembership.is_active.is_(True),
                    Organization.is_active.is_(True)))
    if organization_id:
        query = query.where(Organization.id == organization_id)
    return session.execute(query.order_by(OrganizationMembership.created_at, OrganizationMembership.id)).first()


def register(session, settings, data) -> dict:
    email = data.email.lower()
    if session.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(409, "This email is already registered.")
    organization = Organization(name=data.organization_name, city=data.city, area=data.area, address=data.address,
                                business_type="BAKERY" if data.account_type == "SELLER" else "RETAILER",
                                contact_email=email, contact_phone=data.phone)
    user = User(full_name=data.full_name, email=email, password_hash=security.hash_password(data.password))
    session.add_all([organization, user])
    session.flush()
    membership = OrganizationMembership(user_id=user.id, organization_id=organization.id, role="OWNER")
    session.add(membership)
    session.flush()
    result = issue(session, settings, user, organization, membership)
    session.commit()
    return result


def login(session, settings, data) -> dict:
    user = session.scalar(select(User).where(func.lower(User.email) == data.email.lower())
                          .with_for_update().execution_options(populate_existing=True))
    if user and user.locked_until and user.locked_until > now():
        raise HTTPException(429, "Too many failed logins. Try again in 15 minutes.")
    stored = user.password_hash if user else None
    valid = security.verify_password(stored or security.DUMMY_HASH, data.password)
    if not (stored and valid and user.is_active):
        if user:
            user.failed_login_count += 1
            if user.failed_login_count >= MAX_FAILED_LOGINS:
                user.failed_login_count, user.locked_until = 0, now() + LOCK_TIME
            session.commit()
        raise security.unauthorized(INVALID_LOGIN)
    found = active_membership(session, user)
    if not found:
        raise HTTPException(403, "An active business membership is required.")
    user.failed_login_count, user.locked_until = 0, None
    result = issue(session, settings, user, found[1], found[0])
    session.commit()
    return result


def demo_login(session, settings, account_type) -> dict:
    if not settings.demo_mode:
        raise HTTPException(403, "The demo is turned off.")
    index = 0 if account_type == "SELLER" else 2
    seed(session)
    renew_demo_data(session)
    user = session.get(User, demo_id(f"user-{index}"))
    found = active_membership(session, user, demo_id(f"org-{index}"))
    if not user.is_active or not found:
        raise HTTPException(403, "The demo account is unavailable.")
    result = issue(session, settings, user, found[1], found[0])
    session.commit()
    return result


def revoke(session, session_id) -> None:
    session.execute(update(RefreshToken).where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
                    .values(revoked_at=func.now()))


def refresh(session, settings, refresh_token) -> dict:
    # The row lock makes two refreshes with one token happen one after the other.
    row = session.scalar(select(RefreshToken).where(RefreshToken.token_hash == security.token_hash(refresh_token))
                         .with_for_update().execution_options(populate_existing=True))
    ended = "Your session has ended. Please log in again."
    if row is None:
        raise security.unauthorized(ended)
    if row.used_at:
        # A replaced token came back: treat it as stolen and end the session.
        revoke(session, row.session_id)
        session.commit()
        raise security.unauthorized(ended)
    if row.revoked_at or row.expires_at <= now():
        raise security.unauthorized(ended)
    user = session.get(User, row.user_id)
    found = active_membership(session, user, row.organization_id)
    if not user.is_active or not found:
        raise security.unauthorized(ended)
    row.used_at = now()
    result = issue(session, settings, user, found[1], found[0], row.session_id)
    session.commit()
    return result


def logout(session, refresh_token) -> dict:
    session_id = session.scalar(select(RefreshToken.session_id).where(RefreshToken.token_hash == security.token_hash(refresh_token)))
    if session_id:
        revoke(session, session_id)
        session.commit()
    return {"message": "Logged out."}
