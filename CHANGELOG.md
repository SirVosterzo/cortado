# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-05-25

Initial release.

### Added
- `cortadod` systemd `--user` daemon exposing `org.cortado.Daemon` (Start / Stop /
  GetStatus / StatusChanged) as the single source of truth.
- `cortado` CLI: `on` (keep awake), `on --active` (keep awake & look active), `off`,
  `status` (with `--json`), and `config get/set`.
- `cortado-tray` PySide6 tray: flat menu with an "Also look active" toggle and a
  "Start for" submenu of preset durations plus a custom-duration dialog; a live icon that
  renders the remaining time (`45m` / `1h` / `∞`).
- Keep-awake via freedesktop `ScreenSaver` + `PowerManagement` inhibitor locks.
- Look-active via a layered simulator: no-root D-Bus idle reset, or real `uinput`
  injection when `/dev/uinput` is available (`sim_method = auto` chooses automatically).
- Safety guards: stop on duration timer, manual stop, low battery, or lid close — each
  with a reported stop reason.
- TOML configuration at `~/.config/cortado/config.toml`.
- Packaging: systemd user unit, tray autostart, optional udev rule, and `install.sh`.

[Unreleased]: https://github.com/claudio-lavacca/cortado/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/claudio-lavacca/cortado/releases/tag/v0.1.0
