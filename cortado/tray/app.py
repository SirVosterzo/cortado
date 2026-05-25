"""PySide6 system-tray client for org.cortado.Daemon."""
from __future__ import annotations

import datetime
import sys

from PySide6.QtCore import QCoreApplication, QObject, SLOT, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from cortado.common import iface as I
from cortado.common.config import load_config
from cortado.common.duration import parse_duration

_QUICK = [("30 min", "30m"), ("1 hour", "1h"), ("2 hours", "2h"),
          ("Until I stop", "")]


class Tray(QObject):
    def __init__(self):
        super().__init__()
        self._bus = QDBusConnection.sessionBus()
        self._iface = QDBusInterface(I.BUS_NAME, I.OBJECT_PATH, I.INTERFACE, self._bus)
        self._active = False

        base_icon = QIcon.fromTheme("preferences-desktop-screensaver")
        self._icon_idle = base_icon
        self._icon_active = QIcon.fromTheme("media-playback-start", base_icon)
        self._icon = QSystemTrayIcon(self._icon_idle)
        self._status_action = QAction("…")
        self._status_action.setEnabled(False)
        self._build_menu()
        self._bus.connect(I.BUS_NAME, I.OBJECT_PATH, I.INTERFACE,
                          "StatusChanged", self, SLOT("_refresh()"))
        self._icon.activated.connect(self._on_activated)
        self._refresh()
        self._icon.show()

    def _build_menu(self):
        menu = QMenu()
        menu.addAction(self._status_action)
        menu.addSeparator()

        for label, mode in (("Inhibit", I.MODE_INHIBIT),
                            ("Simulate", I.MODE_SIM),
                            ("Both", I.MODE_BOTH)):
            sub = menu.addMenu(label)
            for qlabel, dur in _QUICK:
                act = sub.addAction(qlabel)
                act.triggered.connect(
                    lambda _checked=False, m=mode, d=dur: self._start(m, d))

        menu.addSeparator()
        self._inject_action = QAction("Inject real input")
        self._inject_action.setCheckable(True)
        self._inject_action.setChecked(load_config()["sim_method"] == "uinput")
        menu.addAction(self._inject_action)

        off = menu.addAction("Stop")
        off.triggered.connect(lambda: self._iface.call("Stop"))
        menu.addSeparator()
        quit_act = menu.addAction("Quit")
        quit_act.triggered.connect(QCoreApplication.quit)
        self._menu = menu
        self._icon.setContextMenu(menu)

    def _seconds(self, dur: str) -> int:
        if not dur:
            return 0
        return parse_duration(dur)

    def _start(self, mode: str, dur: str):
        reply = self._iface.call("Start", mode, self._seconds(dur),
                                 self._inject_action.isChecked())
        args = reply.arguments()
        if len(args) >= 2 and not args[0]:
            self._icon.showMessage("Cortado", f"Could not start: {args[1]}")

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:  # left click toggles
            if self._active:
                self._iface.call("Stop")
            else:
                self._start(load_config()["default_mode"], "")

    @Slot()
    def _refresh(self, *_):
        reply = self._iface.call("GetStatus")
        args = reply.arguments()
        if not args:
            self._status_action.setText("daemon unavailable")
            return
        active, mode, method, _started, ends, reason = args
        self._active = bool(active)
        self._icon.setIcon(self._icon_active if self._active else self._icon_idle)
        if active:
            ends_txt = (f" · until {datetime.datetime.fromtimestamp(ends):%H:%M}"
                        if ends else "")
            self._status_action.setText(f"ON — {mode}/{method}{ends_txt}")
        else:
            self._status_action.setText(
                f"off{f' (last: {reason})' if reason else ''}")


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _tray = Tray()
    sys.exit(app.exec())
