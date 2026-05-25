import asyncio
import pytest
from tests.fakes import FakeInhibitor, FakeSimulator
from cortado.daemon.engine import Engine, Status
from cortado.daemon.guards import Guard


async def _blocking_sleep(_secs):
    """Suspend forever so spawned loops don't spin during state assertions."""
    await asyncio.Event().wait()


def _engine(inhibitor=None, simulator=None, guards=()):
    sim = simulator or FakeSimulator()
    return Engine(
        inhibitor=inhibitor or FakeInhibitor(),
        make_simulator=lambda inject: sim,
        guards=list(guards),
        sleep=_blocking_sleep,
        clock=lambda: 1000.0,
    )


async def test_start_inhibit_acquires_and_sets_state():
    inh = FakeInhibitor()
    eng = _engine(inhibitor=inh)
    await eng.start("inhibit", duration_secs=0, inject=False)
    assert eng.status.active is True
    assert eng.status.mode == "inhibit"
    assert eng.status.method == ""
    assert inh.acquired is True
    await eng.stop("manual")


async def test_start_sim_builds_simulator_without_inhibit():
    inh = FakeInhibitor()
    sim = FakeSimulator()
    eng = _engine(inhibitor=inh, simulator=sim)
    await eng.start("sim", 0, False)
    assert eng.status.method == "fake"
    assert inh.acquired is False
    await eng.stop("manual")


async def test_start_both_and_ends_at_set_from_clock():
    eng = _engine()
    await eng.start("both", duration_secs=600, inject=False)
    assert eng.status.ends_at == 1600  # clock() == 1000 + 600
    await eng.stop("manual")


async def test_stop_releases_closes_and_records_reason():
    inh = FakeInhibitor()
    sim = FakeSimulator()
    eng = _engine(inhibitor=inh, simulator=sim)
    await eng.start("both", 0, False)
    await eng.stop("manual")
    assert eng.status.active is False
    assert eng.status.last_stop_reason == "manual"
    assert inh.released is True
    assert sim.closed is True


async def test_evaluate_guards_returns_first_tripped_name():
    class Trip(Guard):
        name = "lid"
        async def should_stop(self):
            return True

    class Quiet(Guard):
        name = "battery"
        async def should_stop(self):
            return False

    eng = _engine(guards=[Quiet(), Trip()])
    assert await eng._evaluate_guards() == "lid"
    eng2 = _engine(guards=[Quiet()])
    assert await eng2._evaluate_guards() is None


async def test_duration_timer_stops_with_reason_duration():
    eng = _engine()
    eng._sleep = lambda _s: asyncio.sleep(0)  # return immediately
    await eng.start("inhibit", duration_secs=0, inject=False)  # mark active
    await eng._duration_timer(5)
    assert eng.status.last_stop_reason == "duration"


async def test_start_failure_releases_inhibitor():
    inh = FakeInhibitor()

    def boom(_inject):
        raise PermissionError("no uinput")

    eng = Engine(inhibitor=inh, make_simulator=boom, guards=[],
                 sleep=_blocking_sleep, clock=lambda: 0.0)
    with pytest.raises(PermissionError):
        await eng.start("both", 0, True)
    assert inh.released is True
    assert eng.status.active is False


async def test_stop_clears_tasks_list():
    eng = _engine(simulator=FakeSimulator())
    await eng.start("sim", 0, False)
    assert eng._tasks  # a sim loop task was spawned
    await eng.stop("manual")
    assert eng._tasks == []


async def test_stop_when_already_inactive_does_not_emit():
    events = []
    eng = _engine()
    eng.on_status_changed = lambda s: events.append(s)
    await eng.stop("manual")  # engine starts inactive -> no-op
    assert events == []
    assert eng.status.active is False


async def test_guard_triggered_stop_leaves_no_stale_tasks():
    class Trip(Guard):
        name = "lid"
        async def should_stop(self):
            return True

    eng = _engine(guards=[Trip()])
    eng._guard_interval = 0
    eng._sleep = lambda _s: asyncio.sleep(0)  # let the guard loop run promptly
    await eng.start("inhibit", 0, False)      # spawns the guard loop
    # yield until the guard loop trips and calls stop()
    for _ in range(5):
        await asyncio.sleep(0)
        if not eng.status.active:
            break
    assert eng.status.active is False
    assert eng.status.last_stop_reason == "guard:lid"
    assert eng._tasks == []
