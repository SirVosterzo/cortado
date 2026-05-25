# Cortado — Design Spec

**Date:** 2026-05-25
**Status:** Approved for planning
**Target platform:** Linux, Wayland + KDE Plasma (developed/tested on Nobara Linux)

## 1. Purpose

Cortado keeps the computer "active" while the user is away. It serves two distinct,
user-switchable needs:

1. **Inhibit** — stop the OS from sleeping, suspending, dimming, locking, or starting
   the screensaver (like `caffeine`/`caffeinate`).
2. **Simulate presence** — fake user activity so that *application-level* idle detection
   (chat presence, in-page web timeouts, screensavers that ignore inhibitors) also sees
   the user as present.

Both are available and switchable at runtime; a session runs one mode at a time.

## 2. Platform constraints

- The target session is **Wayland + KDE Plasma**. Wayland deliberately blocks the X11
  input-faking tricks (`xdotool`/XTEST), so input simulation must use either D-Bus idle
  resets or kernel-level `/dev/uinput` injection.
- None of `ydotool`/`dotool`/`wtype`/`xdotool` are assumed installed; Cortado does not
  depend on them.
- OS inhibition is clean on this stack via freedesktop D-Bus interfaces — no root needed.

## 3. Stack

- **Python 3.11+**
- **PySide6** for the tray (matches the existing perfmode-indicator app).
- **`dbus-fast`** (asyncio) for the headless daemon and the CLI client.
- **PySide6 QtDBus** for the tray client (keeps the tray on one toolkit; the daemon
  stays Qt-free).
- **`python-evdev`** (`UInput`) for level-2 input injection.
- **TOML** config (`tomllib` to read; `tomli-w` or equivalent to write).
- **systemd `--user`** unit for the daemon; udev rule for optional uinput access.

The headless daemon (`cortadod`) never imports Qt, so it is runnable and testable
without a GUI.

All D-Bus and `/dev/uinput` access goes through thin injectable client abstractions
(`common/dbus.py`, `common/uinput.py`) so every backend can be unit-tested with a fake,
no live desktop required.

## 4. Architecture

**Process model: user daemon + thin clients (Approach A).**

A `systemd --user` service `cortadod` is the **single source of truth**. It holds the
inhibitor locks, runs the simulate loop, owns the duration timer and the safety guards,
and exposes a session-bus API. The CLI and the PySide6 tray are both thin clients that
call the API and reflect live status. There is no root daemon; the only step that needs
sudo is installing the optional udev rule for level-2 injection.

```
            ┌────────────┐        ┌────────────┐
            │   CLI      │        │   Tray     │
            │ (dbus-fast)│        │ (QtDBus)   │
            └─────┬──────┘        └─────┬──────┘
                  │   session bus: org.cortado.Daemon
                  │   Start / Stop / GetStatus / StatusChanged
                  └───────────┬───────────────┘
                              ▼
                        ┌───────────┐
                        │  service  │  (dbus-fast)
                        └─────┬─────┘
                              ▼
                        ┌───────────┐
                        │  engine   │  single source of truth
                        └─┬───┬───┬─┘
                ┌─────────┘   │   └─────────┐
                ▼             ▼             ▼
          ┌──────────┐  ┌──────────┐  ┌──────────┐
          │inhibitor │  │simulator │  │  guards  │
          └──────────┘  └──────────┘  └──────────┘
```

### 4.1 Component breakdown

Each unit has one job and a clear interface:

| Unit | Responsibility | Depends on |
|------|---------------|------------|
| `inhibitor` | Acquire/release freedesktop inhibitor locks | `org.freedesktop.ScreenSaver`, `org.freedesktop.PowerManagement` D-Bus |
| `simulator` | Fake presence behind one interface; two strategies | ScreenSaver D-Bus / `/dev/uinput` |
| `guards` | Watch battery % and lid state; emit "should-stop" events | UPower / logind D-Bus |
| `engine` | Single source of truth: drive inhibitor/simulator for a requested mode, arm timer + guards, hold state | the three above |
| `service` | Expose `org.cortado.Daemon` over the session bus | engine, dbus-fast |
| `cli` | Thin client → service | dbus-fast |
| `tray` | PySide6 tray, thin client → service, live status via signal | PySide6 + QtDBus |
| `config` | TOML load/save + defaults | tomllib |

### 4.2 Repository layout

