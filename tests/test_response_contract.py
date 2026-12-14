from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api.dependencies import get_db, get_identity
from app.services.ai import DeterministicMockProvider, get_provider
from test_ai import LOT
from test_marketplace import BUYER, SELLER, lot_payload, offer_payload


def test_success_and_legacy_contract(client):
    assert client.get("/api/v2/ping").json() == {
        "message": "Request completed.", "code": "OK",
        "data": {"message": "SurplusLink API v1 is running"}, "error": None,
    }
    assert client.get("/api/v1/ping").json() == {"message": "SurplusLink API v1 is running"}


def test_all_operations_have_typed_envelopes(client):
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    legacy = {path.removeprefix("/api/v1"): operations for path, operations in paths.items() if path.startswith("/api/v1/")}
    current = {path.removeprefix("/api/v2"): operations for path, operations in paths.items() if path.startswith("/api/v2/")}
    assert current.keys() == legacy.keys()
    for path, operations in current.items():
        assert operations.keys() == legacy[path].keys()
        for operation in operations.values():
            success = operation["responses"].get("201", operation["responses"].get("200"))
            ref = success["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
            dto = schema["components"]["schemas"][ref]
            assert set(dto["properties"]) == {"message", "code", "data", "error"}
            assert operation["responses"]["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/FailureResponse")


def test_validation_and_missing_route_use_envelope(app, client):
    app.dependency_overrides[get_identity] = lambda: object()
    response = client.post("/api/v2/ai/parse-lot", json={"description": "", "secret": "private-value"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == body["error"]["code"] == "VALIDATION_ERROR"
    assert body["data"] is None and body["error"]["details"]
    assert "private-value" not in response.text
    response = client.get("/api/v2/nonexistent")
    assert response.status_code == 404 and response.json()["data"] is None


@pytest.mark.parametrize("setting,value", [("app_env", "production"), ("demo_mode", False)])
def test_v2_preserves_demo_access_gate(app, client, setting, value):
    setattr(app.state.settings, setting, value)
    assert client.get("/api/v2/lots").status_code == 403
    response = client.post("/api/v2/ai/parse-lot", json={"description": LOT})
    assert response.status_code == 403
    assert response.json()["code"] == "HTTP_403"


@pytest.mark.parametrize("exception,status,code", [
    (OperationalError("SQL secret", {}, Exception("private-value")), 503, "DATABASE_UNAVAILABLE"),
    (IntegrityError("SQL secret", {}, Exception("private-value")), 409, "DATABASE_CONFLICT"),
    (RuntimeError("private-value"), 500, "INTERNAL_SERVER_ERROR"),
])
def test_database_errors_are_safe(app, client, exception, status, code):
    session = MagicMock()
    session.scalars.side_effect = exception
    app.dependency_overrides[get_db] = lambda: session
    response = client.get("/api/v2/organizations")
    assert response.status_code == status
    assert response.json()["code"] == code
    assert response.json()["error"]["code"] == code
    assert "private-value" not in response.text and "SQL secret" not in response.text


def test_ai_envelope_preserves_review_contract(app, client):
    app.dependency_overrides[get_identity] = lambda: object()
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
