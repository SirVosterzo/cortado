from tests.fakes import FakeEngine
from cortado.daemon.service import CortadoService


async def test_start_success_returns_ok_and_forwards_args():
    engine = FakeEngine()
    svc = CortadoService(engine)
    ok, err = await svc._start("both", 600, True)
    assert ok is True and err == ""
    assert engine.started == ("both", 600, True)


async def test_start_failure_returns_error_message():
    engine = FakeEngine(start_error=PermissionError("no uinput"))
    svc = CortadoService(engine)
    ok, err = await svc._start("sim", 0, True)
    assert ok is False
    assert "no uinput" in err


async def test_stop_calls_engine_and_status_maps_fields():
    engine = FakeEngine()
    svc = CortadoService(engine)
    await svc._start("inhibit", 0, False)
    out = svc._status()
    assert out[0] is True          # active
    assert out[1] == "inhibit"     # mode
    assert await svc._stop() is True
    assert engine.stopped == "manual"
