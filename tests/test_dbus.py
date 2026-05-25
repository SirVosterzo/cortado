import pytest
from tests.fakes import FakeDBusClient


async def test_fake_records_calls_and_returns_scripted_body():
    client = FakeDBusClient(returns={("org.x.Y", "Foo"): [99]})
    body = await client.call(service="org.x", path="/x", interface="org.x.Y",
                             member="Foo", signature="s", args=["hi"])
    assert body == [99]
    assert client.calls == [("org.x", "/x", "org.x.Y", "Foo", ("hi",))]


async def test_fake_get_property_and_raises():
    client = FakeDBusClient(properties={("org.x.Y", "P"): 42},
                            raises={("org.x.Y", "Bad"): RuntimeError("boom")})
    assert await client.get_property(service="org.x", path="/x",
                                     interface="org.x.Y", name="P") == 42
    with pytest.raises(RuntimeError):
        await client.call(service="org.x", path="/x", interface="org.x.Y", member="Bad")
