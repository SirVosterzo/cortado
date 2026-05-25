from cortado.daemon import platform


def test_detect_reads_env_and_systemd(monkeypatch):
    monkeypatch.setattr(platform.shutil, "which", lambda name: "/usr/bin/systemctl")
    p = platform.detect({"XDG_CURRENT_DESKTOP": "KDE", "XDG_SESSION_TYPE": "wayland"})
    assert p.desktop == "KDE"
    assert p.session_type == "wayland"
    assert p.has_systemd is True
    assert p.is_kde is True


def test_detect_unknown_desktop_is_not_kde(monkeypatch):
    monkeypatch.setattr(platform.shutil, "which", lambda name: None)
    p = platform.detect({"XDG_CURRENT_DESKTOP": "GNOME", "XDG_SESSION_TYPE": "x11"})
    assert p.is_kde is False
    assert p.has_systemd is False
