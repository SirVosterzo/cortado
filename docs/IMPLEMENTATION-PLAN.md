# Cortado Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Cortado — a Linux (Wayland/KDE) app that keeps the computer active while the user is away, with switchable inhibit/simulate modes, a user daemon + thin CLI/tray clients, and battery/lid safety guards.

**Architecture:** A `systemd --user` daemon (`cortadod`) is the single source of truth: it holds freedesktop inhibitor locks, runs the simulate-presence loop, owns the duration timer and polled battery/lid guards, and exposes `org.cortado.Daemon` on the session bus. The CLI and PySide6 tray are thin D-Bus clients. All D-Bus and `/dev/uinput` access goes through injectable client abstractions so every backend is unit-testable with fakes. Backends sit behind small ABCs (`Inhibitor`, `Simulator`, `Guard`) with runtime detection, so non-KDE backends can drop in later (portable-ready, KDE-first).

**Tech Stack:** Python 3.11+, `dbus-fast` (asyncio), PySide6 + QtDBus (tray), `python-evdev` (uinput), TOML config, pytest + pytest-asyncio.

**Spec:** `docs/superpowers/specs/2026-05-25-cortado-design.md`

---

## File Structure

```
cortado/
  pyproject.toml
  cortado/
    __init__.py
    common/
      __init__.py
      iface.py          # bus name, object path, mode/method constants
      duration.py       # parse "90m"/"2h30m"/"18:00" -> seconds
      config.py         # TOML load/save + defaults + coercion
      dbus.py           # DBusClient ABC, LiveDBusClient, DBusError
      uinput.py         # UInputDevice ABC, EvdevUInput, open_uinput()
    daemon/
      __init__.py
      platform.py       # runtime DE/init/session detection
      inhibitor.py      # Inhibitor ABC, FreedesktopInhibitor
      simulator.py      # Simulator ABC, DBusIdleReset, UinputInjector
      guards.py         # Guard ABC, BatteryGuard, LidGuard
      engine.py         # Engine: single source of truth + Status
      service.py        # CortadoService (dbus-fast ServiceInterface)
      main.py           # asyncio entrypoint wiring -> cortadod
    cli/
      __init__.py
      main.py           # `cortado` argparse + dbus client
    tray/
      __init__.py
      app.py            # PySide6 tray + QtDBus client
  packaging/
    cortadod.service
    cortado-tray.desktop
    99-cortado-uinput.rules
    install.sh
  tests/
    __init__.py
    fakes.py            # FakeDBusClient, FakeUInput, FakeInhibitor, ...
    test_duration.py
    test_config.py
    test_platform.py
    test_dbus.py
    test_uinput.py
    test_inhibitor.py
    test_simulator.py
    test_guards.py
    test_engine.py
    test_service.py
    test_cli.py
  README.md
```

---

## Task 1: Project scaffold

**Files:**
- Create: `cortado/pyproject.toml`
- Create: `cortado/cortado/__init__.py`, `cortado/cortado/common/__init__.py`, `cortado/cortado/daemon/__init__.py`, `cortado/cortado/cli/__init__.py`, `cortado/cortado/tray/__init__.py`
- Create: `cortado/cortado/common/iface.py`
- Create: `cortado/tests/__init__.py`
- Create: `cortado/tests/test_iface.py`

- [ ] **Step 1: Create the package directories and empty `__init__.py` files**

```bash
cd ~/Developer/cortado
mkdir -p cortado/common cortado/daemon cortado/cli cortado/tray tests packaging
touch cortado/__init__.py cortado/common/__init__.py cortado/daemon/__init__.py \
      cortado/cli/__init__.py cortado/tray/__init__.py tests/__init__.py
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "cortado"
version = "0.1.0"
description = "Keep your Linux computer active while you're away"
requires-python = ">=3.11"
dependencies = [
  "dbus-fast>=2.0",
  "tomli-w>=1.0",
]

[project.optional-dependencies]
# PySide6 (tray) and evdev (level-2 uinput injection) are imported lazily and not
# needed by the unit tests, so they are optional. evdev compiles from sdist and needs
# python dev headers; PySide6 is reused from system site-packages in the dev venv.
tray = ["PySide6>=6.5"]
uinput = ["evdev>=1.6"]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23"]

[project.scripts]
cortado = "cortado.cli.main:main"
cortadod = "cortado.daemon.main:main"
cortado-tray = "cortado.tray.app:main"

[tool.hatch.build.targets.wheel]
packages = ["cortado"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 3: Write `cortado/common/iface.py`**

```python
"""Shared constants for the org.cortado.Daemon D-Bus interface."""

BUS_NAME = "org.cortado.Daemon"
OBJECT_PATH = "/org/cortado/Daemon"
INTERFACE = "org.cortado.Daemon"

MODE_INHIBIT = "inhibit"
MODE_SIM = "sim"
MODE_BOTH = "both"
MODES = (MODE_INHIBIT, MODE_SIM, MODE_BOTH)

METHOD_DBUS = "dbus"
METHOD_UINPUT = "uinput"
METHOD_AUTO = "auto"
SIM_METHODS = (METHOD_DBUS, METHOD_UINPUT, METHOD_AUTO)
```

- [ ] **Step 4: Write `tests/test_iface.py`**

```python
from cortado.common import iface


def test_modes_and_methods_are_consistent():
    assert iface.MODE_BOTH in iface.MODES
    assert set(iface.MODES) == {"inhibit", "sim", "both"}
    assert set(iface.SIM_METHODS) == {"dbus", "uinput", "auto"}
    assert iface.BUS_NAME == "org.cortado.Daemon"
