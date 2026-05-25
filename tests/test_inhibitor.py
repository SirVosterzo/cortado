import pytest
from tests.fakes import FakeDBusClient
from cortado.daemon.inhibitor import FreedesktopInhibitor, InhibitError

SS = "org.freedesktop.ScreenSaver"
PM = "org.freedesktop.PowerManagement.Inhibit"


async def test_acquire_inhibits_both_services_and_release_uninhibits():
    client = FakeDBusClient(returns={(SS, "Inhibit"): [42], (PM, "Inhibit"): [7]})
    inh = FreedesktopInhibitor(client)
    await inh.acquire()
    members = [(c[2], c[3]) for c in client.calls]
    assert (SS, "Inhibit") in members and (PM, "Inhibit") in members

    client.calls.clear()
    await inh.release()
    uninhibits = [(c[2], c[3], c[4]) for c in client.calls]
    assert (SS, "UnInhibit", (42,)) in uninhibits
    assert (PM, "UnInhibit", (7,)) in uninhibits


async def test_acquire_is_idempotent():
    client = FakeDBusClient(returns={(SS, "Inhibit"): [1], (PM, "Inhibit"): [2]})
    inh = FreedesktopInhibitor(client)
    await inh.acquire()
    n = len(client.calls)
    await inh.acquire()
    assert len(client.calls) == n  # second call is a no-op


async def test_acquire_raises_when_no_backend_available():
    client = FakeDBusClient(raises={
        (SS, "Inhibit"): RuntimeError("no ss"),
        (PM, "Inhibit"): RuntimeError("no pm"),
    })
    inh = FreedesktopInhibitor(client)
    with pytest.raises(InhibitError):
        await inh.acquire()
