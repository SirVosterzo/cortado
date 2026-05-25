# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Cortado keeps a Linux machine "active" while the user is away. Two modes: **inhibit**
(block sleep/lock/dim/screensaver via freedesktop locks) and **sim** (fake user presence so
*application-level* idle detection — chat "Away", in-browser timeouts — also sees activity);
`both` does both. Target/validated platform is Wayland + KDE Plasma + systemd; other desktops
are structured for but not implemented.

## Commands

```bash
# Dev setup — --system-site-packages lets the tray reuse a distro PySide6
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e ".[dev]"

pytest -q                          # full suite (must pass before a PR)
pytest -q tests/test_engine.py     # one file
pytest -q tests/test_engine.py::test_name   # one test

# Run the components from the venv during dev (don't disturb installed copies)
.venv/bin/cortadod                 # the daemon (needs a session D-Bus; Ctrl-C to stop)
.venv/bin/cortado on               # the CLI
.venv/bin/cortado-tray             # the tray
```

CI (`.github/workflows/ci.yml`) runs `pytest -q` on Python 3.11/3.12/3.13. PySide6 (`[tray]`)
and evdev (`[uinput]`) are **optional extras, imported lazily**; the core install and the test
suite do not need them. Default branch is `master`.

## Architecture: user daemon + thin clients

`cortadod` (systemd `--user`) is the **single source of truth**. It holds inhibitor locks,
runs the sim loop, owns the duration timer and safety guards, and exposes `org.cortado.Daemon`
on the session bus. The `cortado` CLI (dbus-fast) and `cortado-tray` (PySide6 QtDBus) are thin
clients that call the API and reflect status.

Request flow: `cli`/`tray` → `service` (D-Bus surface) → `engine` (orchestration) → three
backends: `inhibitor`, `simulator`, `guards`. `daemon/main.py` is the only place that wires
real backends together; `engine` receives them by injection.

Layout (`cortado/`): `daemon/` (engine, inhibitor, simulator, guards, service, platform, main),
`cli/` (`cortado`), `tray/` (PySide6 + pure `format.py`), `common/` (iface constants, config,
duration, dbus/uinput abstractions).

## Conventions that matter here

- **The headless daemon never imports Qt.** Keep `daemon/` and `common/` Qt-free so the daemon
  runs and tests without a GUI. Qt lives only in `tray/`.
- **All D-Bus and `/dev/uinput` access goes through injectable abstractions** in
  `common/dbus.py` and `common/uinput.py` (a `Live*` and a `Fake*` of each). Unit tests use
  the fakes in `tests/fakes.py` — no live desktop required. Add behavior behind these seams,
  not with direct bus calls, so it stays testable.
- **Backends are ABCs/Protocols, KDE-first but portable-ready.** `simulator.py` is a Strategy
  (`DBusIdleReset` level-1 no-root, `UinputInjector` level-2). `platform.detect()` inspects
  `XDG_CURRENT_DESKTOP`/`XDG_SESSION_TYPE`/systemd and picks backends; an unknown environment
  warns and still attempts freedesktop-standard backends rather than crashing. Adding a
  GNOME/wlroots/logind backend = a new class behind the same interface, not core changes.
- **`service.py`: dbus-fast's `@method` decorator makes the wrapped call return `None`.** So the
  real logic lives in plain `_start`/`_stop`/`_status` helpers (unit-tested directly); the
  decorated `Start`/`Stop`/`GetStatus` are thin delegators dbus-fast dispatches to.
- **`Start` uses int32 (`"i"`), not uint32, for `duration_secs`** — QtDBus marshals a plain int
  as int32, so a uint32 signature would reject the tray's calls. Negatives are clamped to 0 in
  `_start`.
- **Guards are polled (default 5s), not signal-subscribed** — simpler and trivially testable.
  The engine evaluates all end conditions; the first to trip stops the session and records a
  stop reason (`duration`, `manual`, `guard:battery`, `guard:lid`), surfaced via
  `GetStatus`/`StatusChanged` so a self-ending session is never a mystery.

## Tests

Add/update tests for any behavior change. The pure units (config, duration, inhibitor,
simulator, guards, engine, service, tray formatters) are unit-tested with fakes — keep them
that way. The GUI tray (`tray/app.py`) and daemon wiring (`daemon/main.py`) are *not* unit
tested; verify them with the manual smoke checklist in `CONTRIBUTING.md` on a KDE/Wayland
machine and report results in the PR.

## Reference docs

`docs/DESIGN.md` is the approved design spec (modes, D-Bus interface, portability matrix,
explicit out-of-scope/YAGNI list). `CONTRIBUTING.md` has the smoke checklist. `README.md` has
the config-key table (`~/.config/cortado/config.toml`).
