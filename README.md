# Cortado

Keep your Linux computer active while you're away. Built for Wayland + KDE Plasma
(portable-ready for other desktops).

## Install

```bash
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

A session ends on: the duration timer, `cortado off`/tray Stop, low battery, or lid
close. The stop reason is shown by `cortado status`.

## Config — `~/.config/cortado/config.toml`

| Key | Default | Meaning |
|-----|---------|---------|
| `default_mode` | `inhibit` | mode for a plain `cortado on` (`inhibit` \| `sim` \| `both`) |
| `sim_method` | `auto` | how "look active" works: `auto` \| `dbus` \| `uinput` |
| `sim_interval` | `30` | seconds between sim pulses |
| `inject_key` | `KEY_F15` | uinput keypress |
| `battery_floor` | `20` | stop below this % on battery (0 disables) |
| `stop_on_lid_close` | `true` | stop when the lid closes |

## Integration smoke checklist

Run these on the KDE/Wayland machine after `./packaging/install.sh`:

```bash
# Daemon up?
systemctl --user status cortadod.service       # active (running)

# Keep awake blocks idle actions:
cortado on
cortado status                                 # ON  keep-awake
cortado off

# Keep awake & look active, time-boxed:
cortado on --active --for 2m
# screensaver/lock stays away for 2 minutes, then auto-stops
cortado status                                 # off (last stop: duration)

# Real injection (after ./install.sh --uinput and re-login):
#   sim_method=auto uses uinput automatically; confirm an in-browser
#   web-app idle timeout stays alive while 'cortado on --active' runs.

# Guards:
#  - unplug AC with battery below floor -> session stops (status: guard:battery)
#  - close the lid -> session stops (status: guard:lid)

# Tray: left-click toggles; menu has "Keep awake" / "Keep awake & look active"
#       with quick durations; status updates live.
```

## Development

```bash
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## License

MIT
