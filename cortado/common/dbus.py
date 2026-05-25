"""Injectable D-Bus client abstraction so backends are testable with a fake."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class DBusError(Exception):
    def __init__(self, name: str, body):
        super().__init__(f"{name}: {body}")
        self.name = name
        self.body = body


class DBusClient(ABC):
    @abstractmethod
    async def call(self, *, service: str, path: str, interface: str,
                   member: str, signature: str = "",
                   args: list | None = None) -> list[Any]:
        ...

    @abstractmethod
    async def get_property(self, *, service: str, path: str,
                           interface: str, name: str) -> Any:
        ...


class LiveDBusClient(DBusClient):
    """Wraps a connected dbus_fast.aio.MessageBus."""

    def __init__(self, bus):
        self._bus = bus

    async def call(self, *, service, path, interface, member,
                   signature="", args=None):
        from dbus_fast import Message, MessageType
        reply = await self._bus.call(Message(
            destination=service, path=path, interface=interface,
            member=member, signature=signature, body=args or []))
        if reply.message_type == MessageType.ERROR:
            raise DBusError(reply.error_name, reply.body)
        return reply.body

    async def get_property(self, *, service, path, interface, name):
        body = await self.call(
            service=service, path=path,
            interface="org.freedesktop.DBus.Properties",
            member="Get", signature="ss", args=[interface, name])
        return body[0].value  # body[0] is a dbus_fast Variant
