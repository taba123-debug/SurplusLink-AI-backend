"""Logged-in headers for the seeded demo businesses."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.core.config import Settings
from app.core.security import create_access_token
from app.models import RefreshToken
from app.seed import demo_id

SECRET = "test-only-signing-secret-of-32-chars-or-more"


def token_settings() -> Settings:
    return Settings(_env_file=None, postgres_password="test-password", jwt_secret=SECRET)


def headers(index: int) -> dict:
    token = create_access_token(token_settings(), demo_id(f"user-{index}"), demo_id(f"org-{index}"), demo_id(f"test-session-{index}"))
    return {"Authorization": f"Bearer {token}"}


def add_sessions(session) -> None:
    """The API requires a live session behind every access token."""
    for index in (0, 1, 2, 4):
        session.add(RefreshToken(user_id=demo_id(f"user-{index}"), organization_id=demo_id(f"org-{index}"),
            session_id=demo_id(f"test-session-{index}"), token_hash=f"test-hash-{index}",
            expires_at=datetime.now(timezone.utc) + timedelta(days=1)))


def fake_ai_access(app) -> None:
    """Skip login and quota for tests that exercise extraction alone."""
    from app.api.dependencies import get_seller_manager, get_buyer_manager
    from app.api.v1.ai import get_ai_quota
    app.dependency_overrides[get_seller_manager] = lambda: SimpleNamespace()
    app.dependency_overrides[get_buyer_manager] = lambda: SimpleNamespace()
    app.dependency_overrides[get_ai_quota] = lambda: (lambda: None)
