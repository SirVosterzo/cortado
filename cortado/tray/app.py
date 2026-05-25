"""PySide6 system-tray client for org.cortado.Daemon."""
from __future__ import annotations

import sys
import time

from PySide6.QtCore import QCoreApplication, QObject, Qt, QTimer, SLOT, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PySide6.QtGui import QAction, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QSystemTrayIcon

from cortado.common import iface as I
from cortado.common.config import load_config
from cortado.common.duration import parse_duration
from cortado.tray.format import PRESETS, icon_time_text, menu_time_text


class StayOpenMenu(QMenu):
    """A QMenu that stays open when a checkable action is clicked, so toggles
    like 'Also look active' can be flipped without dismissing the menu."""

    def mouseReleaseEvent(self, event):
        action = self.activeAction()
        if action is not None and action.isCheckable() and action.isEnabled():
            action.trigger()  # toggle the checkbox but keep the menu open
            return
        super().mouseReleaseEvent(event)


class Tray(QObject):
    def __init__(self):
        super().__init__()
        self._bus = QDBusConnection.sessionBus()
        self._iface = QDBusInterface(I.BUS_NAME, I.OBJECT_PATH, I.INTERFACE, self._bus)
        # cached daemon state
        self._active = False
        self._mode = ""
        self._ends_at = 0
        self._last_reason = ""
        self._icon_text = None  # last text rendered into the icon

        self._idle_icon = QIcon.fromTheme("preferences-desktop-screensaver")
        self._tray = QSystemTrayIcon(self._idle_icon)

        self._status_action = QAction("…")
        self._status_action.setEnabled(False)
        self._active_action = QAction("Also look active")
        self._active_action.setCheckable(True)
        self._active_action.setChecked(load_config()["default_mode"] == I.MODE_BOTH)
        self._stop_action = QAction("Stop")
        self._stop_action.triggered.connect(lambda: self._iface.call("Stop"))
        self._build_menu()

        self._bus.connect(I.BUS_NAME, I.OBJECT_PATH, I.INTERFACE,
                          "StatusChanged", self, SLOT("_refresh()"))
        self._tray.activated.connect(self._on_activated)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        self._refresh()
        self._tray.show()

    # ---- menu ----------------------------------------------------------
    def _build_menu(self):
        menu = StayOpenMenu()
        menu.addAction(self._status_action)
        menu.addSeparator()
        menu.addAction(self._active_action)

        start_menu = menu.addMenu("Start for")
        for qlabel, dur in PRESETS:
            act = start_menu.addAction(qlabel)
            act.triggered.connect(lambda _checked=False, d=dur: self._start_chosen(d))
        start_menu.addSeparator()
        custom = start_menu.addAction("Custom…")
        custom.triggered.connect(lambda _checked=False: self._start_custom())

        menu.addSeparator()
        menu.addAction(self._stop_action)
        menu.addSeparator()
        quit_act = menu.addAction("Quit")
        quit_act.triggered.connect(QCoreApplication.quit)
        self._menu = menu
        self._tray.setContextMenu(menu)

    def _selected_mode(self) -> str:
        return I.MODE_BOTH if self._active_action.isChecked() else I.MODE_INHIBIT

    def _seconds(self, dur: str) -> int:
        return parse_duration(dur) if dur else 0

    def _start_chosen(self, dur: str):
        self._do_start(self._selected_mode(), self._seconds(dur))

    def _start_custom(self):
        text, ok = QInputDialog.getText(
            None, "Cortado", "Keep active for (e.g. 90m, 2h, 2h30m, 18:00):")
        if not ok or not text.strip():
            return
        try:
            secs = parse_duration(text.strip())
        except ValueError as e:
            self._tray.showMessage("Cortado", f"Invalid duration: {e}")
            return
        self._do_start(self._selected_mode(), secs)

    def _do_start(self, mode: str, secs: int):
        reply = self._iface.call("Start", mode, secs, False)
        if reply.type() == QDBusMessage.MessageType.ErrorMessage:
            self._tray.showMessage("Cortado", f"Could not start: {reply.errorMessage()}")
            return
        args = reply.arguments()
        if len(args) >= 2 and not args[0]:
            self._tray.showMessage("Cortado", f"Could not start: {args[1]}")

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:  # left click toggles
            if self._active:
                self._iface.call("Stop")
            else:
                self._do_start(self._selected_mode(), 0)

    # ---- live display --------------------------------------------------
    @Slot()
    def _refresh(self, *_):
        reply = self._iface.call("GetStatus")
        args = reply.arguments()
        if not args:
            self._active = False
            self._status_action.setText("daemon unavailable")
            self._stop_action.setEnabled(False)
            self._tray.setIcon(self._idle_icon)
            self._icon_text = None
            return
        active, mode, _method, _started, ends, reason = args
        self._active = bool(active)
        self._mode = mode
        self._ends_at = int(ends)
        self._last_reason = reason
        self._stop_action.setEnabled(self._active)
        self._update_display()

    def _tick(self):
        if self._active:
            self._update_display()

    def _update_display(self):
        now = int(time.time())
        if self._active:
            label = I.MODE_LABELS.get(self._mode, self._mode)
            self._status_action.setText(
                f"ON · {label} · {menu_time_text(self._ends_at, now)}")
            text = icon_time_text(self._ends_at, now)
            if text != self._icon_text:
                self._icon_text = text
                self._tray.setIcon(self._render_icon(text))
        else:
            tail = f" (last: {self._last_reason})" if self._last_reason else ""
            self._status_action.setText(f"off{tail}")
            if self._icon_text is not None:
                self._icon_text = None
                self._tray.setIcon(self._idle_icon)

    def _render_icon(self, text: str) -> QIcon:
        size = 64
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QApplication.palette().windowText().color())
        font = QFont()
        font.setBold(True)
        font.setPixelSize(int(size * (0.62 if len(text) <= 2 else 0.42)))
        painter.setFont(font)
        painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, text)
        painter.end()
        return QIcon(pix)


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _tray = Tray()
    sys.exit(app.exec())
