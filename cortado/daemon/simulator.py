"""Simulator backends: fake user presence at varying depths."""
from __future__ import annotations

from abc import ABC, abstractmethod

from cortado.common.dbus import DBusClient
from cortado.common.uinput import UInputDevice


class Simulator(ABC):
    method: str = ""

    @abstractmethod
    async def pulse(self) -> None: ...

    async def close(self) -> None:
        return None


class DBusIdleReset(Simulator):
    """Level 1 (no root): reset the desktop idle timer over D-Bus."""

    method = "dbus"

    def __init__(self, client: DBusClient):
        self._client = client

    async def pulse(self) -> None:
        await self._client.call(
            service="org.freedesktop.ScreenSaver",
            path="/org/freedesktop/ScreenSaver",
            interface="org.freedesktop.ScreenSaver",
            member="SimulateUserActivity")


class UinputInjector(Simulator):
    """Level 2 (needs uinput): inject a harmless keypress / mouse nudge."""

    method = "uinput"

    def __init__(self, device: UInputDevice, key_name: str = "KEY_F15",
                 nudge: bool = False):
        self._device = device
        self._key = key_name
        self._nudge = nudge

    async def pulse(self) -> None:
        self._device.tap_key(self._key)
        if self._nudge:
            self._device.nudge_pointer()

    async def close(self) -> None:
        self._device.close()


def resolve_sim_method(sim_method: str, inject: bool, uinput_ok: bool) -> str:
    """Decide the concrete simulate backend name: 'uinput' or 'dbus'.

    - explicit inject, or sim_method 'uinput' -> 'uinput'
    - sim_method 'auto' -> 'uinput' if uinput is accessible, else 'dbus'
    - otherwise -> 'dbus'
    """
    if inject or sim_method == "uinput":
        return "uinput"
    if sim_method == "auto":
        return "uinput" if uinput_ok else "dbus"
    return "dbus"
