"""Engine: the single source of truth for an active keep-alive session."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Callable

from cortado.common import iface as I


@dataclass
class Status:
    active: bool = False
    mode: str = ""
    method: str = ""
    started_at: int = 0       # epoch seconds, 0 if inactive
    ends_at: int = 0          # epoch seconds, 0 if no duration
    last_stop_reason: str = ""


class Engine:
    def __init__(self, *, inhibitor, make_simulator: Callable[[bool], object],
                 guards: list, sim_interval: int = 30, guard_interval: int = 5,
                 sleep=asyncio.sleep, clock: Callable[[], float] = time.time,
                 on_status_changed: Callable[[Status], None] | None = None):
        self._inhibitor = inhibitor
        self._make_simulator = make_simulator
        self._guards = guards
        self._sim_interval = sim_interval
        self._guard_interval = guard_interval
        self._sleep = sleep
        self._clock = clock
        self.on_status_changed = on_status_changed
        self.status = Status()
        self._simulator = None
        self._tasks: list[asyncio.Task] = []

    # ---- public API -----------------------------------------------------
    async def start(self, mode: str, duration_secs: int = 0,
                    inject: bool = False) -> None:
        if mode not in I.MODES:
            raise ValueError(f"unknown mode: {mode!r}")
        if self.status.active:
            await self.stop("restart")

        method = ""
        acquired = False
        try:
            if mode in (I.MODE_INHIBIT, I.MODE_BOTH):
                await self._inhibitor.acquire()
                acquired = True
            if mode in (I.MODE_SIM, I.MODE_BOTH):
                self._simulator = self._make_simulator(inject)
                method = self._simulator.method
        except Exception:
            if acquired:
                await self._inhibitor.release()
            self._simulator = None
            raise

        now = int(self._clock())
        self.status = Status(
            active=True, mode=mode, method=method, started_at=now,
            ends_at=now + duration_secs if duration_secs else 0)
        self._spawn_loops(duration_secs)
        self._emit()

    async def stop(self, reason: str) -> None:
        current = asyncio.current_task()
        pending = [t for t in self._tasks if t is not current]
        for t in pending:
            t.cancel()
        for t in pending:
            try:
                await t
            except asyncio.CancelledError:
                pass
        self._tasks = [t for t in self._tasks if t is current]

        was_active = self.status.active
        if self.status.mode in (I.MODE_INHIBIT, I.MODE_BOTH):
            await self._inhibitor.release()
        if self._simulator is not None:
            await self._simulator.close()
            self._simulator = None

        reason_out = reason if was_active else self.status.last_stop_reason
        self.status = Status(active=False, last_stop_reason=reason_out)
        self._emit()

    # ---- loops & helpers ------------------------------------------------
    def _spawn_loops(self, duration_secs: int) -> None:
        if self._simulator is not None:
            self._tasks.append(asyncio.ensure_future(self._sim_loop()))
        if self._guards:
            self._tasks.append(asyncio.ensure_future(self._guard_loop()))
        if duration_secs:
            self._tasks.append(
                asyncio.ensure_future(self._duration_timer(duration_secs)))

    async def _sim_loop(self) -> None:
        while True:
            await self._sleep(self._sim_interval)
            try:
                await self._simulator.pulse()
            except Exception:
                pass  # transient desktop hiccup; keep going

    async def _guard_loop(self) -> None:
        while True:
            await self._sleep(self._guard_interval)
            tripped = await self._evaluate_guards()
            if tripped:
                await self.stop(f"guard:{tripped}")
                return

    async def _evaluate_guards(self) -> str | None:
        for guard in self._guards:
            try:
                if await guard.should_stop():
                    return guard.name
            except Exception:
                continue
        return None

    async def _duration_timer(self, seconds: int) -> None:
        await self._sleep(seconds)
        if self.status.active:
            await self.stop("duration")

    def _emit(self) -> None:
        if self.on_status_changed:
            self.on_status_changed(self.status)
