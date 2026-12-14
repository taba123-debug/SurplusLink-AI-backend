import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from auth_helpers import SECRET

PAGES = ["/docs", "/redoc", "/openapi.json"]


def client_for(**values):
    settings = dict(postgres_password="test-password", jwt_secret=SECRET, docs_username=None, docs_password=None) | values
    return TestClient(create_app(Settings(_env_file=None, **settings)))


@pytest.mark.parametrize("path", PAGES)
def test_docs_need_the_configured_login(path):
    client = client_for(docs_username="admin", docs_password="a-docs-password")
    refused = client.get(path)
    assert refused.status_code == 401 and refused.headers["www-authenticate"] == "Basic"
    assert client.get(path, auth=("admin", "wrong")).status_code == 401
    assert client.get(path, auth=("someone", "a-docs-password")).status_code == 401
    assert client.get(path, auth=("admin", "a-docs-password")).status_code == 200


@pytest.mark.parametrize("path", PAGES)
def test_docs_without_a_login_are_local_only(path):
    assert client_for(app_env="development").get(path).status_code == 200
    assert client_for(app_env="production").get(path).status_code == 404
