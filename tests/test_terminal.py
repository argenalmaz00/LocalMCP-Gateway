import asyncio
import os
import pytest
from localmcp.client.executor import Executor

@pytest.mark.asyncio
async def test_execute_echo():
    e=Executor(); result=await e.execute("echo Hello",timeout=5)
    assert result["exit_code"]==0 and "Hello" in result["stdout"]

@pytest.mark.asyncio
async def test_parallel_and_incremental_output():
    e=Executor()
    a,b=await asyncio.gather(e.start("python -c \"import time; print('ready',flush=True); time.sleep(.3); print('done')\""),e.execute("python -c \"print('other')\""))
    assert b["success"]
    s=e.sessions[a["session_id"]]
    for _ in range(30):
        out=s.read("stdout",0,100)
        if "ready" in out["data"]: break
        await asyncio.sleep(.02)
    assert "ready" in out["data"]
    await s._waiter
    assert "done" in s.read("stdout",0,100)["data"]

@pytest.mark.asyncio
async def test_stdin_interaction():
    e=Executor(); start=await e.start("python -c \"x=input(); print('got:'+x)\"")
    await e.interact(start["session_id"],"hello\n")
    await e.sessions[start["session_id"]]._waiter
    assert "got:hello" in e.sessions[start["session_id"]].read("stdout",0,100)["data"]
