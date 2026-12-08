from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.factories import add_price, create_item


def test_add_price_defaults_observed_at_to_now(client: TestClient, auth: dict[str, str]) -> None:
    item = create_item(client)
    before = datetime.now(UTC)
    response = client.post(f"/items/{item['id']}/prices", json={"price_cents": 1999}, headers=auth)
    assert response.status_code == 201
    observed = datetime.fromisoformat(response.json()["observed_at"])
    assert before - timedelta(seconds=5) <= observed <= datetime.now(UTC) + timedelta(seconds=5)


def test_add_price_validates_amount_and_time(client: TestClient, auth: dict[str, str]) -> None:
    item = create_item(client)
    url = f"/items/{item['id']}/prices"
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    cases = [
        {"price_cents": 0},
        {"price_cents": -5},
        {"price_cents": 19.99},
        {"price_cents": 1_000_000_001},
        {"price_cents": 100, "observed_at": "2026-12-01T10:00:00"},  # no timezone
        {"price_cents": 100, "observed_at": future},
    ]
    for payload in cases:
        assert client.post(url, json=payload, headers=auth).status_code == 422, payload


def test_add_price_to_missing_item_returns_404(client: TestClient, auth: dict[str, str]) -> None:
    response = client.post("/items/999999/prices", json={"price_cents": 100}, headers=auth)
    assert response.status_code == 404


def test_list_prices_newest_first_with_since_and_limit(client: TestClient) -> None:
    item = create_item(client)
    for day, price in [(1, 1000), (5, 900), (10, 950)]:
        add_price(client, item["id"], price, f"2026-11-{day:02d}T08:00:00Z")

    prices = client.get(f"/items/{item['id']}/prices").json()
    assert [p["price_cents"] for p in prices] == [950, 900, 1000]

    recent = client.get(
        f"/items/{item['id']}/prices", params={"since": "2026-11-05T00:00:00Z"}
    ).json()
    assert [p["price_cents"] for p in recent] == [950, 900]

    limited = client.get(f"/items/{item['id']}/prices", params={"limit": 1}).json()
    assert len(limited) == 1


def test_list_prices_for_missing_item_returns_404(client: TestClient) -> None:
    assert client.get("/items/999999/prices").status_code == 404
