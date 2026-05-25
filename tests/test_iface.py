from cortado.common import iface


def test_modes_and_methods_are_consistent():
    assert iface.MODE_BOTH in iface.MODES
    assert set(iface.MODES) == {"inhibit", "sim", "both"}
    assert set(iface.SIM_METHODS) == {"dbus", "uinput", "auto"}
    assert iface.BUS_NAME == "org.cortado.Daemon"
