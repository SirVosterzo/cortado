from cortado.tray.format import menu_time_text, icon_time_text, PRESETS
from cortado.common.duration import parse_duration


def test_menu_time_text_unlimited():
    assert menu_time_text(0, 1000) == "until I stop"


def test_menu_time_text_hours_and_minutes():
    assert menu_time_text(1000 + 3600 + 23 * 60, 1000) == "1h 23m left"
    assert menu_time_text(1000 + 2 * 3600, 1000) == "2h left"
    assert menu_time_text(1000 + 45 * 60, 1000) == "45m left"


def test_menu_time_text_sub_minute_and_past():
    assert menu_time_text(1000 + 30, 1000) == "<1m left"
    assert menu_time_text(900, 1000) == "<1m left"   # already past


def test_icon_time_text():
    assert icon_time_text(0, 1000) == "∞"                       # ∞
    assert icon_time_text(1000 + 45 * 60, 1000) == "45m"
    assert icon_time_text(1000 + 90 * 60, 1000) == "1h30m"      # hours + minutes
    assert icon_time_text(1000 + 65 * 60, 1000) == "1h5m"       # single-digit mins
    assert icon_time_text(1000 + 60 * 60, 1000) == "1h"         # exact hour, no 0m
    assert icon_time_text(1000 + 2 * 3600, 1000) == "2h"
    assert icon_time_text(1000 + 30, 1000) == "1m"             # sub-minute -> 1m
    assert icon_time_text(900, 1000) == "1m"                   # past -> 1m


def test_presets_parse_and_include_until_i_stop():
    # every non-empty preset must parse to a positive duration
    for _label, dur in PRESETS:
        if dur:
            assert parse_duration(dur) > 0
    # exactly one "until I stop" entry, represented by an empty duration string
    until = [label for label, dur in PRESETS if dur == ""]
    assert until == ["until I stop"]
