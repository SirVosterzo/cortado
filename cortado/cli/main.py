"""`cortado` CLI — a thin D-Bus client over org.cortado.Daemon."""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import datetime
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


@contextlib.asynccontextmanager
async def _interface():
    """Connect to the session bus and yield the daemon interface, always
    disconnecting afterwards (even if the call raises)."""
    from dbus_fast.aio import MessageBus
    bus = await MessageBus().connect()
    try:
        introspection = await bus.introspect(I.BUS_NAME, I.OBJECT_PATH)
        obj = bus.get_proxy_object(I.BUS_NAME, I.OBJECT_PATH, introspection)
        yield obj.get_interface(I.INTERFACE)
    finally:
        bus.disconnect()


async def cmd_on(args) -> int:
    try:
        duration = parse_duration(args.for_) if args.for_ else 0
    except ValueError as e:
        print(f"cortado: invalid --for value: {e}", file=sys.stderr)
        return 2
    mode = args.mode or load_config()["default_mode"]
    async with _interface() as iface:
        ok, err = await iface.call_start(mode, duration, args.inject)
    if not ok:
        print(f"cortado: {err}", file=sys.stderr)
        return 1
    suffix = f" for {args.for_}" if args.for_ else ""
    print(f"cortado: on ({mode}{suffix})")
    return 0


async def cmd_off(_args) -> int:
    async with _interface() as iface:
        await iface.call_stop()
    print("cortado: off")
    return 0


async def cmd_status(args) -> int:
    async with _interface() as iface:
        active, mode, method, started, ends, reason = await iface.call_get_status()
    if args.json:
        print(json.dumps({"active": active, "mode": mode, "method": method,
                          "started_at": started, "ends_at": ends,
                          "last_stop_reason": reason}))
    elif active:
        method_txt = f" ({method})" if method else ""
        ends_txt = (f" until {datetime.datetime.fromtimestamp(ends):%H:%M}"
                    if ends else "")
        print(f"cortado: ON  mode={mode}{method_txt}{ends_txt}")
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
    try:
        sys.exit(asyncio.run(handlers[args.cmd](args)))
    except Exception as e:
        print(f"cortado: could not reach the daemon ({e}). "
              "Is cortadod running?  Try: systemctl --user start cortadod",
              file=sys.stderr)
        sys.exit(1)
