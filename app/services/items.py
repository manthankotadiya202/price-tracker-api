"""Database operations for items and prices. Routes stay thin; logic lives here."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models import Item, PricePoint
from app.schemas import ItemCreate, ItemRead, ItemUpdate, PriceCreate


def _latest_prices() -> Any:
    """Subquery with each item's most recent price (one row per item)."""
    ranked = select(
        PricePoint.item_id,
        PricePoint.price_cents,
        PricePoint.observed_at,
        func.row_number()
        .over(partition_by=PricePoint.item_id, order_by=PricePoint.observed_at.desc())
        .label("rank"),
    ).subquery()
    return select(ranked).where(ranked.c.rank == 1).subquery()


def _items_with_latest() -> Select[Any]:
    latest = _latest_prices()
    return select(Item, latest.c.price_cents, latest.c.observed_at).outerjoin(
        latest, latest.c.item_id == Item.id
    )


def _to_read(row: Any) -> ItemRead:
    item, price_cents, observed_at = row
    result = ItemRead.model_validate(item)
    result.latest_price_cents = price_cents
    result.latest_observed_at = observed_at
    return result


def list_items(
    db: Session, *, limit: int, offset: int, query: str | None = None
) -> tuple[list[ItemRead], int]:
    filters = []
    if query:
        pattern = f"%{query}%"
        filters.append(or_(Item.name.ilike(pattern), Item.url.ilike(pattern)))

    total = db.scalar(select(func.count()).select_from(Item).where(*filters)) or 0
    rows = db.execute(
        _items_with_latest()
        .where(*filters)
        .order_by(Item.name, Item.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_read(row) for row in rows], total


def get_item(db: Session, item_id: int) -> ItemRead | None:
    row = db.execute(_items_with_latest().where(Item.id == item_id)).first()
    return _to_read(row) if row else None


def create_item(db: Session, data: ItemCreate) -> ItemRead:
    item = Item(**data.model_dump())
    db.add(item)
    db.commit()
    result = get_item(db, item.id)
    if result is None:  # pragma: no cover - the row was just committed
        raise RuntimeError("Created item could not be read back")
    return result


def update_item(db: Session, item_id: int, data: ItemUpdate) -> ItemRead | None:
    item = db.get(Item, item_id)
    if item is None:
        return None
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    return get_item(db, item_id)


def delete_item(db: Session, item_id: int) -> bool:
    item = db.get(Item, item_id)
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


def add_price(db: Session, item_id: int, data: PriceCreate) -> PricePoint | None:
    if db.get(Item, item_id) is None:
        return None
    point = PricePoint(
        item_id=item_id,
        price_cents=data.price_cents,
        observed_at=data.observed_at or datetime.now(UTC),
    )
    db.add(point)
    db.commit()
    return point


def list_prices(
    db: Session, item_id: int, *, limit: int, since: datetime | None = None
) -> list[PricePoint]:
    statement = select(PricePoint).where(PricePoint.item_id == item_id)
    if since is not None:
        statement = statement.where(PricePoint.observed_at >= since)
    statement = statement.order_by(PricePoint.observed_at.desc(), PricePoint.id.desc()).limit(limit)
    return list(db.scalars(statement))
