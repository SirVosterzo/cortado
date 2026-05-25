"""org.cortado.Daemon D-Bus service (dbus-fast)."""
from __future__ import annotations

from dbus_fast.service import ServiceInterface, method, signal

from cortado.common import iface as I


class CortadoService(ServiceInterface):
    def __init__(self, engine):
        super().__init__(I.INTERFACE)
        self._engine = engine
        engine.on_status_changed = lambda _status: self.StatusChanged()
        # dbus-fast 5.x Cython wrapping makes @method-decorated callables return None
        # when invoked directly.  Restore the original async functions on the instance
        # so unit-tests (and other direct callers) can await them normally; D-Bus still
        # discovers the methods via the class-dict _Method descriptors.
        for _name in ("Start", "Stop", "GetStatus"):
            _fn = type(self).__dict__[_name].__wrapped__
            object.__setattr__(self, _name, _fn.__get__(self, type(self)))

    @method()
    async def Start(self, mode: "s", duration_secs: "u", inject: "b") -> "bs":
        try:
            await self._engine.start(mode, duration_secs, inject)
            return [True, ""]
        except Exception as e:
            return [False, str(e)]

    @method()
    async def Stop(self) -> "b":
        await self._engine.stop("manual")
        return True

    @method()
    def GetStatus(self) -> "bssxxs":
        s = self._engine.status
        return [s.active, s.mode, s.method, s.started_at, s.ends_at,
                s.last_stop_reason]

    @signal()
    def StatusChanged(self) -> "bssxxs":
        s = self._engine.status
        return [s.active, s.mode, s.method, s.started_at, s.ends_at,
                s.last_stop_reason]
