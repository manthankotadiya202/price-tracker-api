"""Loads a few demo items with 90 days of price history.

Usage: uv run python -m scripts.seed
"""

import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db import get_sessionmaker
from app.models import Item, PricePoint

DEMO_ITEMS = [
    # name, url, target (cents), starting price (cents)
    ("27-inch 4K monitor", "https://shop.example.com/monitor-27", 32999, 39999),
    ("Ergonomic office chair", "https://shop.example.com/chair", 29999, 34999),
    ("Mechanical keyboard", "https://shop.example.com/keyboard", 11999, 14999),
    ("Espresso machine", "https://shop.example.com/espresso", 44999, 59999),
]


def main() -> None:
    rng = random.Random(42)  # noqa: S311 - demo data, not security; fixed seed keeps it repeatable
    now = datetime.now(UTC)
    with get_sessionmaker()() as db:
        for name, url, target, start in DEMO_ITEMS:
            if db.scalar(select(Item).where(Item.name == name)):
                continue
            item = Item(name=name, url=url, target_price_cents=target)
            db.add(item)
            db.flush()
            price = start
            for day in range(90, -1, -3):
                price = max(int(price * rng.uniform(0.95, 1.04)), 100)
                db.add(
                    PricePoint(
                        item_id=item.id, price_cents=price, observed_at=now - timedelta(days=day)
                    )
                )
        db.commit()
        print(f"Seeded {db.query(Item).count()} items.")


if __name__ == "__main__":
    main()
