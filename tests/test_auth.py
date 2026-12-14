from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from sqlalchemy import func, select

from app.models import Deal, RefreshToken, SurplusLot, User
from app.seed import demo_id
from app.services.marketplace import now
from auth_helpers import headers
from test_ai import LOT
from test_marketplace import BUYER, SELLER, lot_payload, make_deal

PASSWORD = "a-long-test-password"


def sign_up(client, account_type="SELLER", **changes):
    body = dict(full_name="Test Person", email=f"{uuid4().hex[:12]}@example.com", password=PASSWORD,
                account_type=account_type, organization_name="Test Business", city="Lahore", area="Gulberg",
                address="Test address", phone="03001234567") | changes
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 201, response.text
    return body, response.json()


def bearer(tokens):
    return {"Authorization": "Bearer " + tokens["access_token"]}


def login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_returns_role_and_both_tokens(market_client, db):
    body, tokens = sign_up(market_client)
    assert tokens["account_type"] == "SELLER" and tokens["role"] == "OWNER"
    assert tokens["access_token"] and tokens["refresh_token"] and tokens["expires_in"] == 900
    assert "password" not in str(tokens)
    stored = db.scalar(select(User).where(User.email == body["email"]))
    assert stored.password_hash.startswith("$argon2")
    assert db.scalar(select(RefreshToken.id).where(RefreshToken.token_hash == tokens["refresh_token"])) is None
    me = market_client.get("/api/v1/auth/me", headers=bearer(tokens)).json()
    assert me["organization"]["name"] == "Test Business" and me["organization"]["city"] == "lahore"


def test_duplicate_email_and_bad_passwords(market_client):
    body, _ = sign_up(market_client)
    again = market_client.post("/api/v1/auth/register", json=body | {"email": body["email"].upper()})
    assert again.status_code == 409
    wrong = login(market_client, body["email"], "wrong-password-value")
    unknown = login(market_client, "nobody@example.com", "wrong-password-value")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert login(market_client, body["email"].upper()).status_code == 200
    assert market_client.post("/api/v1/auth/register", json=body | {"email": "new@example.com", "password": "short"}).status_code == 422


def test_ten_failures_lock_the_account(market_client):
    body, _ = sign_up(market_client)
    for _ in range(10):
        assert login(market_client, body["email"], "wrong-password-value").status_code == 401
    assert login(market_client, body["email"]).status_code == 429


def test_demo_users_have_no_password(market_client):
    assert login(market_client, "user1@example.invalid", "anything-at-all").status_code == 401


def test_refresh_rotates_and_reuse_ends_the_session(market_client):
    _, first = sign_up(market_client)
    second = market_client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200, second.text
    second = second.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert market_client.get("/api/v1/auth/me", headers=bearer(second)).status_code == 200
    assert market_client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}).status_code == 401
    assert market_client.post("/api/v1/auth/refresh", json={"refresh_token": second["refresh_token"]}).status_code == 401
    assert market_client.get("/api/v1/auth/me", headers=bearer(second)).status_code == 401


def test_logout_works_immediately(market_client):
    _, tokens = sign_up(market_client)
    assert market_client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}).status_code == 200
    assert market_client.get("/api/v1/auth/me", headers=bearer(tokens)).status_code == 401
    assert market_client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_bad_access_tokens_are_rejected(market_client):
    _, tokens = sign_up(market_client)
    claims = jwt.decode(tokens["access_token"], options={"verify_signature": False})
    forged = jwt.encode(claims, "another-secret-that-is-long-enough-to-use", algorithm="HS256")
    expired = jwt.encode(claims | {"exp": claims["iat"] - 1}, "test-only-signing-secret-of-32-chars-or-more", algorithm="HS256")
    for token in ("nonsense", forged, expired, tokens["refresh_token"]):
        assert market_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + token}).status_code == 401
    old = {"X-Demo-Org-ID": str(demo_id("org-0")), "X-Demo-User-ID": str(demo_id("user-0"))}
    assert market_client.get("/api/v1/lots/mine", headers=old).status_code == 401


def test_disabled_user_is_blocked_at_once(market_client, db):
    db.get(User, demo_id("user-0")).is_active = False
    db.flush()
    assert market_client.get("/api/v1/lots/mine", headers=SELLER).status_code == 403


