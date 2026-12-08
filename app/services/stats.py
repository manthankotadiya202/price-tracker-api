"""Price statistics and alert rules. Money stays in integer cents; only percentages are floats."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Item, PricePoint
from app.schemas import AlertRead, PriceStats


def round_cents(value: Decimal | float | int) -> int:
    """Rounds half up to whole cents (Python's round() uses banker's rounding)."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def percent_change(old: int, new: int) -> float | None:
    if old == 0:
        return None
    return round((new - old) / old * 100, 1)


@dataclass(frozen=True)
class AlertCheck:
    triggered: bool
    savings_cents: int
    percent_below_target: float


def check_target(latest_cents: int, target_cents: int) -> AlertCheck:
    """An alert fires when the latest price is at or below the target."""
    savings = target_cents - latest_cents
    return AlertCheck(
        triggered=latest_cents <= target_cents,
        savings_cents=max(savings, 0),
        percent_below_target=max(round(savings / target_cents * 100, 1), 0.0),
    )


def get_stats(db: Session, item: Item, *, days: int, now: datetime | None = None) -> PriceStats:
    since = (now or datetime.now(UTC)) - timedelta(days=days)
    in_window = (PricePoint.item_id == item.id, PricePoint.observed_at >= since)

    count, lowest, highest, average = db.execute(
        select(
            func.count(),
            func.min(PricePoint.price_cents),
            func.max(PricePoint.price_cents),
            func.avg(PricePoint.price_cents),
        ).where(*in_window)
    ).one()

    base = PricePoint.observed_at
    first = db.scalar(
        select(PricePoint.price_cents).where(*in_window).order_by(base, PricePoint.id)
    )
    latest = db.scalar(
        select(PricePoint.price_cents).where(*in_window).order_by(base.desc(), PricePoint.id.desc())
    )
    lowest_at = db.scalar(
        select(PricePoint.observed_at)
        .where(*in_window, PricePoint.price_cents == lowest)
        .order_by(base.desc())
    )

    below_target = None
    if latest is not None and item.target_price_cents is not None:
        below_target = check_target(latest, item.target_price_cents).triggered

    return PriceStats(
        item_id=item.id,
        currency=item.currency,
        days=days,
        count=count,
        latest_price_cents=latest,
        lowest_price_cents=lowest,
        lowest_observed_at=lowest_at,
        highest_price_cents=highest,
        average_price_cents=round_cents(average) if average is not None else None,
        change_cents=(latest - first) if latest is not None and first is not None else None,
        change_percent=percent_change(first, latest)
        if latest is not None and first is not None
        else None,
        target_price_cents=item.target_price_cents,
        below_target=below_target,
    )


def list_alerts(db: Session) -> list[AlertRead]:
    """Items whose most recent price is at or below their target, biggest discount first."""
    ranked = select(
        PricePoint.item_id,
        PricePoint.price_cents,
        PricePoint.observed_at,
        func.row_number()
        .over(partition_by=PricePoint.item_id, order_by=PricePoint.observed_at.desc())
        .label("rank"),
    ).subquery()
    rows = db.execute(
        select(Item, ranked.c.price_cents, ranked.c.observed_at)
        .join(ranked, (ranked.c.item_id == Item.id) & (ranked.c.rank == 1))
        .where(Item.target_price_cents.is_not(None))
        .where(ranked.c.price_cents <= Item.target_price_cents)
    ).all()

    alerts = []
    for item, latest_cents, observed_at in rows:
        target = item.target_price_cents
        if target is None:  # pragma: no cover - excluded by the WHERE clause
            continue
        check = check_target(latest_cents, target)
        alerts.append(
            AlertRead(
                item_id=item.id,
                name=item.name,
                url=item.url,
                currency=item.currency,
                target_price_cents=target,
                latest_price_cents=latest_cents,
                latest_observed_at=observed_at,
                savings_cents=check.savings_cents,
                percent_below_target=check.percent_below_target,
            )
        )
    return sorted(alerts, key=lambda alert: (-alert.percent_below_target, alert.name))
