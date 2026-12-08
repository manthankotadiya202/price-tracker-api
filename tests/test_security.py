from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings, get_settings
from tests.conftest import TEST_DATABASE_URL


def test_writes_require_a_valid_api_key(client: TestClient) -> None:
    missing = client.post("/items", json={"name": "Desk"})
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "API-Key"

    wrong = client.post("/items", json={"name": "Desk"}, headers={"X-API-Key": "nope"})
    assert wrong.status_code == 401

    assert client.delete("/items/1").status_code == 401
    assert client.patch("/items/1", json={"name": "x"}).status_code == 401
    assert client.post("/items/1/prices", json={"price_cents": 1}).status_code == 401


def test_reads_are_public(client: TestClient) -> None:
    assert client.get("/items").status_code == 200


def test_writes_are_disabled_without_a_configured_key(client: TestClient) -> None:
    client.app.dependency_overrides[get_settings] = lambda: Settings(  # type: ignore[attr-defined]
        database_url=TEST_DATABASE_URL, api_key=SecretStr("")
    )
    response = client.post("/items", json={"name": "Desk"}, headers={"X-API-Key": ""})
    assert response.status_code == 503