```

- [ ] **Step 5: Install in editable mode and run the test**

Run:
```bash
cd ~/Developer/cortado
# --system-site-packages lets the tray import reuse the system PySide6 (Python 3.14)
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e ".[dev]"   # core + test deps only; tray/uinput extras are optional
pytest -q
```
Expected: 1 passed.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "Scaffold cortado package, pyproject, iface constants"
```

---

## Task 2: Duration parsing (`common/duration.py`)

**Files:**
- Create: `cortado/cortado/common/duration.py`
- Test: `cortado/tests/test_duration.py`

- [ ] **Step 1: Write the failing tests**

```python
from datetime import datetime
import pytest
from cortado.common.duration import parse_duration


def test_relative_minutes_hours_seconds():
    assert parse_duration("90m") == 5400
    assert parse_duration("2h") == 7200
    assert parse_duration("2h30m") == 9000
    assert parse_duration("45s") == 45
    assert parse_duration("1h15m30s") == 4530


def test_absolute_time_returns_seconds_until_next_occurrence():
    now = datetime(2026, 5, 25, 17, 0, 0)
    assert parse_duration("18:00", now=now) == 3600
    # already passed today -> next day
    assert parse_duration("16:30", now=now) == (23 * 3600 + 30 * 60)


@pytest.mark.parametrize("bad", ["", "120", "abc", "25:00", "12:99", "0m"])
def test_invalid_durations_raise(bad):
    with pytest.raises(ValueError):
        parse_duration(bad)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_duration.py -q`
Expected: FAIL (module/function not found).

- [ ] **Step 3: Write `common/duration.py`**

```python
"""Parse human duration strings into whole seconds."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

_REL_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$")
_ABS_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def parse_duration(text: str, now: datetime | None = None) -> int:
    """Return whole seconds for a duration string.

    Relative: '90m', '2h', '2h30m', '45s', '1h15m30s'.
    Absolute: '18:00' -> seconds until the next occurrence of that clock time.
    Raises ValueError on anything else or non-positive durations.
    """
    text = text.strip().lower()
    if not text:
        raise ValueError("empty duration")

    m = _ABS_RE.match(text)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if hh > 23 or mm > 59:
            raise ValueError(f"invalid clock time: {text!r}")
        now = now or datetime.now()
        target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        return int((target - now).total_seconds())

    m = _REL_RE.match(text)
    if m and any(m.groups()):
        h, mi, s = (int(g or 0) for g in m.groups())
        total = h * 3600 + mi * 60 + s
        if total <= 0:
            raise ValueError(f"non-positive duration: {text!r}")
        return total

    raise ValueError(f"unrecognized duration: {text!r}")
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_duration.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/common/duration.py tests/test_duration.py
git commit -m "Add duration parsing"
```

---

## Task 3: Config (`common/config.py`)

**Files:**
- Create: `cortado/cortado/common/config.py`
- Test: `cortado/tests/test_config.py`

- [ ] **Step 1: Write the failing tests**

