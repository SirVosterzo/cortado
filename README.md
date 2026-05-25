# Cortado

[![CI](https://github.com/claudio-lavacca/cortado/actions/workflows/ci.yml/badge.svg)](https://github.com/claudio-lavacca/cortado/actions/workflows/ci.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

Keep your Linux computer active while you're away. Cortado is a small daemon, tray, and
CLI for Wayland / KDE Plasma with two modes: **keep awake** (block sleep, lock, and the
screensaver), and **keep awake & look active**, which also fakes presence so a chat "Away"
status or an in-browser idle timeout still thinks you're at the keyboard.

## Requirements

- Linux with a systemd user session
- Wayland + KDE Plasma. That's the only setup it's been tested on; it uses
  freedesktop-standard interfaces, so other desktops may work too.
- Python 3.11+
- PySide6 for the tray
- Optional, for level-2 input injection: python-evdev and write access to `/dev/uinput`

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

What the two commands do:

- `cortado on` keeps the machine awake by asking the system not to sleep, lock, dim, or
  screensave.
- `cortado on --active` also fakes activity, so app-level idle detection (Teams/Slack
  "Away", in-browser timeouts) sees you as present. It picks the best available method on
  its own: real uinput injection when `/dev/uinput` is writable (after
  `install.sh --uinput`), otherwise a no-root D-Bus idle reset.

A session ends on the duration timer, `cortado off` or tray Stop, low battery, or a closed
lid. Both `cortado status` and the tray show why it stopped.

While a session is active, the tray icon shows the time left (`45m`, `1h`, or `∞` when
there's no timer). Left-click toggles it on and off, and the menu has preset durations plus
a custom entry.

## How it works

- Keep awake takes freedesktop inhibitor locks (`org.freedesktop.ScreenSaver` and
  `org.freedesktop.PowerManagement`), so the desktop won't idle, lock, dim, or auto-sleep.
- Look active adds simulated presence on top: a no-root D-Bus "reset idle timer" pulse, or
  a harmless F15 keypress through `/dev/uinput` when it's available, which beats even
  in-browser timeouts.
- The `cortadod` systemd `--user` daemon owns the state and exposes `org.cortado.Daemon` on
  the session bus; `cortado` and `cortado-tray` are thin clients over it. Backends are
  pluggable, so other desktops can be supported later without changing the core.

## Config (`~/.config/cortado/config.toml`)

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