@pytest.mark.parametrize("who,method,path", [
    (BUYER, "post", "/lots"), (BUYER, "get", "/lots/mine"), (BUYER, "post", "/ai/parse-lot"),
    (SELLER, "post", "/requirements"), (SELLER, "post", "/ai/parse-requirement"),
])
def test_wrong_side_is_refused(market_client, who, method, path):
    body = {"description": LOT} if path.startswith("/ai") else lot_payload() if path == "/lots" else dict(
        title="Need", original_description="Need packs", category="biscuits", required_quantity=10, unit="pack",
        max_total_budget_minor=100000, city="lahore")
    kwargs = {"json": body} if method == "post" else {}
    assert getattr(market_client, method)("/api/v1" + path, headers=who, **kwargs).status_code == 403


def test_businesses_cannot_read_each_other(market_client):
    _, offer, deal = make_deal(market_client)
    for account_type in ("SELLER", "BUYER"):
        _, tokens = sign_up(market_client, account_type)
        outsider = bearer(tokens)
        for path in (f"/offers/{offer['id']}", f"/deals/{deal['id']}", f"/deals/{deal['id']}/pickup-details", f"/deals/{deal['id']}/payment"):
            assert market_client.get("/api/v1" + path, headers=outsider).status_code == 403, path
        assert market_client.post(f"/api/v1/deals/{deal['id']}/cancel", headers=outsider).status_code == 403
        assert market_client.get("/api/v1/deals", headers=outsider).json() == []
    _, other_buyer = sign_up(market_client, "BUYER")
    assert market_client.get("/api/v1/requirements", headers=bearer(other_buyer)).json() == []
    assert market_client.get(f"/api/v1/requirements/{demo_id('requirement-0')}", headers=bearer(other_buyer)).status_code == 403


def test_business_names_are_returned(market_client):
    lot, offer, deal = make_deal(market_client)
    assert lot["seller_name"] == "Gulberg Packaged Foods (fictional demo)"
    assert offer["buyer_name"] == "Johar Town Mini Mart (fictional demo)" and offer["seller_name"] == lot["seller_name"]
    assert deal["buyer_name"] == offer["buyer_name"] and deal["seller_name"] == lot["seller_name"]


def test_overdue_unpaid_deal_releases_stock(app, market_client, db, monkeypatch):
    lot, _, deal = make_deal(market_client)
    app.state.settings.app_env = "production"
    # Deal timestamps are immutable in the database, so shorten the window instead.
    monkeypatch.setattr("app.services.deal_service.PAYMENT_WINDOW", timedelta(0))
    assert market_client.get("/api/v1/lots").status_code == 200
    stored = db.get(SurplusLot, lot["id"])
    db.refresh(stored)
    assert stored.quantity_reserved == 0 and db.get(Deal, deal["id"]).status == "CANCELLED"


def test_demo_login_renews_expired_samples(market_client, db):
    for i in range(3):
        db.get(SurplusLot, demo_id(f"lot-{i}")).pickup_deadline = now() - timedelta(days=1)
    db.flush()
    response = market_client.post("/api/v1/auth/demo", json={"account_type": "BUYER"})
    assert response.status_code == 200 and response.json()["account_type"] == "BUYER"
    assert len(market_client.get("/api/v1/lots").json()) >= 3
    count = db.scalar(select(func.count()).select_from(SurplusLot))
    assert market_client.post("/api/v1/auth/demo", json={"account_type": "SELLER"}).status_code == 200
    assert db.scalar(select(func.count()).select_from(SurplusLot)) == count


def test_demo_login_can_be_turned_off(app, market_client):
    app.state.settings.demo_mode = False
    assert market_client.post("/api/v1/auth/demo", json={"account_type": "BUYER"}).status_code == 403


def test_daily_ai_limit(app, market_client):
    from app.services.ai import DeterministicMockProvider, get_provider
    app.dependency_overrides[get_provider] = lambda: DeterministicMockProvider()
    app.state.settings.ai_daily_limit_user = 2
    _, tokens = sign_up(market_client)
    call = lambda: market_client.post("/api/v1/ai/parse-lot", json={"description": LOT}, headers=bearer(tokens))
    assert [call().status_code for _ in range(3)] == [200, 200, 429]
    assert "manually" in call().json()["error"]["message"]
