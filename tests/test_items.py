from fastapi.testclient import TestClient

from tests.factories import add_price, create_item


def test_create_item_returns_201_with_location(client: TestClient, auth: dict[str, str]) -> None:
    response = client.post(
        "/items",
        json={
            "name": "  Noise-cancelling headphones ",
            "url": "https://shop.example.com/headphones",
            "currency": "cad",
            "target_price_cents": 29999,
        },
        headers=auth,
    )
    assert response.status_code == 201
    body = response.json()
    assert response.headers["Location"] == f"/items/{body['id']}"
    assert body["name"] == "Noise-cancelling headphones"
    assert body["currency"] == "CAD"
    assert body["url"] == "https://shop.example.com/headphones"
    assert body["target_price_cents"] == 29999
    assert body["latest_price_cents"] is None


def test_create_item_validates_input(client: TestClient, auth: dict[str, str]) -> None:
    cases = [
        {"name": ""},
        {"name": "x" * 201},
        {"name": "Desk", "currency": "CA"},
        {"name": "Desk", "url": "not a url"},
        {"name": "Desk", "target_price_cents": 0},
        {"name": "Desk", "target_price_cents": 12.5},
        {"name": "Desk", "unknown_field": True},
    ]
    for payload in cases:
        response = client.post("/items", json=payload, headers=auth)
        assert response.status_code == 422, payload


def test_get_item_includes_latest_price(client: TestClient) -> None:
    item = create_item(client)
    add_price(client, item["id"], 50000, "2026-11-01T12:00:00Z")
    add_price(client, item["id"], 45000, "2026-12-01T12:00:00Z")
    add_price(client, item["id"], 47000, "2026-11-15T12:00:00Z")  # older, sent out of order

    body = client.get(f"/items/{item['id']}").json()
    assert body["latest_price_cents"] == 45000
    assert body["latest_observed_at"].startswith("2026-12-01T12:00:00")


def test_get_missing_item_returns_404(client: TestClient) -> None:
    response = client.get("/items/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Item 999999 not found."}


def test_list_items_paginates_and_searches(client: TestClient) -> None:
    for name in ["Bike helmet", "Air fryer", "Bike lights", "Coffee grinder"]:
        create_item(client, name=name)

    page = client.get("/items", params={"limit": 2, "offset": 0}).json()
    assert page["total"] == 4
    assert [item["name"] for item in page["items"]] == ["Air fryer", "Bike helmet"]

    second = client.get("/items", params={"limit": 2, "offset": 2}).json()
    assert [item["name"] for item in second["items"]] == ["Bike lights", "Coffee grinder"]

    search = client.get("/items", params={"q": "bike"}).json()
    assert search["total"] == 2


def test_list_items_rejects_bad_pagination(client: TestClient) -> None:
    assert client.get("/items", params={"limit": 0}).status_code == 422
    assert client.get("/items", params={"limit": 101}).status_code == 422
    assert client.get("/items", params={"offset": -1}).status_code == 422


def test_patch_updates_only_sent_fields(client: TestClient, auth: dict[str, str]) -> None:
    item = create_item(client, name="Kettle", target_price_cents=5000)

    response = client.patch(f"/items/{item['id']}", json={"target_price_cents": 4500}, headers=auth)
    assert response.status_code == 200
    assert response.json()["name"] == "Kettle"
    assert response.json()["target_price_cents"] == 4500

    cleared = client.patch(f"/items/{item['id']}", json={"target_price_cents": None}, headers=auth)
    assert cleared.json()["target_price_cents"] is None


def test_patch_rejects_null_name_and_missing_item(client: TestClient, auth: dict[str, str]) -> None:
    item = create_item(client)
    assert (
        client.patch(f"/items/{item['id']}", json={"name": None}, headers=auth).status_code == 422
    )
    assert client.patch("/items/999999", json={"name": "x"}, headers=auth).status_code == 404


def test_delete_removes_item_and_its_prices(client: TestClient, auth: dict[str, str]) -> None:
    item = create_item(client)
    add_price(client, item["id"], 1000, "2026-12-01T00:00:00Z")

    assert client.delete(f"/items/{item['id']}", headers=auth).status_code == 204
    assert client.get(f"/items/{item['id']}").status_code == 404
    assert client.delete(f"/items/{item['id']}", headers=auth).status_code == 404
