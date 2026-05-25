"""cortadod entrypoint: wire real backends and serve org.cortado.Daemon."""
from __future__ import annotations

import asyncio

from dbus_fast.aio import MessageBus

from cortado.common import iface as I
from cortado.common.config import load_config
from cortado.common.dbus import LiveDBusClient
from cortado.common.uinput import open_uinput, uinput_available
from cortado.daemon import platform
from cortado.daemon.engine import Engine
from cortado.daemon.guards import BatteryGuard, LidGuard
from cortado.daemon.inhibitor import FreedesktopInhibitor
from cortado.daemon.service import CortadoService
from cortado.daemon.simulator import DBusIdleReset, UinputInjector, resolve_sim_method


async def amain() -> None:
    config = load_config()
    plat = platform.detect()
    if not plat.is_kde:
        print(f"[cortado] warning: unrecognized desktop {plat.desktop!r}; "
              "attempting freedesktop-standard backends")

    bus = await MessageBus().connect()
    client = LiveDBusClient(bus)
    inhibitor = FreedesktopInhibitor(client)

    def make_simulator(inject: bool):
        method = resolve_sim_method(config["sim_method"], inject, uinput_available())
        if method == "uinput":
            device = open_uinput()  # raises PermissionError -> surfaced via Start
            return UinputInjector(device, key_name=config["inject_key"])
        return DBusIdleReset(client)

    guards = [
        BatteryGuard(client, int(config["battery_floor"])),
        LidGuard(client, bool(config["stop_on_lid_close"])),
    ]
    engine = Engine(inhibitor=inhibitor, make_simulator=make_simulator,
                    guards=guards, sim_interval=int(config["sim_interval"]))

    service = CortadoService(engine)
    bus.export(I.OBJECT_PATH, service)
    await bus.request_name(I.BUS_NAME)
    print("[cortado] cortadod ready on org.cortado.Daemon")
    await bus.wait_for_disconnect()


def main() -> None:
    asyncio.run(amain())
