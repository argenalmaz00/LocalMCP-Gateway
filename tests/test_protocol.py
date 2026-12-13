import pytest
from localmcp.common.protocol import decode, encode

def test_protocol_roundtrip():
    msg={"type":"request","request_id":"abc","tool":"execute_command","arguments":{"command":"echo hi"}}
    assert decode(encode(msg))==msg

def test_protocol_rejects_oversized():
    with pytest.raises(ValueError): decode(" "*(1024*1024+1))