```python
from pathlib import Path
from cortado.common import config


def test_load_returns_defaults_when_no_file(tmp_path):
    cfg = config.load_config(tmp_path / "missing.toml")
    assert cfg["default_mode"] == "inhibit"
    assert cfg["battery_floor"] == 20
    assert cfg["stop_on_lid_close"] is True


def test_save_then_load_roundtrip(tmp_path):
    path = tmp_path / "sub" / "config.toml"
    cfg = config.load_config(path)
    cfg["default_mode"] = "both"
    cfg["sim_interval"] = 15
    config.save_config(cfg, path)
    again = config.load_config(path)
    assert again["default_mode"] == "both"
    assert again["sim_interval"] == 15
    # untouched keys still defaulted
    assert again["inject_key"] == "KEY_F15"


def test_coerce_value_uses_default_types():
    assert config.coerce_value("battery_floor", "30") == 30
    assert config.coerce_value("stop_on_lid_close", "false") is False
    assert config.coerce_value("stop_on_lid_close", "on") is True
    assert config.coerce_value("default_mode", "sim") == "sim"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_config.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `common/config.py`**

```python
"""Load/save Cortado config from ~/.config/cortado/config.toml."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

import tomli_w

DEFAULTS: dict = {
    "default_mode": "inhibit",   # inhibit | sim | both
    "sim_method": "dbus",        # dbus | uinput | auto
    "sim_interval": 30,          # seconds between sim pulses
    "inject_key": "KEY_F15",     # uinput level-2 keypress
    "battery_floor": 20,         # percent; 0 disables
    "stop_on_lid_close": True,
}


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "cortado" / "config.toml"


def load_config(path: Path | None = None) -> dict:
    path = path or config_path()
    data = dict(DEFAULTS)
    if path.exists():
        with open(path, "rb") as f:
            data.update(tomllib.load(f))
    return data


def save_config(data: dict, path: Path | None = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # only persist known keys, in a stable order
    payload = {k: data[k] for k in DEFAULTS if k in data}
    with open(path, "wb") as f:
        tomli_w.dump(payload, f)


def coerce_value(key: str, raw: str):
    """Coerce a CLI string to the type implied by DEFAULTS[key]."""
    default = DEFAULTS.get(key)
    if isinstance(default, bool):
        return raw.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(default, int):
        return int(raw)
    return raw
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_config.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/common/config.py tests/test_config.py
git commit -m "Add TOML config load/save/coerce"
```

---

## Task 4: Platform detection (`daemon/platform.py`)

**Files:**
- Create: `cortado/cortado/daemon/platform.py`
- Test: `cortado/tests/test_platform.py`

- [ ] **Step 1: Write the failing tests**

```python
from cortado.daemon import platform


def test_detect_reads_env_and_systemd(monkeypatch):
    monkeypatch.setattr(platform.shutil, "which", lambda name: "/usr/bin/systemctl")
    p = platform.detect({"XDG_CURRENT_DESKTOP": "KDE", "XDG_SESSION_TYPE": "wayland"})
    assert p.desktop == "KDE"
    assert p.session_type == "wayland"
    assert p.has_systemd is True
    assert p.is_kde is True


def test_detect_unknown_desktop_is_not_kde(monkeypatch):
    monkeypatch.setattr(platform.shutil, "which", lambda name: None)
    p = platform.detect({"XDG_CURRENT_DESKTOP": "GNOME", "XDG_SESSION_TYPE": "x11"})
    assert p.is_kde is False
    assert p.has_systemd is False
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_platform.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `daemon/platform.py`**

```python
"""Runtime detection of desktop / session / init for backend selection."""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    desktop: str
    session_type: str
    has_systemd: bool

    @property
    def is_kde(self) -> bool:
        return "kde" in self.desktop.lower()

    @property
    def is_wayland(self) -> bool:
        return self.session_type.lower() == "wayland"


def detect(env: dict | None = None) -> Platform:
    env = env if env is not None else os.environ
    return Platform(
        desktop=env.get("XDG_CURRENT_DESKTOP", ""),
        session_type=env.get("XDG_SESSION_TYPE", ""),
        has_systemd=shutil.which("systemctl") is not None,
    )
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_platform.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/daemon/platform.py tests/test_platform.py
git commit -m "Add platform detection"
```

---

## Task 5: D-Bus client abstraction (`common/dbus.py`) + test fakes

**Files:**
- Create: `cortado/cortado/common/dbus.py`
- Create: `cortado/tests/fakes.py`
- Test: `cortado/tests/test_dbus.py`

- [ ] **Step 1: Write `tests/fakes.py` (the test double used by later tasks)**

```python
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
```

- [ ] **Step 2: Write the failing test `tests/test_dbus.py`**

```python
import pytest
from tests.fakes import FakeDBusClient


async def test_fake_records_calls_and_returns_scripted_body():
    client = FakeDBusClient(returns={("org.x.Y", "Foo"): [99]})
    body = await client.call(service="org.x", path="/x", interface="org.x.Y",
                             member="Foo", signature="s", args=["hi"])
    assert body == [99]
    assert client.calls == [("org.x", "/x", "org.x.Y", "Foo", ("hi",))]


async def test_fake_get_property_and_raises():
    client = FakeDBusClient(properties={("org.x.Y", "P"): 42},
                            raises={("org.x.Y", "Bad"): RuntimeError("boom")})
    assert await client.get_property(service="org.x", path="/x",
                                     interface="org.x.Y", name="P") == 42
    with pytest.raises(RuntimeError):
        await client.call(service="org.x", path="/x", interface="org.x.Y", member="Bad")
```

- [ ] **Step 3: Run to verify it fails**

Run: `pytest tests/test_dbus.py -q`
Expected: FAIL (cannot import `cortado.common.dbus` / `cortado.common.uinput`).

- [ ] **Step 4: Write `common/dbus.py`**

```python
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
```

Note: `common/uinput.py` is created in Task 6; `tests/fakes.py` imports it. Run this task's test only after Task 6 if you hit an import error, or create an empty `cortado/common/uinput.py` stub first. To keep tasks independent, create the stub now:

- [ ] **Step 5: Create a minimal `common/uinput.py` stub so `fakes.py` imports (fleshed out in Task 6)**

```python
"""uinput device abstraction (filled in Task 6)."""
from __future__ import annotations

from abc import ABC, abstractmethod


class UInputDevice(ABC):
    @abstractmethod
    def tap_key(self, key_name: str) -> None: ...
    @abstractmethod
    def nudge_pointer(self) -> None: ...
    @abstractmethod
    def close(self) -> None: ...
```

- [ ] **Step 6: Run to verify it passes**

Run: `pytest tests/test_dbus.py -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add cortado/common/dbus.py cortado/common/uinput.py tests/fakes.py tests/test_dbus.py
git commit -m "Add injectable D-Bus client abstraction and test fakes"
```

---

## Task 6: uinput abstraction (`common/uinput.py`)

**Files:**
- Modify: `cortado/cortado/common/uinput.py` (replace the Task 5 stub)
- Test: `cortado/tests/test_uinput.py`

- [ ] **Step 1: Write the failing tests**

```python
import pytest
from tests.fakes import FakeUInput
from cortado.common import uinput


def test_fake_records_taps_and_close():
    dev = FakeUInput()
    dev.tap_key("KEY_F15")
    dev.nudge_pointer()
    dev.close()
    assert dev.taps == ["KEY_F15"]
    assert dev.nudges == 1
    assert dev.closed is True


def test_open_uinput_raises_helpful_error_when_not_writable(monkeypatch):
    monkeypatch.setattr(uinput.os, "access", lambda path, mode: False)
    with pytest.raises(PermissionError) as exc:
        uinput.open_uinput()
    assert "udev rule" in str(exc.value)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_uinput.py -q`
Expected: FAIL (`open_uinput`/`os` not defined).

- [ ] **Step 3: Replace `common/uinput.py` with the full implementation**

```python
"""Injectable uinput device abstraction for level-2 input injection."""
from __future__ import annotations

import os
from abc import ABC, abstractmethod


class UInputDevice(ABC):
    @abstractmethod
    def tap_key(self, key_name: str) -> None: ...
    @abstractmethod
    def nudge_pointer(self) -> None: ...
    @abstractmethod
    def close(self) -> None: ...


class EvdevUInput(UInputDevice):
    """Real /dev/uinput device via python-evdev."""

    def __init__(self):
        from evdev import ecodes, UInput
        self._ecodes = ecodes
        caps = {
            ecodes.EV_KEY: [ecodes.KEY_F13, ecodes.KEY_F14, ecodes.KEY_F15],
            ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y],
        }
        self._ui = UInput(caps, name="cortado-virtual-input")

    def tap_key(self, key_name: str) -> None:
        code = getattr(self._ecodes, key_name)
        self._ui.write(self._ecodes.EV_KEY, code, 1)
        self._ui.syn()
        self._ui.write(self._ecodes.EV_KEY, code, 0)
        self._ui.syn()

    def nudge_pointer(self) -> None:
        self._ui.write(self._ecodes.EV_REL, self._ecodes.REL_X, 1)
        self._ui.syn()
        self._ui.write(self._ecodes.EV_REL, self._ecodes.REL_X, -1)
        self._ui.syn()

    def close(self) -> None:
        self._ui.close()


def open_uinput() -> UInputDevice:
    """Open a real uinput device or raise PermissionError with guidance."""
    if not os.access("/dev/uinput", os.W_OK):
        raise PermissionError(
            "/dev/uinput is not writable. Install the udev rule "
            "(packaging/99-cortado-uinput.rules) via './packaging/install.sh "
            "--uinput' and re-log.")
    return EvdevUInput()
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_uinput.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/common/uinput.py tests/test_uinput.py
git commit -m "Add uinput device abstraction"
```

---

## Task 7: Inhibitor (`daemon/inhibitor.py`)

**Files:**
- Create: `cortado/cortado/daemon/inhibitor.py`
- Test: `cortado/tests/test_inhibitor.py`

- [ ] **Step 1: Write the failing tests**

```python
import pytest
from tests.fakes import FakeDBusClient
from cortado.daemon.inhibitor import FreedesktopInhibitor, InhibitError

SS = "org.freedesktop.ScreenSaver"
PM = "org.freedesktop.PowerManagement.Inhibit"


async def test_acquire_inhibits_both_services_and_release_uninhibits():
    client = FakeDBusClient(returns={(SS, "Inhibit"): [42], (PM, "Inhibit"): [7]})
    inh = FreedesktopInhibitor(client)
    await inh.acquire()
    members = [(c[2], c[3]) for c in client.calls]
    assert (SS, "Inhibit") in members and (PM, "Inhibit") in members

    client.calls.clear()
    await inh.release()
    uninhibits = [(c[2], c[3], c[4]) for c in client.calls]
    assert (SS, "UnInhibit", (42,)) in uninhibits
    assert (PM, "UnInhibit", (7,)) in uninhibits


async def test_acquire_is_idempotent():
    client = FakeDBusClient(returns={(SS, "Inhibit"): [1], (PM, "Inhibit"): [2]})
    inh = FreedesktopInhibitor(client)
    await inh.acquire()
    n = len(client.calls)
    await inh.acquire()
    assert len(client.calls) == n  # second call is a no-op


async def test_acquire_raises_when_no_backend_available():
    client = FakeDBusClient(raises={
        (SS, "Inhibit"): RuntimeError("no ss"),
        (PM, "Inhibit"): RuntimeError("no pm"),
    })
    inh = FreedesktopInhibitor(client)
    with pytest.raises(InhibitError):
        await inh.acquire()
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_inhibitor.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `daemon/inhibitor.py`**

```python
"""Inhibitor backends: hold OS sleep/lock/screensaver inhibitor locks."""
from __future__ import annotations

from abc import ABC, abstractmethod

from cortado.common.dbus import DBusClient


class InhibitError(Exception):
    pass


class Inhibitor(ABC):
    @abstractmethod
    async def acquire(self) -> None: ...
    @abstractmethod
    async def release(self) -> None: ...


class FreedesktopInhibitor(Inhibitor):
    """KDE/freedesktop: ScreenSaver + PowerManagement inhibitor locks."""

    APP = "Cortado"
    REASON = "User requested the machine stay active"
    _TARGETS = [
        ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver",
         "org.freedesktop.ScreenSaver"),
        ("org.freedesktop.PowerManagement.Inhibit",
         "/org/freedesktop/PowerManagement/Inhibit",
         "org.freedesktop.PowerManagement.Inhibit"),
    ]

    def __init__(self, client: DBusClient):
        self._client = client
        self._cookies: list[tuple[str, str, str, int]] = []

    async def acquire(self) -> None:
        if self._cookies:
            return
        errors = []
        for service, path, interface in self._TARGETS:
            try:
                body = await self._client.call(
                    service=service, path=path, interface=interface,
                    member="Inhibit", signature="ss", args=[self.APP, self.REASON])
                self._cookies.append((service, path, interface, body[0]))
            except Exception as e:  # backend not present on this desktop
                errors.append((service, repr(e)))
        if not self._cookies:
            raise InhibitError(f"no inhibitor backend available: {errors}")

    async def release(self) -> None:
        for service, path, interface, cookie in self._cookies:
            try:
                await self._client.call(
                    service=service, path=path, interface=interface,
                    member="UnInhibit", signature="u", args=[cookie])
            except Exception:
                pass
        self._cookies.clear()
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_inhibitor.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/daemon/inhibitor.py tests/test_inhibitor.py
git commit -m "Add freedesktop inhibitor backend"
```

---

## Task 8: Simulator (`daemon/simulator.py`)

**Files:**
- Create: `cortado/cortado/daemon/simulator.py`
- Test: `cortado/tests/test_simulator.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.fakes import FakeDBusClient, FakeUInput
from cortado.daemon.simulator import DBusIdleReset, UinputInjector

SS = "org.freedesktop.ScreenSaver"


async def test_dbus_idle_reset_calls_simulate_user_activity():
    client = FakeDBusClient()
    sim = DBusIdleReset(client)
    assert sim.method == "dbus"
    await sim.pulse()
    assert (SS, "SimulateUserActivity") in [(c[2], c[3]) for c in client.calls]


async def test_uinput_injector_taps_key_and_optional_nudge():
    dev = FakeUInput()
    sim = UinputInjector(dev, key_name="KEY_F15", nudge=True)
    assert sim.method == "uinput"
    await sim.pulse()
    assert dev.taps == ["KEY_F15"]
    assert dev.nudges == 1
    await sim.close()
    assert dev.closed is True


async def test_uinput_injector_without_nudge():
    dev = FakeUInput()
    sim = UinputInjector(dev, key_name="KEY_F14", nudge=False)
    await sim.pulse()
    assert dev.taps == ["KEY_F14"]
    assert dev.nudges == 0
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_simulator.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `daemon/simulator.py`**

```python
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
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_simulator.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/daemon/simulator.py tests/test_simulator.py
git commit -m "Add simulator backends (dbus idle reset + uinput)"
```

---

## Task 9: Guards (`daemon/guards.py`)

**Files:**
- Create: `cortado/cortado/daemon/guards.py`
- Test: `cortado/tests/test_guards.py`

- [ ] **Step 1: Write the failing tests**

```python
from tests.fakes import FakeDBusClient
from cortado.daemon.guards import BatteryGuard, LidGuard

DEV = "org.freedesktop.UPower.Device"
UP = "org.freedesktop.UPower"


async def test_battery_guard_stops_when_discharging_below_floor():
    client = FakeDBusClient(properties={(DEV, "State"): 2, (DEV, "Percentage"): 10.0})
    guard = BatteryGuard(client, floor_percent=20)
    assert guard.name == "battery"
    assert await guard.should_stop() is True


async def test_battery_guard_ignores_when_on_ac():
    client = FakeDBusClient(properties={(DEV, "State"): 1, (DEV, "Percentage"): 5.0})
    guard = BatteryGuard(client, floor_percent=20)
    assert await guard.should_stop() is False


async def test_battery_guard_disabled_when_floor_zero():
    client = FakeDBusClient(properties={(DEV, "State"): 2, (DEV, "Percentage"): 1.0})
    guard = BatteryGuard(client, floor_percent=0)
    assert await guard.should_stop() is False


async def test_lid_guard_stops_when_present_and_closed():
    client = FakeDBusClient(properties={(UP, "LidIsPresent"): True, (UP, "LidIsClosed"): True})
    guard = LidGuard(client, enabled=True)
    assert guard.name == "lid"
    assert await guard.should_stop() is True


async def test_lid_guard_disabled_or_open():
    closed = FakeDBusClient(properties={(UP, "LidIsPresent"): True, (UP, "LidIsClosed"): True})
    assert await LidGuard(closed, enabled=False).should_stop() is False
    open_lid = FakeDBusClient(properties={(UP, "LidIsPresent"): True, (UP, "LidIsClosed"): False})
    assert await LidGuard(open_lid, enabled=True).should_stop() is False
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_guards.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `daemon/guards.py`**

```python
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
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_guards.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cortado/daemon/guards.py tests/test_guards.py
git commit -m "Add battery and lid safety guards"
```

---

## Task 10: Engine (`daemon/engine.py`)

**Files:**
- Create: `cortado/cortado/daemon/engine.py`
- Modify: `cortado/tests/fakes.py` (append `FakeInhibitor`, `FakeSimulator`)
- Test: `cortado/tests/test_engine.py`

- [ ] **Step 1: Append fakes to `tests/fakes.py`**

```python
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
```

- [ ] **Step 2: Write the failing tests `tests/test_engine.py`**

```python
import asyncio
import pytest
from tests.fakes import FakeInhibitor, FakeSimulator
from cortado.daemon.engine import Engine, Status
from cortado.daemon.guards import Guard


async def _blocking_sleep(_secs):
    """Suspend forever so spawned loops don't spin during state assertions."""
    await asyncio.Event().wait()


