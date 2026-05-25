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