```
cortado/
  pyproject.toml
  cortado/
    __init__.py
    daemon/
      __init__.py
      engine.py        # session orchestration, single source of truth
      inhibitor.py     # freedesktop inhibit acquire/release
      simulator.py     # Strategy: DBusIdleReset, UinputInjector
      guards.py        # battery + lid watchers
      service.py       # dbus-fast: exposes org.cortado.Daemon
      main.py          # asyncio entrypoint -> cortadod
    cli/
      __init__.py
      main.py          # `cortado` entrypoint, dbus client
    tray/
      __init__.py
      app.py           # PySide6 tray + QtDBus client
    daemon/
      platform.py      # runtime DE/init/session detection -> backend selection
    common/
      config.py        # TOML load/save, defaults
      duration.py      # parse "90m" / "2h30m" / "18:00" -> seconds
      dbus.py          # injectable D-Bus client abstraction (Live + Fake)
      uinput.py        # injectable uinput device abstraction (Evdev + Fake)
      iface.py         # shared constants: bus name, object path, modes
  packaging/
    cortadod.service        # systemd --user
    cortado-tray.desktop    # autostart
    99-cortado-uinput.rules # udev rule (optional escalation)
    install.sh
  tests/
  docs/
```

### 4.3 Portability strategy — portable-ready, KDE-first