def _engine(inhibitor=None, simulator=None, guards=()):
    sim = simulator or FakeSimulator()
    return Engine(
        inhibitor=inhibitor or FakeInhibitor(),
        make_simulator=lambda inject: sim,
        guards=list(guards),
        sleep=_blocking_sleep,
        clock=lambda: 1000.0,
    )


async def test_start_inhibit_acquires_and_sets_state():
    inh = FakeInhibitor()
    eng = _engine(inhibitor=inh)
    await eng.start("inhibit", duration_secs=0, inject=False)
    assert eng.status.active is True
    assert eng.status.mode == "inhibit"
    assert eng.status.method == ""
    assert inh.acquired is True
    await eng.stop("manual")


async def test_start_sim_builds_simulator_without_inhibit():
    inh = FakeInhibitor()
    sim = FakeSimulator()
    eng = _engine(inhibitor=inh, simulator=sim)
    await eng.start("sim", 0, False)
    assert eng.status.method == "fake"
    assert inh.acquired is False
    await eng.stop("manual")


async def test_start_both_and_ends_at_set_from_clock():
    eng = _engine()
    await eng.start("both", duration_secs=600, inject=False)
    assert eng.status.ends_at == 1600  # clock() == 1000 + 600
    await eng.stop("manual")


async def test_stop_releases_closes_and_records_reason():
    inh = FakeInhibitor()
    sim = FakeSimulator()
    eng = _engine(inhibitor=inh, simulator=sim)
    await eng.start("both", 0, False)
    await eng.stop("manual")
    assert eng.status.active is False
    assert eng.status.last_stop_reason == "manual"
    assert inh.released is True
    assert sim.closed is True


