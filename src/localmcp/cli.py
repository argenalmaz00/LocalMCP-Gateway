from __future__ import annotations

import argparse
import asyncio
import logging
import os
import ssl
from pathlib import Path

import yaml

from .common.logging import configure
from .gateway.server import GatewayServer
from .client.connection import Worker
from .mcp.bridge import run_stdio


def _yaml(path):
    if not path: return {}
    with open(path,encoding="utf-8") as f: return yaml.safe_load(f) or {}


def _default_client_config() -> Path:
    return Path.home()/".localmcp"/"client.yaml"


async def _gateway(args):
    cfg=_yaml(args.config); server_cfg=cfg.get("server",{}); sec=cfg.get("security",{})
    host=args.host or server_cfg.get("host","0.0.0.0"); port=args.port or server_cfg.get("port",8765)
    token=os.getenv("LOCALMCP_TOKEN") or sec.get("token") or ""
    tls=None
    if sec.get("tls_cert") and sec.get("tls_key"):
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(sec["tls_cert"],sec["tls_key"])
    remote_bind=host not in ("127.0.0.1","localhost","::1")
    if sec.get("require_tls") and not tls: raise SystemExit("security.require_tls is set but tls_cert/tls_key are not configured")
    if remote_bind and not tls:
        state="enabled" if token else "disabled"
        logging.getLogger(__name__).warning("LAN listener is active; token authentication is %s and ws:// traffic is unencrypted",state)
    server=GatewayServer(host,port,token,cfg.get("clients",{}).get("timeout",60),cfg.get("security",{}).get("allowed_clients"),tls)
    print("LocalMCP Gateway\n==============================\n\nServer: %s:%s\nStatus: Running\n\nConnected Clients: 0\n\nWaiting for connections..."%(host,port),flush=True)
    try:
        await server.start(); await asyncio.Future()
    finally: await server.close()


async def _client(args):
    config_path=args.config or (str(_default_client_config()) if _default_client_config().is_file() else None)
    cfg=_yaml(config_path); token=args.token or os.getenv("LOCALMCP_TOKEN") or cfg.get("security",{}).get("token") or ""
    client_cfg=cfg.setdefault("client",{})
    if args.name: client_cfg["name"]=args.name
    if args.id: client_cfg["id"]=args.id
    configured=cfg.get("gateway",{}).get("address")
    address=args.server or (f"ws://{args.host}:{args.port}" if args.host else configured) or "ws://127.0.0.1:8765"
    logging.getLogger(__name__).info("connecting to %s",address)
    await Worker(address,cfg,token).run()


def _setup_client(args):
    target=Path(args.config).expanduser() if args.config else _default_client_config()
    data={"client":{},"gateway":{"address":f"ws://{args.host}:{args.port}"},"connection":{"auto_reconnect":True},
          "terminal":{"max_sessions_per_client":10,"max_output_size":10485760}}
    if args.name: data["client"]["name"]=args.name
    if args.id: data["client"]["id"]=args.id
    if args.token: data["security"]={"token":args.token}
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(yaml.safe_dump(data,sort_keys=False,allow_unicode=True),encoding="utf-8")
    try: os.chmod(target,0o600)
    except OSError: pass
    print(f"Client settings saved: {target}\nStart the client with: python -m localmcp client --config \"{target}\"")


def main():
    parser=argparse.ArgumentParser(prog="localmcp"); sub=parser.add_subparsers(dest="command",required=True)
    g=sub.add_parser("gateway",help="start the local gateway"); g.add_argument("--host"); g.add_argument("--port",type=int); g.add_argument("--config")
    c=sub.add_parser("client",help="start a remote worker (config optional)"); c.add_argument("--server"); c.add_argument("--host",help="gateway IP or hostname"); c.add_argument("--port",type=int,default=8765); c.add_argument("--config"); c.add_argument("--name"); c.add_argument("--id"); c.add_argument("--token",help="optional gateway token (prefer LOCALMCP_TOKEN)")
    setup=sub.add_parser("setup-client",aliases=["configure-client"],help="save gateway connection settings for future runs")
    setup.add_argument("--host",required=True,help="gateway IP or hostname"); setup.add_argument("--port",type=int,default=8765); setup.add_argument("--name"); setup.add_argument("--id"); setup.add_argument("--token"); setup.add_argument("--config",help="output YAML path (defaults to ~/.localmcp/client.yaml)")
    m=sub.add_parser("mcp",help="start MCP server on stdio"); m.add_argument("--server",default="ws://127.0.0.1:8765"); m.add_argument("--config")
    args=parser.parse_args(); cfg={} if args.command in ("setup-client","configure-client") else _yaml(getattr(args,"config",None)); configure(cfg.get("logging",{}).get("level","INFO"))
    try:
        if args.command=="gateway": asyncio.run(_gateway(args))
        elif args.command=="client": asyncio.run(_client(args))
        elif args.command in ("setup-client","configure-client"): _setup_client(args)
        else:
            token=os.getenv("LOCALMCP_TOKEN") or cfg.get("security",{}).get("token","")
            run_stdio(args.server,token)
    except KeyboardInterrupt:
        logging.getLogger(__name__).info("shutdown requested")


if __name__=="__main__": main()
