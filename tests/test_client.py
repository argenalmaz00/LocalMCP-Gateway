import pytest
import socket
from localmcp.client.dispatcher import Dispatcher
from localmcp.client.connection import Worker

@pytest.mark.asyncio
async def test_read_only_blocks_write(tmp_path):
    d=Dispatcher({"client":{"read_only":True}})
    with pytest.raises(PermissionError): await d.call("write_file",{"path":str(tmp_path/"x"),"content":"x"})

@pytest.mark.asyncio
async def test_allowed_roots_enforced(tmp_path):
    d=Dispatcher({"client":{"allowed_directories":[str(tmp_path/"allowed")]}})
    with pytest.raises(PermissionError): await d.call("read_file",{"path":str(tmp_path/"outside")})

def test_worker_uses_system_hostname_by_default():
    worker=Worker("ws://127.0.0.1:8765",{},"")
    assert worker.name==socket.gethostname()
    assert worker.computer_id==socket.gethostname()