async def test_evaluate_guards_returns_first_tripped_name():
    class Trip(Guard):
        name = "lid"
        async def should_stop(self):
            return True

    class Quiet(Guard):
        name = "battery"
        async def should_stop(self):
            return False

    eng = _engine(guards=[Quiet(), Trip()])
    assert await eng._evaluate_guards() == "lid"
    eng2 = _engine(guards=[Quiet()])
    assert await eng2._evaluate_guards() is None


async def test_duration_timer_stops_with_reason_duration():
    eng = _engine()
    eng._sleep = lambda _s: asyncio.sleep(0)  # return immediately
    await eng.start("inhibit", duration_secs=0, inject=False)  # mark active
    await eng._duration_timer(5)
    assert eng.status.last_stop_reason == "duration"


async def test_start_failure_releases_inhibitor():
    inh = FakeInhibitor()

    def boom(_inject):
        raise PermissionError("no uinput")

    eng = Engine(inhibitor=inh, make_simulator=boom, guards=[],
                 sleep=_blocking_sleep, clock=lambda: 0.0)
    with pytest.raises(PermissionError):
        await eng.start("both", 0, True)
    assert inh.released is True
    assert eng.status.active is False
```

- [ ] **Step 3: Run to verify it fails**

Run: `pytest tests/test_engine.py -q`
Expected: FAIL.

- [ ] **Step 4: Write `daemon/engine.py`**

```python
"""Engine: the single source of truth for an active keep-alive session."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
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
```

- [ ] **Step 5: Run to verify it passes**

Run: `pytest tests/test_engine.py -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add cortado/daemon/engine.py tests/fakes.py tests/test_engine.py
git commit -m "Add engine: session orchestration and state"
```

---

## Task 11: D-Bus service + daemon wiring (`daemon/service.py`, `daemon/main.py`)

**Files:**
- Create: `cortado/cortado/daemon/service.py`
- Create: `cortado/cortado/daemon/main.py`
- Modify: `cortado/tests/fakes.py` (append `FakeEngine`)
- Test: `cortado/tests/test_service.py`

- [ ] **Step 1: Append `FakeEngine` to `tests/fakes.py`**

```python
# --- appended in Task 11 ---
from cortado.daemon.engine import Status


class FakeEngine:
    def __init__(self, start_error: Exception | None = None):
        self.status = Status()
        self.started = None
        self.stopped = None
        self.on_status_changed = None
        self._start_error = start_error

    async def start(self, mode, duration_secs, inject):
        if self._start_error:
            raise self._start_error
        self.started = (mode, duration_secs, inject)
        self.status = Status(active=True, mode=mode, method="dbus",
                             started_at=1, ends_at=duration_secs and 1 + duration_secs)

    async def stop(self, reason):
        self.stopped = reason
        self.status = Status(active=False, last_stop_reason=reason)
```

- [ ] **Step 2: Write the failing tests `tests/test_service.py`**

```python
from tests.fakes import FakeEngine
from cortado.daemon.service import CortadoService


async def test_start_success_returns_ok_and_forwards_args():
    engine = FakeEngine()
    svc = CortadoService(engine)
    ok, err = await svc.Start("both", 600, True)
    assert ok is True and err == ""
    assert engine.started == ("both", 600, True)


async def test_start_failure_returns_error_message():
    engine = FakeEngine(start_error=PermissionError("no uinput"))
    svc = CortadoService(engine)
    ok, err = await svc.Start("sim", 0, True)
    assert ok is False
    assert "no uinput" in err


async def test_stop_calls_engine_and_get_status_maps_fields():
    engine = FakeEngine()
    svc = CortadoService(engine)
    await svc.Start("inhibit", 0, False)
    out = svc.GetStatus()
    assert out[0] is True          # active
    assert out[1] == "inhibit"     # mode
    assert await svc.Stop() is True
    assert engine.stopped == "manual"
```

- [ ] **Step 3: Run to verify it fails**

Run: `pytest tests/test_service.py -q`
Expected: FAIL.

- [ ] **Step 4: Write `daemon/service.py`**

```python
"""org.cortado.Daemon D-Bus service (dbus-fast)."""
from __future__ import annotations

from dbus_fast.service import ServiceInterface, method, signal

from cortado.common import iface as I


class CortadoService(ServiceInterface):
    def __init__(self, engine):
        super().__init__(I.INTERFACE)
        self._engine = engine
        engine.on_status_changed = lambda _status: self.StatusChanged()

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
```

- [ ] **Step 5: Run to verify it passes**

Run: `pytest tests/test_service.py -q`
Expected: PASS.

- [ ] **Step 6: Write `daemon/main.py` (wiring; not unit-tested — verified by smoke check in Task 15)**

```python
"""cortadod entrypoint: wire real backends and serve org.cortado.Daemon."""
from __future__ import annotations

import asyncio

from dbus_fast.aio import MessageBus

from cortado.common import iface as I
from cortado.common.config import load_config
from cortado.common.dbus import LiveDBusClient
from cortado.common.uinput import open_uinput
from cortado.daemon import platform
from cortado.daemon.engine import Engine
from cortado.daemon.guards import BatteryGuard, LidGuard
from cortado.daemon.inhibitor import FreedesktopInhibitor
from cortado.daemon.service import CortadoService
from cortado.daemon.simulator import DBusIdleReset, UinputInjector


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
        use_uinput = inject or config["sim_method"] == "uinput"
        if use_uinput:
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
```

- [ ] **Step 7: Commit**

```bash
git add cortado/daemon/service.py cortado/daemon/main.py tests/fakes.py tests/test_service.py
git commit -m "Add D-Bus service and cortadod wiring"
```

---

## Task 12: CLI (`cli/main.py`)

**Files:**
- Create: `cortado/cortado/cli/main.py`
- Test: `cortado/tests/test_cli.py`

- [ ] **Step 1: Write the failing tests**

```python
from cortado.cli.main import build_parser, cmd_config
from cortado.common import config


def test_parser_handles_on_with_all_flags():
    args = build_parser().parse_args(
        ["on", "--mode", "sim", "--for", "2h", "--inject"])
    assert args.cmd == "on"
    assert args.mode == "sim"
    assert args.for_ == "2h"
    assert args.inject is True


def test_parser_status_json_flag():
    args = build_parser().parse_args(["status", "--json"])
    assert args.cmd == "status" and args.json is True


def test_cmd_config_set_then_get(tmp_path, capsys, monkeypatch):
    path = tmp_path / "config.toml"
    monkeypatch.setattr(config, "config_path", lambda: path)

    set_args = build_parser().parse_args(["config", "set", "battery_floor", "35"])
    cmd_config(set_args)
    assert config.load_config(path)["battery_floor"] == 35

    get_args = build_parser().parse_args(["config", "get", "battery_floor"])
    cmd_config(get_args)
    assert capsys.readouterr().out.strip() == "35"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_cli.py -q`
Expected: FAIL.

- [ ] **Step 3: Write `cli/main.py`**

```python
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
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/test_cli.py -q`
Expected: PASS.

- [ ] **Step 5: Run the full suite**

Run: `pytest -q`
Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add cortado/cli/main.py tests/test_cli.py
git commit -m "Add cortado CLI client"
```

---

## Task 13: Tray app (`tray/app.py`)

Not unit-tested (QtDBus/GUI is integration territory — verified by the smoke check in Task 15). Implement fully.

**Files:**
- Create: `cortado/cortado/tray/app.py`

- [ ] **Step 1: Write `tray/app.py`**

```python
"""PySide6 system-tray client for org.cortado.Daemon."""
from __future__ import annotations

import sys

from PySide6.QtCore import QCoreApplication
from PySide6.QtDBus import QDBusConnection, QDBusInterface
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from cortado.common import iface as I
from cortado.common.config import load_config

_QUICK = [("30 min", "30m"), ("1 hour", "1h"), ("2 hours", "2h"),
          ("Until I stop", "")]


class Tray:
    def __init__(self):
        self._bus = QDBusConnection.sessionBus()
        self._iface = QDBusInterface(I.BUS_NAME, I.OBJECT_PATH, I.INTERFACE, self._bus)
        self._active = False

        self._icon = QSystemTrayIcon(
            QIcon.fromTheme("preferences-desktop-screensaver"))
        self._status_action = QAction("…")
        self._status_action.setEnabled(False)
        self._build_menu()
        self._bus.connect(I.BUS_NAME, I.OBJECT_PATH, I.INTERFACE,
                          "StatusChanged", self._refresh)
        self._icon.activated.connect(self._on_activated)
        self._refresh()
        self._icon.show()

    def _build_menu(self):
        menu = QMenu()
        menu.addAction(self._status_action)
        menu.addSeparator()

        for label, mode in (("Inhibit", I.MODE_INHIBIT),
                            ("Simulate", I.MODE_SIM),
                            ("Both", I.MODE_BOTH)):
            sub = menu.addMenu(label)
            for qlabel, dur in _QUICK:
                act = sub.addAction(qlabel)
                act.triggered.connect(
                    lambda _checked=False, m=mode, d=dur: self._start(m, d))

        menu.addSeparator()
        self._inject_action = QAction("Inject real input")
        self._inject_action.setCheckable(True)
        self._inject_action.setChecked(load_config()["sim_method"] == "uinput")
        menu.addAction(self._inject_action)

        off = menu.addAction("Stop")
        off.triggered.connect(lambda: self._iface.call("Stop"))
        menu.addSeparator()
        quit_act = menu.addAction("Quit")
        quit_act.triggered.connect(QCoreApplication.quit)
        self._menu = menu
        self._icon.setContextMenu(menu)

    def _seconds(self, dur: str) -> int:
        if not dur:
            return 0
        from cortado.common.duration import parse_duration
        return parse_duration(dur)

    def _start(self, mode: str, dur: str):
        reply = self._iface.call("Start", mode, self._seconds(dur),
                                 self._inject_action.isChecked())
        # reply.arguments() -> [ok, err]
        args = reply.arguments()
        if args and not args[0]:
            self._icon.showMessage("Cortado", f"Could not start: {args[1]}")

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:  # left click toggles
            if self._active:
                self._iface.call("Stop")
            else:
                self._start(load_config()["default_mode"], "")

    def _refresh(self, *_):
        reply = self._iface.call("GetStatus")
        args = reply.arguments()
        if not args:
            self._status_action.setText("daemon unavailable")
            return
        active, mode, method, _started, ends, reason = args
        self._active = bool(active)
        if active:
            ends_txt = f" · ends_at {ends}" if ends else ""
            self._status_action.setText(f"ON — {mode}/{method}{ends_txt}")
        else:
            self._status_action.setText(
                f"off{f' (last: {reason})' if reason else ''}")


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _tray = Tray()
    sys.exit(app.exec())
```

- [ ] **Step 2: Verify it imports cleanly**

Run: `python -c "import cortado.tray.app"`
Expected: no output, exit 0.

- [ ] **Step 3: Commit**

```bash
git add cortado/tray/app.py
git commit -m "Add PySide6 tray client"
```

---

## Task 14: Packaging (`packaging/*`)

**Files:**
- Create: `cortado/packaging/cortadod.service`
- Create: `cortado/packaging/cortado-tray.desktop`
- Create: `cortado/packaging/99-cortado-uinput.rules`
- Create: `cortado/packaging/install.sh`

- [ ] **Step 1: Write `packaging/cortadod.service`**

```ini
[Unit]
Description=Cortado daemon — keeps the computer active while you're away
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=%h/.local/bin/cortadod
Restart=on-failure

[Install]
WantedBy=graphical-session.target
```

- [ ] **Step 2: Write `packaging/cortado-tray.desktop`**

```ini
[Desktop Entry]
Type=Application
Name=Cortado Tray
Comment=Keep the computer active while away
Exec=%h/.local/bin/cortado-tray
Icon=preferences-desktop-screensaver
Terminal=false
X-GNOME-Autostart-enabled=true
```

- [ ] **Step 3: Write `packaging/99-cortado-uinput.rules`**

```
# Grant the 'input' group read/write on /dev/uinput for Cortado level-2 injection.
KERNEL=="uinput", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"
```

- [ ] **Step 4: Write `packaging/install.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
WITH_UINPUT=0
[[ "${1:-}" == "--uinput" ]] && WITH_UINPUT=1

# 1. install the package for the current user (with the tray extra for PySide6)
if command -v pipx >/dev/null 2>&1; then
  pipx install --force --system-site-packages "$ROOT[tray]"
else
  pip install --user "$ROOT[tray]"
fi

# 2. systemd --user unit
mkdir -p "$HOME/.config/systemd/user"
install -m644 "$HERE/cortadod.service" "$HOME/.config/systemd/user/cortadod.service"
systemctl --user daemon-reload
systemctl --user enable --now cortadod.service

# 3. D-Bus session activation file (absolute path required)
mkdir -p "$HOME/.local/share/dbus-1/services"
cat > "$HOME/.local/share/dbus-1/services/org.cortado.Daemon.service" <<EOF
[D-BUS Service]
Name=org.cortado.Daemon
Exec=$HOME/.local/bin/cortadod
SystemdService=cortadod.service
EOF

# 4. tray autostart
mkdir -p "$HOME/.config/autostart"
install -m644 "$HERE/cortado-tray.desktop" "$HOME/.config/autostart/cortado-tray.desktop"

# 5. optional uinput access for level-2 injection
if [[ $WITH_UINPUT == 1 ]]; then
  # evdev compiles from sdist; needs python dev headers (e.g. sudo dnf install python3-devel)
  pipx inject cortado "evdev>=1.6" 2>/dev/null || pip install --user "evdev>=1.6"
  sudo install -m644 "$HERE/99-cortado-uinput.rules" /etc/udev/rules.d/99-cortado-uinput.rules
  sudo udevadm control --reload-rules
  sudo udevadm trigger
  sudo usermod -aG input "$USER"
  echo "Added $USER to 'input' group — log out and back in for uinput injection."
fi

echo "Cortado installed. Try: cortado on --for 1h"
```

- [ ] **Step 5: Make the installer executable and commit**

```bash
chmod +x packaging/install.sh
git add packaging/
git commit -m "Add systemd/udev/autostart packaging and installer"
```

---

## Task 15: README + integration smoke checklist

**Files:**
- Create: `cortado/README.md`

- [ ] **Step 1: Write `README.md`**

````markdown
# Cortado

Keep your Linux computer active while you're away. Built for Wayland + KDE Plasma
(portable-ready for other desktops).

## Install

```bash
./packaging/install.sh            # daemon + tray + CLI (no root)
./packaging/install.sh --uinput   # also enable level-2 input injection (needs sudo once)
```

## Use

```bash
cortado on                        # start with configured defaults
cortado on --mode both --for 2h   # inhibit + simulate for two hours
cortado on --mode sim --inject    # simulate, real uinput injection
cortado status                    # show state
cortado off                       # stop
cortado config set battery_floor 15
```

Modes: `inhibit` (block sleep/lock/screensaver), `sim` (fake presence — D-Bus idle
reset, or real uinput injection with `--inject`), `both`.

A session ends on: the duration timer, `cortado off`/tray Stop, low battery, or lid
close. The stop reason is shown by `cortado status`.

## Config — `~/.config/cortado/config.toml`

| Key | Default | Meaning |
|-----|---------|---------|
| `default_mode` | `inhibit` | mode used when none is given |
| `sim_method` | `dbus` | `dbus` \| `uinput` \| `auto` |
| `sim_interval` | `30` | seconds between sim pulses |
| `inject_key` | `KEY_F15` | uinput keypress |
| `battery_floor` | `20` | stop below this % on battery (0 disables) |
| `stop_on_lid_close` | `true` | stop when the lid closes |
````

- [ ] **Step 2: Run the integration smoke checklist (manual, on the KDE/Wayland machine)**

```bash
# Daemon up?
systemctl --user status cortadod.service       # active (running)

# Inhibit really blocks idle actions:
cortado on --mode inhibit
qdbus org.freedesktop.ScreenSaver /ScreenSaver GetSessionIdleTime  # stays low / lock won't trigger
cortado status                                 # ON  mode=inhibit
cortado off

# Sim level 1 (no root) resets idle:
cortado on --mode sim --for 2m
# observe screensaver/lock does not kick in for 2 minutes, then auto-stops
cortado status                                 # off (last stop: duration)

# Sim level 2 (after ./install.sh --uinput and re-login):
cortado on --mode sim --inject
# open a browser web app with an idle timeout; confirm it stays alive
cortado off

# Guards:
#  - unplug AC with battery below floor -> session stops (status: guard:battery)
#  - close the lid -> session stops (status: guard:lid)

# Tray: left-click toggles; menu shows mode/duration/inject/status; updates live.
```

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "Add README and integration smoke checklist"
```

---

## Done

All units are TDD-covered with fakes (`duration`, `config`, `platform`, `dbus`, `uinput`,
`inhibitor`, `simulator`, `guards`, `engine`, `service`, `cli`). The daemon wiring, tray,
and packaging are verified by the manual smoke checklist in Task 15. Backends sit behind
`Inhibitor`/`Simulator`/`Guard` interfaces with runtime detection, so non-KDE backends can
be added later without touching the engine, CLI, or tray.
