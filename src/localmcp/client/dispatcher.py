from __future__ import annotations

import asyncio
import hashlib
import os
import platform
import shutil
import stat
import tempfile
import time
from pathlib import Path

import psutil

from .executor import Executor, available_shells

BUILTIN_TOOLS={"execute_command","start_process","read_process_output","interact_with_process","terminate_process","list_sessions","get_shells",
    "read_file","read_multiple_files","write_file","edit_block","create_directory","list_directory","get_file_info","move_file","copy_file","delete_file",
    "search_files","get_system_info","get_cpu_info","get_memory_info","get_disk_info","get_network_info","list_processes","git_status","git_diff","git_log","git_branch","git_add","git_commit","git_push","git_pull","get_recent_tool_calls"}


class Dispatcher:
    def __init__(self, config: dict):
        cfg = config.get("client", config)
        self.read_only = bool(cfg.get("read_only", False))
        self.delete_enabled = bool(cfg.get("allow_delete", False))
        self.kill_enabled = bool(cfg.get("allow_kill_process", False))
        self.allowed_tools = set(cfg.get("enabled_tools", [])) or None
        self.roots = [Path(p).expanduser().resolve() for p in cfg.get("allowed_directories", [])]
        term = config.get("terminal", {})
        self.executor = Executor(term.get("max_sessions_per_client", 10), term.get("max_output_size", 10*1024*1024), cfg.get("shell"))
        self.searches = {}
        self.calls = []

    def _path(self, value: str) -> Path:
        path = Path(value).expanduser().resolve()
        if self.roots and not any(path == root or root in path.parents for root in self.roots):
            raise PermissionError(f"path is outside allowed directories: {path}")
        return path

    async def call(self, tool: str, args: dict) -> dict:
        if self.allowed_tools is not None and tool not in self.allowed_tools:
            raise PermissionError(f"tool is disabled: {tool}")
        start = time.monotonic()
        try:
            result = await self._dispatch(tool, args)
            return result
        finally:
            self.calls.append({"tool": tool, "at": time.time(), "duration": time.monotonic()-start})
            self.calls = self.calls[-1000:]

    async def _dispatch(self, tool: str, a: dict) -> dict:
        if tool == "execute_command": return await self.executor.execute(a["command"], a.get("cwd"), a.get("timeout",60), a.get("shell"))
        if tool == "start_process": return await self.executor.start(a["command"], a.get("cwd"), a.get("shell"))
        if tool in ("read_process_output", "get_process_status"):
            s = self.executor.sessions[a["session_id"]]
            return s.read(a.get("stream", "both"), a.get("offset",0), a.get("limit",65536))
        if tool == "interact_with_process": return await self.executor.interact(a["session_id"], a.get("input", ""), a.get("ctrl_c",False))
        if tool == "terminate_process": return await self.executor.terminate(a["session_id"])
        if tool == "list_sessions": return {"sessions": [s.read("both",0,0) for s in self.executor.sessions.values()]}
        if tool == "get_shells": return {"shells": available_shells()}
        if tool == "read_file":
            p=self._path(a["path"]); offset=a.get("offset",0); limit=min(a.get("limit",1048576),1048576)
            with p.open("rb") as f: f.seek(offset); data=f.read(limit)
            return {"path":str(p),"offset":offset,"next_offset":offset+len(data),"data":data.decode(a.get("encoding","utf-8"),"replace")}
        if tool == "read_multiple_files": return {"files": [await self._dispatch("read_file", {"path":p,"limit":a.get("limit",262144)}) for p in a["paths"]]}
        if tool == "write_file":
            if self.read_only: raise PermissionError("client is read-only")
            p=self._path(a["path"]); p.parent.mkdir(parents=True,exist_ok=True); old=p.stat().st_mode if p.exists() else None
            data=a["content"].encode(a.get("encoding","utf-8"))
            fd,tmp=tempfile.mkstemp(dir=p.parent,prefix=f".{p.name}.")
            try:
                with os.fdopen(fd,"wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
                os.replace(tmp,p)
                if old is not None: os.chmod(p,stat.S_IMODE(old))
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
            return {"path":str(p),"bytes_written":len(data)}
        if tool == "edit_block":
            if self.read_only: raise PermissionError("client is read-only")
            p=self._path(a["path"]); content=p.read_text(encoding="utf-8"); old=a["old_string"]; n=content.count(old)
            if n != 1: raise ValueError(f"old_string must occur exactly once; found {n}")
            if a.get("expected_sha256") and hashlib.sha256(content.encode()).hexdigest()!=a["expected_sha256"]: raise ValueError("file changed since it was read")
            result=await self._dispatch("write_file",{"path":str(p),"content":content.replace(old,a["new_string"],1)})
            return {**result,"replacements":1}
        if tool == "create_directory":
            if self.read_only: raise PermissionError("client is read-only")
            p=self._path(a["path"]); p.mkdir(parents=True,exist_ok=a.get("exist_ok",True)); return {"path":str(p)}
        if tool == "list_directory":
            p=self._path(a["path"]); return {"path":str(p),"entries":[{"name":x.name,"directory":x.is_dir()} for x in sorted(p.iterdir())]}
        if tool == "get_file_info":
            p=self._path(a["path"]); s=p.stat(); return {"path":str(p),"size":s.st_size,"directory":p.is_dir(),"modified":s.st_mtime,"mode":stat.S_IMODE(s.st_mode)}
        if tool in ("move_file","copy_file","delete_file"):
            if self.read_only: raise PermissionError("client is read-only")
            if tool=="delete_file" and not self.delete_enabled: raise PermissionError("deletion disabled; set client.allow_delete=true explicitly")
            if tool=="delete_file" and a.get("confirm") is not True: raise PermissionError("delete_file requires confirm=true")
            src=self._path(a["source"] if tool!="delete_file" else a["path"])
            if tool=="move_file": dst=self._path(a["destination"]); shutil.move(str(src),str(dst)); return {"source":str(src),"destination":str(dst)}
            if tool=="copy_file": dst=self._path(a["destination"]); shutil.copy2(src,dst); return {"source":str(src),"destination":str(dst)}
            shutil.rmtree(src) if src.is_dir() else src.unlink(); return {"deleted":str(src)}
        if tool == "search_files":
            root=self._path(a["path"]); needle=a["pattern"].lower(); limit=min(a.get("limit",100),1000); found=[]
            for base,dirs,files in os.walk(root):
                dirs[:]=[d for d in dirs if d not in a.get("exclude_directories",[".git","__pycache__","node_modules"])]
                for f in files:
                    if needle in f.lower(): found.append(str(Path(base)/f))
                    if len(found)>=limit: break
                if len(found)>=limit: break
            return {"results":found,"count":len(found)}
        if tool in ("get_system_info","get_cpu_info","get_memory_info","get_disk_info","get_network_info","list_processes"):
            if tool=="get_memory_info": return psutil.virtual_memory()._asdict()
            if tool=="get_cpu_info": return {"count":psutil.cpu_count(),"percent":psutil.cpu_percent(interval=.1)}
            if tool=="get_disk_info": return {p.mount:psutil.disk_usage(p.mount)._asdict() for p in psutil.disk_partitions(all=False)}
            if tool=="get_network_info": return {k:[x._asdict() for x in v] for k,v in psutil.net_if_addrs().items()}
            if tool=="list_processes": return {"processes":[{k:v for k,v in p.info.items()} for p in psutil.process_iter(["pid","name","username","status"])]}
            return {"os":platform.platform(),"architecture":platform.machine(),"python":platform.python_version(),"cpu_count":psutil.cpu_count(),"memory_total":psutil.virtual_memory().total}
        if tool.startswith("git_"):
            mapping={"git_status":"status --short --branch","git_diff":"diff --no-ext-diff","git_log":"log -n 20 --oneline --decorate","git_branch":"branch --all --no-color","git_add":None,"git_commit":None,"git_push":"push","git_pull":"pull --ff-only"}
            if tool not in mapping: raise ValueError(f"unknown tool: {tool}")
            if tool in ("git_add","git_commit","git_push","git_pull") and self.read_only: raise PermissionError("client is read-only")
            cmd="git "+(mapping[tool] or (("add "+" ".join(__import__('shlex').quote(x) for x in a["paths"])) if tool=="git_add" else "commit -m "+__import__('shlex').quote(a["message"])))
            return await self.executor.execute(cmd,a.get("cwd"),a.get("timeout",60))
        if tool == "get_recent_tool_calls": return {"calls":self.calls[-min(a.get("limit",50),200):]}
        raise ValueError(f"unknown tool: {tool}")
