"""Runtime detection of desktop / session / init for backend selection."""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    desktop: str
    session_type: str
    has_systemd: bool

    @property
    def is_kde(self) -> bool:
        return "kde" in self.desktop.lower()

    @property
    def is_wayland(self) -> bool:
        return self.session_type.lower() == "wayland"


def detect(env: dict | None = None) -> Platform:
    env = env if env is not None else os.environ
    return Platform(
        desktop=env.get("XDG_CURRENT_DESKTOP", ""),
        session_type=env.get("XDG_SESSION_TYPE", ""),
        has_systemd=shutil.which("systemctl") is not None,
    )
