import asyncio
import pytest
from localmcp.gateway.registry import Registry
from localmcp.gateway.router import Router
from localmcp.common.models import ClientInfo

class FakeSocket:
    async def send(self, data): self.sent=data

@pytest.mark.asyncio
async def test_router_correlates_request():
    reg=Registry(); ws=FakeSocket(); await reg.add(ClientInfo(computer_id="pc",name="PC"),ws); router=Router(reg,.2)
    task=asyncio.create_task(router.call("pc","execute_command",{"command":"echo"}))
    while not hasattr(ws,"sent"): await asyncio.sleep(0)
    import json
    rid=json.loads(ws.sent)["request_id"]
    router.deliver({"request_id":rid,"success":True,"result":{"exit_code":0}})
    assert await task=={"exit_code":0}

@pytest.mark.asyncio
async def test_name_ambiguity():
    reg=Registry(); await reg.add(ClientInfo(computer_id="1",name="pc"),FakeSocket()); await reg.add(ClientInfo(computer_id="2",name="PC"),FakeSocket())
    with pytest.raises(ValueError): await reg.resolve("pc")
