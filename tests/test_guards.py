from tests.fakes import FakeDBusClient
from cortado.daemon.guards import BatteryGuard, LidGuard

DEV = "org.freedesktop.UPower.Device"
UP = "org.freedesktop.UPower"


async def test_battery_guard_stops_when_discharging_below_floor():
    client = FakeDBusClient(properties={(DEV, "State"): 2, (DEV, "Percentage"): 10.0})
    guard = BatteryGuard(client, floor_percent=20)
    assert guard.name == "battery"
    assert await guard.should_stop() is True


async def test_battery_guard_ignores_when_on_ac():
    client = FakeDBusClient(properties={(DEV, "State"): 1, (DEV, "Percentage"): 5.0})
    guard = BatteryGuard(client, floor_percent=20)
    assert await guard.should_stop() is False


async def test_battery_guard_disabled_when_floor_zero():
    client = FakeDBusClient(properties={(DEV, "State"): 2, (DEV, "Percentage"): 1.0})
    guard = BatteryGuard(client, floor_percent=0)
    assert await guard.should_stop() is False


async def test_lid_guard_stops_when_present_and_closed():
    client = FakeDBusClient(properties={(UP, "LidIsPresent"): True, (UP, "LidIsClosed"): True})
    guard = LidGuard(client, enabled=True)
    assert guard.name == "lid"
    assert await guard.should_stop() is True


async def test_lid_guard_disabled_or_open():
    closed = FakeDBusClient(properties={(UP, "LidIsPresent"): True, (UP, "LidIsClosed"): True})
    assert await LidGuard(closed, enabled=False).should_stop() is False
    open_lid = FakeDBusClient(properties={(UP, "LidIsPresent"): True, (UP, "LidIsClosed"): False})
    assert await LidGuard(open_lid, enabled=True).should_stop() is False
