from cortado.cli.main import build_parser, cmd_config
from cortado.common import config


def test_parser_handles_on_with_active_and_duration():
    args = build_parser().parse_args(["on", "--active", "--for", "2h"])
    assert args.cmd == "on"
    assert args.active is True
    assert args.for_ == "2h"


def test_parser_on_defaults_to_not_active():
    args = build_parser().parse_args(["on"])
    assert args.active is False
    assert args.for_ is None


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


import types


async def test_cmd_on_rejects_bad_duration_without_connecting(capsys):
    from cortado.cli.main import cmd_on
    args = types.SimpleNamespace(for_="banana", active=False)
    rc = await cmd_on(args)
    assert rc == 2
    assert "invalid --for" in capsys.readouterr().err
