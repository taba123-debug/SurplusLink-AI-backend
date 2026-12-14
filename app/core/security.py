"""Password hashing, login tokens and the identity behind a request."""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import HTTPException

from app.core.config import Settings
from app.models import Organization, OrganizationMembership, User

hasher = PasswordHasher()
# Checked for unknown emails, so response time does not reveal which emails exist.
DUMMY_HASH = hasher.hash("surpluslink-no-such-user")


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def unauthorized(message: str = "Please log in.") -> HTTPException:
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def create_access_token(settings: Settings, user_id: UUID, organization_id: UUID, session_id: UUID) -> str:
    issued = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "org": str(organization_id), "sid": str(session_id), "iat": issued,
              "exp": issued + timedelta(minutes=settings.access_token_minutes)}
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm="HS256")


def read_access_token(settings: Settings, token: str) -> tuple[UUID, UUID, UUID]:
    """Return (user, organization, session) from a signed, unexpired token."""
    try:
        claims = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"],
                            options={"require": ["sub", "org", "sid", "exp"]})
        return UUID(claims["sub"]), UUID(claims["org"]), UUID(claims["sid"])
    except (jwt.PyJWTError, ValueError, TypeError):
        raise unauthorized("Your session is invalid or has expired.") from None


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def account_type(organization: Organization) -> str:
    return "SELLER" if organization.business_type == "BAKERY" else "BUYER"


@dataclass(frozen=True)
class Identity:
    user: User
    organization: Organization
    membership: OrganizationMembership

    @property
    def account_type(self) -> str:
        return account_type(self.organization)

    def require_manager(self):
        if self.membership.role not in ("OWNER", "MANAGER"):
            raise HTTPException(403, "An owner or manager role is required.")
        return self.organization

    def require_account(self, expected: str):
        if self.account_type != expected:
            raise HTTPException(403, f"Only {expected.lower()} accounts can do this.")
        return self.organization
