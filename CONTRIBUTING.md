# Contributing to Cortado

Thanks for your interest! Cortado is a small Python project; contributions, bug reports,
and ideas are welcome.

## Development setup

```bash
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

`--system-site-packages` lets the tray reuse a distro-provided PySide6. PySide6 (`[tray]`)
and python-evdev (`[uinput]`) are **optional extras** — they're imported lazily and the
unit tests don't need them, so the core install and the test suite stay light.

Run the components from the venv during development (so you don't disturb the installed
copies):

```bash
.venv/bin/cortadod      # the daemon (needs a session D-Bus; Ctrl-C to stop)
.venv/bin/cortado on    # the CLI
.venv/bin/cortado-tray  # the tray
```

## Project layout

```
cortado/
  common/   iface (D-Bus constants), config, duration, dbus + uinput abstractions
  daemon/   engine (single source of truth), inhibitor, simulator, guards,
            service (org.cortado.Daemon), platform detection, main (cortadod)
  cli/      the `cortado` CLI (thin D-Bus client)
  tray/     PySide6 tray + pure formatting helpers
packaging/  systemd --user unit, autostart, udev rule, install.sh
tests/      unit tests with injectable fakes (no live desktop needed)
docs/       design notes
```

The headless daemon never imports Qt. All D-Bus and `/dev/uinput` access goes through
injectable abstractions (`common/dbus.py`, `common/uinput.py`) so backends are unit-tested
with fakes — see `tests/fakes.py`.

## Tests

- Please add or update tests for any behavior change. The pure units (config, duration,
  inhibitor, simulator, guards, engine, service, tray formatters) are all unit-tested with
  fakes; aim to keep them that way.
- The GUI tray (`cortado/tray/app.py`) and the daemon wiring (`cortado/daemon/main.py`)
  are verified by the manual smoke checklist below, not unit tests.
- Run the full suite with `pytest -q` before opening a PR.

## Manual smoke checklist

Run on a KDE/Wayland machine after `./packaging/install.sh`:

```bash
systemctl --user status cortadod.service       # active (running)

cortado on
cortado status                                 # ON  keep-awake
cortado off

cortado on --active --for 2m
# screensaver/lock stays away for 2 minutes, then auto-stops
cortado status                                 # off (last stop: duration)

# Guards:
#  - unplug AC with battery below floor -> stops (status: guard:battery)
#  - close the lid                      -> stops (status: guard:lid)

# Tray: left-click toggles; menu = "Also look active" + "Start for" presets +
#       Custom…; the icon shows the remaining time and updates live.
```

## Pull requests

- Branch off `master`, keep changes focused, and write clear commit messages.
- Make sure `pytest -q` passes.
- Describe what you changed and how you verified it (include smoke-test results for tray or
  daemon changes).

## License

By contributing, you agree that your contributions are licensed under the project's
[GPL-3.0-or-later](LICENSE) license.
