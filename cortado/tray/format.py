"""Pure remaining-time formatting helpers for the tray (no Qt imports)."""
from __future__ import annotations


def menu_time_text(ends_at: int, now: int) -> str:
    """Human 'time left' string for the menu status line."""
    if ends_at == 0:
        return "until I stop"
    secs = max(0, ends_at - now)
    if secs < 60:
        return "<1m left"
    total_min = secs // 60
    h, m = divmod(total_min, 60)
    if h and m:
        return f"{h}h {m}m left"
    if h:
        return f"{h}h left"
    return f"{m}m left"


def icon_time_text(ends_at: int, now: int) -> str:
    """Compact remaining time for the tray icon: '45m' / '1h30m' / '2h' / '∞'."""
    if ends_at == 0:
        return "∞"
    secs = max(0, ends_at - now)
    h, m = divmod(secs // 60, 60)
    if h and m:
        return f"{h}h{m}m"
    if h:
        return f"{h}h"
    if m:
        return f"{m}m"
    return "1m"


# Quick-pick durations for the tray "Start for" submenu.
# Each entry is (menu label, duration string for parse_duration; "" = until I stop).
PRESETS = [
    ("15 min", "15m"),
    ("30 min", "30m"),
    ("45 min", "45m"),
    ("1 hour", "1h"),
    ("2 hours", "2h"),
    ("3 hours", "3h"),
    ("4 hours", "4h"),
    ("8 hours", "8h"),
    ("until I stop", ""),
]
