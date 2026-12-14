from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api.dependencies import get_db, get_org
from auth_helpers import fake_ai_access
from app.services.ai import DeterministicMockProvider, get_provider
from test_ai import LOT
from test_marketplace import BUYER, SELLER, lot_payload, offer_payload


def test_success_and_legacy_contract(client):
    assert client.get("/api/v2/ping").json() == {
        "message": "Request completed.", "code": "OK",
        "data": {"message": "SurplusLink API v1 is running"}, "error": None,
    }
    assert client.get("/api/v1/ping").json() == {"message": "SurplusLink API v1 is running"}


def test_documented_operations_are_typed_v2_envelopes(market_client):
    client = market_client
    schema = client.get("/openapi.json").json()
    paths = {path: operations for path, operations in schema["paths"].items() if path.startswith("/api/")}
    assert paths and all(path.startswith("/api/v2/") for path in paths)
    for path, operations in paths.items():
        for method, operation in operations.items():
            success = operation["responses"].get("201", operation["responses"].get("200"))
            ref = success["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
            assert set(schema["components"]["schemas"][ref]["properties"]) == {"message", "code", "data", "error"}
            for status in ("401", "403", "422", "429"):
                assert operation["responses"][status]["content"]["application/json"]["schema"]["$ref"].endswith("/FailureResponse")
            # The hidden v1 route still exists and applies the same access rules.
            url = path.replace("{id}", "00000000-0000-0000-0000-000000000000")
            body = {} if method in ("post", "patch") else None
            if operation.get("security"):
                assert client.request(method.upper(), url.replace("/v2/", "/v1/"), json=body).status_code == 401
                assert client.request(method.upper(), url, json=body).status_code == 401


def test_validation_and_missing_route_use_envelope(app, client):
    fake_ai_access(app)
    response = client.post("/api/v2/ai/parse-lot", json={"description": "", "secret": "private-value"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == body["error"]["code"] == "VALIDATION_ERROR"
    assert body["data"] is None and body["error"]["details"]
    assert "private-value" not in response.text
    response = client.get("/api/v2/nonexistent")
    assert response.status_code == 404 and response.json()["data"] is None


def test_v2_requires_login(client):
    response = client.post("/api/v2/ai/parse-lot", json={"description": LOT})
    assert response.status_code == 401
    assert response.json()["code"] == "HTTP_401" and response.json()["data"] is None


@pytest.mark.parametrize("exception,status,code", [
    (OperationalError("SQL secret", {}, Exception("private-value")), 503, "DATABASE_UNAVAILABLE"),
    (IntegrityError("SQL secret", {}, Exception("private-value")), 409, "DATABASE_CONFLICT"),
    (RuntimeError("private-value"), 500, "INTERNAL_SERVER_ERROR"),
])
def test_database_errors_are_safe(app, client, exception, status, code):
    session = MagicMock()
    session.scalars.side_effect = exception
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_org] = lambda: object()
    response = client.get("/api/v2/organizations")
    assert response.status_code == status
    assert response.json()["code"] == code
    assert response.json()["error"]["code"] == code
    assert "private-value" not in response.text and "SQL secret" not in response.text


def test_ai_envelope_preserves_review_contract(app, client):
    fake_ai_access(app)
    app.dependency_overrides[get_provider] = lambda: DeterministicMockProvider()
    response = client.post("/api/v2/ai/parse-lot", json={"description": LOT})
    assert response.status_code == 200
    body = response.json()
    assert body["error"] is None
    result = body["data"]
    assert result["persisted"] is False and result["needs_review"] is True
    assert result["mode"] == "mock" and result["data"]["quantity_total"] == 200


def test_v2_deal_lifecycle(market_client):
    client = market_client

    def post(path, headers, payload=None, status=200):
        response = client.post("/api/v2" + path, headers=headers, json=payload)
        assert response.status_code == status, response.text
        body = response.json()
        assert body["error"] is None
        assert body["code"] == ("CREATED" if status == 201 else "OK")
        return body["data"]

    lot = post("/lots", SELLER, lot_payload(), 201)
    assert "min_unit_price_minor" not in lot and "pickup_address" not in lot
    offer = post(f"/lots/{lot['id']}/offers", BUYER, offer_payload(), 201)
    deal = post(f"/offers/{offer['id']}/respond", SELLER, {"action": "ACCEPT"})["deal"]
    checkout = post(f"/deals/{deal['id']}/checkout", BUYER)
    repeated = post(f"/deals/{deal['id']}/checkout", BUYER)
    assert checkout["payment"]["id"] == repeated["payment"]["id"]
    post(f"/payments/mock/{checkout['payment']['id']}/succeed", BUYER)
    completed = post(f"/deals/{deal['id']}/complete", SELLER)
    assert completed["status"] == "COMPLETED"
    own = client.get("/api/v2/lots/mine", headers=SELLER).json()["data"]
    final = next(item for item in own if item["id"] == lot["id"])
    assert final["quantity_reserved"] == 0 and final["quantity_sold"] == 150
