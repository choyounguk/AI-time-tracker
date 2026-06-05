from desktop.gui.format_duration import format_duration


def test_zero():
    assert format_duration(0) == "0m 00s"


def test_seconds_only():
    assert format_duration(45) == "0m 45s"


def test_minutes_and_seconds():
    assert format_duration(12 * 60 + 3) == "12m 03s"


def test_just_under_one_hour():
    assert format_duration(59 * 60 + 59) == "59m 59s"


def test_exactly_one_hour_shows_seconds():
    assert format_duration(3600) == "1h 00m 00s"


def test_hours_minutes_and_seconds():
    assert format_duration(2 * 3600 + 5 * 60 + 30) == "2h 05m 30s"
