"""Load/save Cortado config from ~/.config/cortado/config.toml."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

import tomli_w

DEFAULTS: dict = {
    "default_mode": "inhibit",   # inhibit | sim | both
    "sim_method": "auto",        # dbus | uinput | auto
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
