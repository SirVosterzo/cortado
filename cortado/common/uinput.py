"""uinput device abstraction (filled in Task 6)."""
from __future__ import annotations

from abc import ABC, abstractmethod


class UInputDevice(ABC):
    @abstractmethod
    def tap_key(self, key_name: str) -> None: ...
    @abstractmethod
    def nudge_pointer(self) -> None: ...
    @abstractmethod
    def close(self) -> None: ...
