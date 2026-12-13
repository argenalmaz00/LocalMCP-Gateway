import argparse
import yaml
from localmcp.cli import _setup_client

def test_setup_client_saves_gateway_address_and_optional_identity(tmp_path):
    path=tmp_path/"client.yaml"
    _setup_client(argparse.Namespace(config=str(path),host="192.168.1.20",port=8765,name="Office PC",id=None,token=None))
    data=yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["gateway"]["address"]=="ws://192.168.1.20:8765"
    assert data["client"]["name"]=="Office PC"
    assert "id" not in data["client"]
    assert "security" not in data
