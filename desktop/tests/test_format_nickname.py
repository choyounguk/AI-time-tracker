from desktop.gui.format_nickname import format_nickname


def test_short_name_unchanged():
    assert format_nickname("Daniel") == "Daniel"


def test_exactly_15_chars_unchanged():
    assert format_nickname("a" * 15) == "a" * 15


def test_16_chars_truncated_to_14_plus_ellipsis():
    name = "a" * 16
    assert format_nickname(name) == "a" * 14 + "…"


def test_korean_truncate():
    name = "초영국초영국초영국초영국초영국"  # 15 chars
    assert format_nickname(name) == name


def test_korean_truncate_over():
    name = "가" * 20
    result = format_nickname(name)
    assert result == "가" * 14 + "…"
    assert len(result) == 15


def test_empty_string_unchanged():
    assert format_nickname("") == ""
