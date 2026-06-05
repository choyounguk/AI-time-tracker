from datetime import date

from desktop.stats import percentage, period_range


def test_today_is_single_day():
    today = date(2026, 5, 27)  # Wednesday
    assert period_range("today", today) == ("2026-05-27", "2026-05-27")


def test_week_starts_monday():
    today = date(2026, 5, 27)  # Wednesday
    # Monday of that week is 2026-05-25
    assert period_range("week", today) == ("2026-05-25", "2026-05-27")


def test_week_on_monday_starts_same_day():
    today = date(2026, 5, 25)  # Monday
    assert period_range("week", today) == ("2026-05-25", "2026-05-25")


def test_month_starts_first():
    today = date(2026, 5, 27)
    assert period_range("month", today) == ("2026-05-01", "2026-05-27")


def test_all_is_unbounded():
    today = date(2026, 5, 27)
    assert period_range("all", today) == (None, None)


def test_percentage_basic():
    assert percentage(25, 100) == 25


def test_percentage_rounds_to_nearest_int():
    assert percentage(1, 3) == 33


def test_percentage_zero_total_is_zero():
    assert percentage(0, 0) == 0


def test_percentage_part_zero():
    assert percentage(0, 100) == 0
