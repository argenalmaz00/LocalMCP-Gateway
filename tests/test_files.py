import pytest
from localmcp.client.dispatcher import Dispatcher

@pytest.mark.asyncio
async def test_file_write_edit_read(tmp_path):
    d=Dispatcher({"client":{"allowed_directories":[str(tmp_path)]}}); path=tmp_path/"hello.txt"
    await d.call("write_file",{"path":str(path),"content":"hello world"})
    await d.call("edit_block",{"path":str(path),"old_string":"world","new_string":"gateway"})
    result=await d.call("read_file",{"path":str(path)})
    assert result["data"]=="hello gateway"

@pytest.mark.asyncio
async def test_edit_requires_unique_match(tmp_path):
    d=Dispatcher({}); path=tmp_path/"x"; path.write_text("aa aa")
    with pytest.raises(ValueError): await d.call("edit_block",{"path":str(path),"old_string":"aa","new_string":"b"})
