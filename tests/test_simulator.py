from tests.fakes import FakeDBusClient, FakeUInput
from cortado.daemon.simulator import DBusIdleReset, UinputInjector

SS = "org.freedesktop.ScreenSaver"


async def test_dbus_idle_reset_calls_simulate_user_activity():
    client = FakeDBusClient()
    sim = DBusIdleReset(client)
    assert sim.method == "dbus"
    await sim.pulse()
    assert (SS, "SimulateUserActivity") in [(c[2], c[3]) for c in client.calls]


async def test_uinput_injector_taps_key_and_optional_nudge():
    dev = FakeUInput()
    sim = UinputInjector(dev, key_name="KEY_F15", nudge=True)
    assert sim.method == "uinput"
    await sim.pulse()
    assert dev.taps == ["KEY_F15"]
    assert dev.nudges == 1
    await sim.close()
    assert dev.closed is True


async def test_uinput_injector_without_nudge():
    dev = FakeUInput()
    sim = UinputInjector(dev, key_name="KEY_F14", nudge=False)
    await sim.pulse()
    assert dev.taps == ["KEY_F14"]
    assert dev.nudges == 0