Cortado is built and validated for **KDE + Wayland + systemd** (the developer's machine),
but structured so other backends drop in later without rework:

- **Backend interfaces.** `inhibitor`, `simulator`, and `guards` are defined as small ABCs
  / Protocols. The KDE/freedesktop implementations are written now; future backends
  (logind-only inhibit, GNOME/XFCE idle reset, sysfs guards, wlroots idle-inhibit,
  non-systemd packaging) are additional classes behind the same interfaces.
- **Runtime detection.** `daemon/platform.py` inspects `XDG_CURRENT_DESKTOP`,
  `XDG_SESSION_TYPE`, and systemd availability, then selects backends. For now it returns
  the KDE/Wayland set; on an unrecognized environment it logs a clear warning and still
  attempts the freedesktop-standard backends, so it degrades rather than crashes.
- **Universal layer already present.** `UinputInjector` (kernel `/dev/uinput`) is
  DE- and display-server-agnostic and works everywhere with the udev rule; it is the
  portable fallback for simulate. Guards can later read sysfs for a no-D-Bus fallback.

Portability matrix (what works where today vs. deferred):

| Capability | KDE/Wayland (now) | Other mainstream (deferred backend) |
|-----------|-------------------|-------------------------------------|
| Inhibit (lock/idle/sleep) | ScreenSaver + PowerManagement | logind `Inhibit`, GNOME SessionManager |
| Sim level 1 (idle reset) | ScreenSaver.SimulateUserActivity | GNOME/XFCE variants; wlroots idle-inhibit |
| Sim level 2 (uinput) | works | works (universal) |
| Battery/lid guards | UPower + logind | sysfs fallback |
| Daemon packaging | systemd `--user` | OpenRC/runit units |

## 5. Behavior — modes

A session runs exactly one mode at a time. Default mode is `inhibit`.

### 5.1 `inhibit`
Acquire freedesktop inhibitor locks → blocks screensaver, screen lock, display
dimming/DPMS, and *idle-driven* suspend. Deliberately does **not** block lid-close
suspend — that is a safety exit (see §6). Lightest mode; fakes nothing.

Implementation: `org.freedesktop.ScreenSaver.Inhibit` + `org.freedesktop.PowerManagement.Inhibit`
(KDE supports both); release the cookies on stop.

### 5.2 `sim` (simulate presence — layered)

- **Level 1 (default, no root): `DBusIdleReset`.** Every `sim_interval` seconds, call
  `org.freedesktop.ScreenSaver.SimulateUserActivity`. Resets the desktop idle timer →
  beats screensaver/lock and desktop apps that query system idle. Does **not** reset
  in-page browser web-app timeouts.
- **Level 2 (escalation, needs uinput): `UinputInjector`.** Emit a harmless event —
  default an **F15 keypress** (`KEY_F15`), with an optional 1px relative mouse move that
  immediately returns. Beats everything including in-browser web-app timeouts. Requested
  per session (`--inject`) or via config. If the udev rule / permission is missing, the
  daemon returns a clear "run the install step for the udev rule" error rather than
  failing silently.

Method selection via `sim_method` config: `dbus` | `uinput` | `auto` (`auto` uses dbus
but allows per-session escalation to uinput when requested).

### 5.3 `both`
Acquire inhibitor locks *and* run the simulate loop — belt-and-suspenders: OS covered by
inhibit, applications covered by sim.

## 6. End conditions & safety guards

The engine evaluates all active end conditions; the **first to trip** stops the session,
releases every inhibitor lock, stops the simulate loop, and records a stop reason. The
stop reason is surfaced via `GetStatus` and `StatusChanged` so a session that ends on its
own is never a mystery. Guards are **polled** on a fixed interval (default 5s) rather than
signal-subscribed — simpler, robust, and trivially testable, with a sysfs fallback path
available later.

- **Duration** — optional per-session timer (`--for`). Accepts `90m`, `2h`, `2h30m`, or an
  absolute time like `18:00`.
- **Manual** — tray toggle or CLI `off`.
- **Low battery** — UPower watch; stop when battery is below `battery_floor` (default 20%)
  **and** the machine is on battery (ignored on AC). `battery_floor = 0` disables.
- **Lid close** — logind/UPower `LidIsClosed` watch; stop immediately so a closed laptop
  cannot stay awake and overheat in a bag. Pairs deliberately with `inhibit` not blocking
  lid-close suspend.

Note: the "auto-stop when the user returns" behavior was considered and **excluded** —
reliably distinguishing the user's real input from Cortado's own faked input on Wayland is
not worth the complexity. Sessions end only via the conditions above.

## 7. Control surfaces

### 7.1 CLI (`cortado`, thin client over D-Bus)

```
cortado on [--mode inhibit|sim|both] [--for 2h] [--inject]   # start a session
cortado off                                                   # stop
cortado status [--json]                                       # active? mode? ends-at? last-stop-reason
cortado config get|set <key> <value>                          # edit TOML defaults
```

`on` with no flags uses configured defaults. `--for` accepts `90m`, `2h`, `2h30m`, or an
absolute `18:00`.

### 7.2 Tray (PySide6, autostarted)

- Icon reflects state (idle vs active, with a mode glyph), in the style of perfmode-indicator.
- Left-click toggles on/off using defaults.
- Context menu: mode selection, quick durations (30m / 1h / 2h / until I stop), an
  "inject input" toggle, a status line (mode + time remaining + why it last stopped), and
  Quit.
- Live updates via the `StatusChanged` signal — no polling.

## 8. D-Bus interface — `org.cortado.Daemon`

- **Methods**
  - `Start(mode: s, duration_secs: u, inject: b) -> (ok: b, error: s)`
  - `Stop() -> (ok: b)`
  - `GetStatus() -> (active: b, mode: s, method: s, started_at: x, ends_at: x, last_stop_reason: s)`
- **Signals**
  - `StatusChanged(active: b, mode: s, ...)` — emitted on every state transition.

The service is D-Bus activatable so clients can start the daemon on demand.

## 9. Config — `~/.config/cortado/config.toml`

```toml
default_mode  = "inhibit"   # inhibit | sim | both
sim_method    = "dbus"      # dbus | uinput | auto
sim_interval  = 30          # seconds between sim pulses
inject_key    = "KEY_F15"   # uinput level-2 keypress
battery_floor = 20          # percent; 0 disables
stop_on_lid_close = true
```

## 10. Packaging (`packaging/`)

- `cortadod.service` — `systemd --user` unit for the daemon (D-Bus activatable).
- `cortado-tray.desktop` — autostart entry for the tray.
- `99-cortado-uinput.rules` — udev rule granting the user's group access to `/dev/uinput`
  (the only step needing sudo, and only required for level-2 injection).
- `install.sh` — installs the package (pipx), drops the user units/autostart, and
  optionally installs the udev rule.

## 11. Testing

- **Unit tests** for the pure units (`inhibitor`, both `simulator` strategies, `guards`,
  `engine`, `config`) with a faked D-Bus/uinput layer behind their interfaces — no live
  desktop required.
- **Integration smoke checks** (manual or marked) for the real D-Bus inhibit/idle-reset
  calls and actual uinput injection, since those cannot be fully faked.

## 12. Out of scope (YAGNI)

- Auto-stop on user return (input-origin detection on Wayland).
- Global hotkey control.
- **Implementing** non-KDE backends (GNOME/XFCE/wlroots idle reset, logind-only inhibit,
  sysfs guards) and non-systemd packaging (OpenRC/runit). The interfaces and detection
  seam for these are in scope (portable-ready); the concrete backends are deferred.
  KDE/Wayland/systemd is the only validated target for v1.
- Distro packaging (RPM/Flatpak) — install via script + pipx for now.
