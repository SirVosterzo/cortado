"""Inhibitor backends: hold OS sleep/lock/screensaver inhibitor locks."""
from __future__ import annotations

from abc import ABC, abstractmethod

from cortado.common.dbus import DBusClient


class InhibitError(Exception):
    pass


class Inhibitor(ABC):
    @abstractmethod
    async def acquire(self) -> None: ...
    @abstractmethod
    async def release(self) -> None: ...


class FreedesktopInhibitor(Inhibitor):
    """KDE/freedesktop: ScreenSaver + PowerManagement inhibitor locks."""

    APP = "Cortado"
    REASON = "User requested the machine stay active"
    _TARGETS = [
        ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver",
         "org.freedesktop.ScreenSaver"),
        ("org.freedesktop.PowerManagement.Inhibit",
         "/org/freedesktop/PowerManagement/Inhibit",
         "org.freedesktop.PowerManagement.Inhibit"),
    ]

    def __init__(self, client: DBusClient):
        self._client = client
        self._cookies: list[tuple[str, str, str, int]] = []

    async def acquire(self) -> None:
        if self._cookies:
            return
        errors = []
        for service, path, interface in self._TARGETS:
            try:
                body = await self._client.call(
                    service=service, path=path, interface=interface,
                    member="Inhibit", signature="ss", args=[self.APP, self.REASON])
                self._cookies.append((service, path, interface, body[0]))
            except Exception as e:  # backend not present on this desktop
                errors.append((service, repr(e)))
        if not self._cookies:
            raise InhibitError(f"no inhibitor backend available: {errors}")

    async def release(self) -> None:
        for service, path, interface, cookie in self._cookies:
            try:
                await self._client.call(
                    service=service, path=path, interface=interface,
                    member="UnInhibit", signature="u", args=[cookie])
            except Exception:
                pass
        self._cookies.clear()
