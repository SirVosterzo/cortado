"""`cortado` CLI — a thin D-Bus client over org.cortado.Daemon."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys

from cortado.common import iface as I
from cortado.common.config import coerce_value, load_config, save_config
from cortado.common.duration import parse_duration


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cortado",
                                description="Keep the computer active while away.")
    sub = p.add_subparsers(dest="cmd", required=True)

    on = sub.add_parser("on", help="start a keep-alive session")
    on.add_argument("--mode", choices=I.MODES, default=None)
    on.add_argument("--for", dest="for_", metavar="DURATION",
                    help="e.g. 90m, 2h, 2h30m, or 18:00")
    on.add_argument("--inject", action="store_true",
                    help="use real uinput injection (level 2)")

    sub.add_parser("off", help="stop the active session")

    st = sub.add_parser("status", help="show current status")
    st.add_argument("--json", action="store_true")

    cfg = sub.add_parser("config", help="get/set config defaults")
    cfg.add_argument("action", choices=["get", "set"])
    cfg.add_argument("key")
    cfg.add_argument("value", nargs="?")

    return p


async def _interface():
    from dbus_fast.aio import MessageBus
    bus = await MessageBus().connect()
    introspection = await bus.introspect(I.BUS_NAME, I.OBJECT_PATH)
    obj = bus.get_proxy_object(I.BUS_NAME, I.OBJECT_PATH, introspection)
    return bus, obj.get_interface(I.INTERFACE)


async def cmd_on(args) -> int:
    duration = parse_duration(args.for_) if args.for_ else 0
    mode = args.mode or load_config()["default_mode"]
    bus, iface = await _interface()
    ok, err = await iface.call_start(mode, duration, args.inject)
    bus.disconnect()
    if not ok:
        print(f"cortado: {err}", file=sys.stderr)
        return 1
    suffix = f" for {args.for_}" if args.for_ else ""
    print(f"cortado: on ({mode}{suffix})")
    return 0


async def cmd_off(_args) -> int:
    bus, iface = await _interface()
    await iface.call_stop()
    bus.disconnect()
    print("cortado: off")
    return 0


async def cmd_status(args) -> int:
    bus, iface = await _interface()
    active, mode, method, started, ends, reason = await iface.call_get_status()
    bus.disconnect()
    if args.json:
        print(json.dumps({"active": active, "mode": mode, "method": method,
                          "started_at": started, "ends_at": ends,
                          "last_stop_reason": reason}))
    elif active:
        ends_txt = f", ends_at={ends}" if ends else ""
        print(f"cortado: ON  mode={mode} method={method}{ends_txt}")
    else:
        tail = f" (last stop: {reason})" if reason else ""
        print(f"cortado: off{tail}")
    return 0


def cmd_config(args) -> int:
    cfg = load_config()
    if args.action == "get":
        print(cfg.get(args.key))
        return 0
    if args.value is None:
        print("cortado: 'config set' requires a value", file=sys.stderr)
        return 1
    cfg[args.key] = coerce_value(args.key, args.value)
    save_config(cfg)  # defaults to config.config_path() (monkeypatchable in tests)
    return 0


def main() -> None:
    args = build_parser().parse_args()
    if args.cmd == "config":
        sys.exit(cmd_config(args))
    handlers = {"on": cmd_on, "off": cmd_off, "status": cmd_status}
    sys.exit(asyncio.run(handlers[args.cmd](args)))
