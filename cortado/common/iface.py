"""Shared constants for the org.cortado.Daemon D-Bus interface."""

BUS_NAME = "org.cortado.Daemon"
OBJECT_PATH = "/org/cortado/Daemon"
INTERFACE = "org.cortado.Daemon"

MODE_INHIBIT = "inhibit"
MODE_SIM = "sim"
MODE_BOTH = "both"
MODES = (MODE_INHIBIT, MODE_SIM, MODE_BOTH)

METHOD_DBUS = "dbus"
METHOD_UINPUT = "uinput"
METHOD_AUTO = "auto"
SIM_METHODS = (METHOD_DBUS, METHOD_UINPUT, METHOD_AUTO)

MODE_LABELS = {
    MODE_INHIBIT: "keep-awake",
    MODE_SIM: "active",
    MODE_BOTH: "keep-awake + active",
}
