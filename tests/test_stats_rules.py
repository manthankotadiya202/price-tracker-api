"""Unit tests for the pure stats and alert rules (no database)."""

from decimal import Decimal

import pytest

from app.services.stats import check_target, percent_change, round_cents


@pytest.mark.parametrize(
    ("value", "expected"),
    [(Decimal("1999.5"), 2000), (Decimal("2000.5"), 2001), (1999.49, 1999), (0, 0)],
)
def test_round_cents_rounds_half_up(value: Decimal | float, expected: int) -> None:
    # Python's round(2000.5) is 2000 (banker's rounding); prices should round half up.
    assert round_cents(value) == expected


def test_percent_change() -> None:
    assert percent_change(10000, 8500) == -15.0
    assert percent_change(3000, 4000) == 33.3
    assert percent_change(0, 100) is None


def test_check_target_triggers_at_or_below_target() -> None:
    assert check_target(4500, 5000).triggered is True
    assert check_target(5000, 5000).triggered is True
    above = check_target(5001, 5000)
    assert above.triggered is False
    assert above.savings_cents == 0
    assert above.percent_below_target == 0.0


def test_check_target_reports_savings() -> None:
    result = check_target(7500, 10000)
    assert result.savings_cents == 2500
    assert result.percent_below_target == 25.0
