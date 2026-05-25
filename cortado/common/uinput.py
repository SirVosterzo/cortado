"""Injectable uinput device abstraction for level-2 input injection."""
from __future__ import annotations

import os
from abc import ABC, abstractmethod


class UInputDevice(ABC):
    @abstractmethod
    def tap_key(self, key_name: str) -> None: ...
    @abstractmethod
    def nudge_pointer(self) -> None: ...
    @abstractmethod
    def close(self) -> None: ...


class EvdevUInput(UInputDevice):
    """Real /dev/uinput device via python-evdev."""

    def __init__(self):
        from evdev import ecodes, UInput
        self._ecodes = ecodes
        caps = {
            ecodes.EV_KEY: [ecodes.KEY_F13, ecodes.KEY_F14, ecodes.KEY_F15],
            ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y],
        }
        self._ui = UInput(caps, name="cortado-virtual-input")

    def tap_key(self, key_name: str) -> None:
        code = getattr(self._ecodes, key_name)
        self._ui.write(self._ecodes.EV_KEY, code, 1)
        self._ui.syn()
        self._ui.write(self._ecodes.EV_KEY, code, 0)
        self._ui.syn()

    def nudge_pointer(self) -> None:
        self._ui.write(self._ecodes.EV_REL, self._ecodes.REL_X, 1)
        self._ui.syn()
        self._ui.write(self._ecodes.EV_REL, self._ecodes.REL_X, -1)
        self._ui.syn()

    def close(self) -> None:
        self._ui.close()


def open_uinput() -> UInputDevice:
    """Open a real uinput device or raise PermissionError with guidance."""
    if not os.access("/dev/uinput", os.W_OK):
        raise PermissionError(
            "/dev/uinput is not writable. Install the udev rule "
            "(packaging/99-cortado-uinput.rules) via './packaging/install.sh "
            "--uinput' and re-log.")
    return EvdevUInput()


def uinput_available() -> bool:
    """True if /dev/uinput is writable (level-2 injection is possible)."""
    return os.access("/dev/uinput", os.W_OK)
