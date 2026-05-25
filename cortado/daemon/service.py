"""org.cortado.Daemon D-Bus service (dbus-fast)."""
from __future__ import annotations

from dbus_fast.service import ServiceInterface, method, signal

from cortado.common import iface as I


class CortadoService(ServiceInterface):
    """Expose the engine over the session bus.

    dbus-fast's @method decorator wraps the function so that calling it
    directly returns None rather than its value. The real logic therefore
    lives in plain helpers (_start/_stop/_status) which are unit-tested
    directly; the decorated methods are thin delegators that dbus-fast
    dispatches incoming calls to.
    """

    def __init__(self, engine):
        super().__init__(I.INTERFACE)
        self._engine = engine
        engine.on_status_changed = lambda _status: self.StatusChanged()

    # ---- plain logic (unit-tested directly) -----------------------------
    async def _start(self, mode, duration_secs, inject) -> list:
        try:
            await self._engine.start(mode, max(0, duration_secs), inject)
            return [True, ""]
        except Exception as e:
            return [False, str(e)]

    async def _stop(self) -> bool:
        await self._engine.stop("manual")
        return True

    def _status(self) -> list:
        s = self._engine.status
        return [s.active, s.mode, s.method, s.started_at, s.ends_at,
                s.last_stop_reason]

    # ---- D-Bus surface (dbus-fast dispatches to these) ------------------
    @method()
    async def Start(self, mode: "s", duration_secs: "i", inject: "b") -> "bs":
        # 'i' (int32), not 'u': QtDBus and other toolkits marshal a plain int
        # as int32, so a uint32 signature would reject their calls. Negative
        # values are clamped to 0 in _start.
        return await self._start(mode, duration_secs, inject)

    @method()
    async def Stop(self) -> "b":
        return await self._stop()

    @method()
    def GetStatus(self) -> "bssxxs":
        return self._status()

    @signal()
    def StatusChanged(self) -> "bssxxs":
        return self._status()
