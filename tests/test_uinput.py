import pytest
from tests.fakes import FakeUInput
from cortado.common import uinput


def test_fake_records_taps_and_close():
    dev = FakeUInput()
    dev.tap_key("KEY_F15")
    dev.nudge_pointer()
    dev.close()
    assert dev.taps == ["KEY_F15"]
    assert dev.nudges == 1
    assert dev.closed is True


def test_open_uinput_raises_helpful_error_when_not_writable(monkeypatch):
    monkeypatch.setattr(uinput.os, "access", lambda path, mode: False)
    with pytest.raises(PermissionError) as exc:
        uinput.open_uinput()
    assert "udev rule" in str(exc.value)


def test_uinput_available_reflects_os_access(monkeypatch):
    monkeypatch.setattr(uinput.os, "access", lambda path, mode: True)
    assert uinput.uinput_available() is True
    monkeypatch.setattr(uinput.os, "access", lambda path, mode: False)
    assert uinput.uinput_available() is False
