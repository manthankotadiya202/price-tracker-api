from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.factories import add_price, create_item


def _days_ago(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).isoformat()


def test_stats_over_window(client: TestClient) -> None:
    item = create_item(client, target_price_cents=9000)
    add_price(client, item["id"], 15000, _days_ago(60))  # outside the 30-day window
    add_price(client, item["id"], 10000, _days_ago(20))
    add_price(client, item["id"], 8000, _days_ago(10))
    add_price(client, item["id"], 9001, _days_ago(1))

    stats = client.get(f"/items/{item['id']}/stats", params={"days": 30}).json()
    assert stats["count"] == 3
    assert stats["lowest_price_cents"] == 8000
    assert stats["highest_price_cents"] == 10000
    assert stats["average_price_cents"] == 9000  # 27001 / 3 = 9000.33 -> 9000
    assert stats["latest_price_cents"] == 9001
    assert stats["change_cents"] == -999
    assert stats["change_percent"] == -10.0
    assert stats["below_target"] is False

    wider = client.get(f"/items/{item['id']}/stats", params={"days": 90}).json()
    assert wider["count"] == 4
    assert wider["highest_price_cents"] == 15000


def test_stats_with_no_prices(client: TestClient) -> None:
    item = create_item(client)
    stats = client.get(f"/items/{item['id']}/stats").json()
    assert stats["count"] == 0
    assert stats["latest_price_cents"] is None
    assert stats["average_price_cents"] is None
    assert stats["change_percent"] is None
    assert stats["below_target"] is None


def test_stats_validation_and_404(client: TestClient) -> None:
    item = create_item(client)
    assert client.get(f"/items/{item['id']}/stats", params={"days": 0}).status_code == 422
    assert client.get(f"/items/{item['id']}/stats", params={"days": 366}).status_code == 422
    assert client.get("/items/999999/stats").status_code == 404


def test_alerts_list_items_at_or_below_target(client: TestClient) -> None:
    deal = create_item(client, name="Monitor", target_price_cents=20000)
    add_price(client, deal["id"], 25000, _days_ago(5))
    add_price(client, deal["id"], 18000, _days_ago(1))  # latest: 10% below target

    big_deal = create_item(client, name="Chair", target_price_cents=40000)
    add_price(client, big_deal["id"], 30000, _days_ago(2))  # 25% below target

    exactly = create_item(client, name="Lamp", target_price_cents=5000)
    add_price(client, exactly["id"], 5000, _days_ago(1))

    went_back_up = create_item(client, name="Desk", target_price_cents=30000)
    add_price(client, went_back_up["id"], 29000, _days_ago(5))
    add_price(client, went_back_up["id"], 35000, _days_ago(1))  # latest is above target

    no_target = create_item(client, name="Mouse")
    add_price(client, no_target["id"], 100, _days_ago(1))

    alerts = client.get("/alerts").json()
    assert [alert["name"] for alert in alerts] == ["Chair", "Monitor", "Lamp"]
    assert alerts[0]["savings_cents"] == 10000
    assert alerts[0]["percent_below_target"] == 25.0
    assert alerts[2]["savings_cents"] == 0
