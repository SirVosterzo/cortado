from datetime import datetime
import pytest
from cortado.common.duration import parse_duration


def test_relative_minutes_hours_seconds():
    assert parse_duration("90m") == 5400
    assert parse_duration("2h") == 7200
    assert parse_duration("2h30m") == 9000
    assert parse_duration("45s") == 45
    assert parse_duration("1h15m30s") == 4530


def test_absolute_time_returns_seconds_until_next_occurrence():
    now = datetime(2026, 5, 25, 17, 0, 0)
    assert parse_duration("18:00", now=now) == 3600
    # already passed today -> next day
    assert parse_duration("16:30", now=now) == (23 * 3600 + 30 * 60)


@pytest.mark.parametrize("bad", ["", "120", "abc", "25:00", "12:99", "0m"])
def test_invalid_durations_raise(bad):
    with pytest.raises(ValueError):
        parse_duration(bad)
