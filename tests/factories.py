"""Small helpers for creating test data through the API."""

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import TEST_API_KEY

AUTH = {"X-API-Key": TEST_API_KEY}


def create_item(client: TestClient, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"name": "Standing desk", "currency": "CAD", **overrides}
    response = client.post("/items", json=payload, headers=AUTH)
    assert response.status_code == 201, response.text
    data: dict[str, Any] = response.json()
    return data


def add_price(client: TestClient, item_id: int, price_cents: int, observed_at: str) -> None:
    response = client.post(
        f"/items/{item_id}/prices",
        json={"price_cents": price_cents, "observed_at": observed_at},
        headers=AUTH,
    )
    assert response.status_code == 201, response.text
