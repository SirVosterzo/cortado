# Cortado

[![CI](https://github.com/claudio-lavacca/cortado/actions/workflows/ci.yml/badge.svg)](https://github.com/claudio-lavacca/cortado/actions/workflows/ci.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

Keep your Linux computer active while you're away — a small daemon + tray + CLI for
Wayland / KDE Plasma. Two everyday modes: **keep awake** (block sleep / lock /
screensaver) and **keep awake & look active** (also fake presence so chat "Away" status
and in-browser idle timeouts think you're still at the keyboard).

## Requirements

- Linux with a **systemd** user session
- **Wayland + KDE Plasma** — the validated target. Cortado is built on
  freedesktop-standard interfaces, so other desktops may work but aren't tested yet.
- **Python 3.11+**
- For the tray: **PySide6** (Qt for Python)
- Optional, for level-2 input injection: **python-evdev** + write access to `/dev/uinput`

## Install

```bash
git clone https://github.com/claudio-lavacca/cortado.git
cd cortado
./packaging/install.sh            # daemon + tray + CLI (no root)
./packaging/install.sh --uinput   # also enable real input injection (needs sudo once)
```

## Use

```bash
cortado on                        # keep awake (block sleep/lock/screensaver)
cortado on --active               # also look active to apps (chat status, web timeouts)
cortado on --active --for 2h      # ...for two hours, then auto-stop
cortado status                    # show state
cortado off                       # stop
cortado config set battery_floor 15
```

Two everyday choices:

- **keep awake** (`cortado on`) — asks the system not to sleep, lock, dim, or screensave.
- **keep awake & look active** (`cortado on --active`) — also fakes presence so app-level
  idle detection (Teams/Slack "Away", in-browser timeouts) sees you as present. It picks
  the strongest method available automatically: real uinput injection if `/dev/uinput` is
  accessible (after `install.sh --uinput`), otherwise a no-root D-Bus idle reset.

A session ends on: the duration timer, `cortado off` / tray Stop, low battery, or lid
close. The stop reason is shown by `cortado status` and the tray.

The tray icon shows the time left while active (e.g. `45m`, `1h`, or `∞` for no timer);
left-click toggles, and the menu offers preset durations plus a custom entry.

## How it works

- **keep awake** acquires freedesktop inhibitor locks (`org.freedesktop.ScreenSaver` +
  `org.freedesktop.PowerManagement`) so the desktop won't idle, lock, dim, or auto-sleep.
- **look active** additionally simulates presence: a no-root D-Bus "reset idle timer"
  pulse, or — when `/dev/uinput` is available — a harmless real keypress (F15) that even
  defeats in-browser idle timeouts.
- A **`cortadod`** systemd `--user` daemon is the single source of truth and exposes
  `org.cortado.Daemon` on the session bus; `cortado` (CLI) and `cortado-tray` are thin
  D-Bus clients. Backends sit behind small interfaces with runtime detection, so non-KDE
  backends can be added without touching the engine.

## Config — `~/.config/cortado/config.toml`

| Key | Default | Meaning |
|-----|---------|---------|
| `default_mode` | `inhibit` | mode for a plain `cortado on` (`inhibit` \| `sim` \| `both`) |
| `sim_method` | `auto` | how "look active" works: `auto` \| `dbus` \| `uinput` |
| `sim_interval` | `30` | seconds between sim pulses |
| `inject_key` | `KEY_F15` | uinput keypress |
| `battery_floor` | `20` | stop below this % on battery (0 disables) |
| `stop_on_lid_close` | `true` | stop when the lid closes |

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). Quick start:

```bash
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

Design notes live in [`docs/DESIGN.md`](docs/DESIGN.md).

## License

[GPL-3.0-or-later](LICENSE) © 2026 Claudio Lavacca
