from cortado.tray.format import menu_time_text, icon_time_text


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
    assert icon_time_text(0, 1000) == "∞"                  # ∞
    assert icon_time_text(1000 + 45 * 60, 1000) == "45m"
    assert icon_time_text(1000 + 90 * 60, 1000) == "1h"        # floors to hours
    assert icon_time_text(1000 + 2 * 3600, 1000) == "2h"
    assert icon_time_text(1000 + 30, 1000) == "1m"             # sub-minute -> 1m
    assert icon_time_text(900, 1000) == "1m"                   # past -> 1m
