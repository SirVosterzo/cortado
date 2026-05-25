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

## Integration smoke checklist

Run these on the KDE/Wayland machine after `./packaging/install.sh`:

```bash
# Daemon up?
systemctl --user status cortadod.service       # active (running)

# Inhibit really blocks idle actions:
cortado on --mode inhibit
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

## Development

```bash
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## License

MIT
