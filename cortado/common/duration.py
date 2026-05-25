"""Parse human duration strings into whole seconds."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

_REL_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$")
_ABS_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def parse_duration(text: str, now: datetime | None = None) -> int:
    """Return whole seconds for a duration string.

    Relative: '90m', '2h', '2h30m', '45s', '1h15m30s'.
    Absolute: '18:00' -> seconds until the next occurrence of that clock time.
    Raises ValueError on anything else or non-positive durations.
    """
    text = text.strip().lower()
    if not text:
        raise ValueError("empty duration")

    m = _ABS_RE.match(text)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if hh > 23 or mm > 59:
            raise ValueError(f"invalid clock time: {text!r}")
        now = now or datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        return int((target - now).total_seconds())

    m = _REL_RE.match(text)
    if m and any(m.groups()):
        h, mi, s = (int(g or 0) for g in m.groups())
        total = h * 3600 + mi * 60 + s
        if total <= 0:
            raise ValueError(f"non-positive duration: {text!r}")
        return total

    raise ValueError(f"unrecognized duration: {text!r}")
