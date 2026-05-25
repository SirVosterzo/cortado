"""Safety guards: polled conditions that end an active session."""
from __future__ import annotations

from abc import ABC, abstractmethod

from cortado.common.dbus import DBusClient


class Guard(ABC):
    name: str = "guard"

    @abstractmethod
    async def should_stop(self) -> bool: ...


class BatteryGuard(Guard):
    """Stop when on battery and below the configured floor (UPower)."""

    name = "battery"
    _SERVICE = "org.freedesktop.UPower"
    _PATH = "/org/freedesktop/UPower/devices/DisplayDevice"
    _IFACE = "org.freedesktop.UPower.Device"
    _STATE_DISCHARGING = 2

    def __init__(self, client: DBusClient, floor_percent: int):
        self._client = client
        self._floor = floor_percent

    async def should_stop(self) -> bool:
        if self._floor <= 0:
            return False
        state = await self._client.get_property(
            service=self._SERVICE, path=self._PATH, interface=self._IFACE, name="State")
        if state != self._STATE_DISCHARGING:
            return False
        pct = await self._client.get_property(
            service=self._SERVICE, path=self._PATH, interface=self._IFACE, name="Percentage")
        return pct < self._floor


class LidGuard(Guard):
    """Stop when the laptop lid is present and closed (UPower)."""

    name = "lid"
    _SERVICE = "org.freedesktop.UPower"
    _PATH = "/org/freedesktop/UPower"
    _IFACE = "org.freedesktop.UPower"

    def __init__(self, client: DBusClient, enabled: bool):
        self._client = client
        self._enabled = enabled

    async def should_stop(self) -> bool:
        if not self._enabled:
            return False
        present = await self._client.get_property(
            service=self._SERVICE, path=self._PATH, interface=self._IFACE, name="LidIsPresent")
        if not present:
            return False
        return bool(await self._client.get_property(
            service=self._SERVICE, path=self._PATH, interface=self._IFACE, name="LidIsClosed"))
