"""Reusable test doubles for Cortado units."""
from cortado.common.dbus import DBusClient
from cortado.common.uinput import UInputDevice


class FakeDBusClient(DBusClient):
    """Records calls; returns scripted method bodies and property values."""

    def __init__(self, properties=None, returns=None, raises=None):
        self.calls = []            # list of (service, path, interface, member, args)
        self._properties = properties or {}   # {(interface, name): value}
        self._returns = returns or {}         # {(interface, member): body list}
        self._raises = raises or {}           # {(interface, member): Exception}

    async def call(self, *, service, path, interface, member, signature="", args=None):
        self.calls.append((service, path, interface, member, tuple(args or [])))
        key = (interface, member)
        if key in self._raises:
            raise self._raises[key]
        return list(self._returns.get(key, [0]))

    async def get_property(self, *, service, path, interface, name):
        return self._properties[(interface, name)]


class FakeUInput(UInputDevice):
    def __init__(self):
        self.taps = []
        self.nudges = 0
        self.closed = False

    def tap_key(self, key_name):
        self.taps.append(key_name)

    def nudge_pointer(self):
        self.nudges += 1

    def close(self):
        self.closed = True


# --- appended in Task 10 ---

class FakeInhibitor:
    def __init__(self):
        self.acquired = False
        self.released = False

    async def acquire(self):
        self.acquired = True

    async def release(self):
        self.released = True


class FakeSimulator:
    method = "fake"

    def __init__(self):
        self.pulses = 0
        self.closed = False

    async def pulse(self):
        self.pulses += 1

    async def close(self):
        self.closed = True
