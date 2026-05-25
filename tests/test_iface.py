from cortado.common import iface


def test_modes_and_methods_are_consistent():
    assert iface.MODE_BOTH in iface.MODES
    assert set(iface.MODES) == {"inhibit", "sim", "both"}
    assert set(iface.SIM_METHODS) == {"dbus", "uinput", "auto"}
    assert iface.BUS_NAME == "org.cortado.Daemon"


def test_mode_labels_cover_all_modes():
    assert set(iface.MODE_LABELS) == set(iface.MODES)
    assert iface.MODE_LABELS[iface.MODE_BOTH] == "keep-awake + active"
