from __future__ import annotations

import asyncio
import os
import platform
import shutil
import signal
import uuid
from collections import deque
from datetime import datetime, timezone


def available_shells() -> list[str]:
    if os.name == "nt":
        return [x for x in (shutil.which("pwsh"), shutil.which("powershell"), shutil.which("cmd")) if x]
    return [x for x in (shutil.which("bash"), shutil.which("zsh"), shutil.which("fish"), shutil.which("sh")) if x]


class ProcessSession:
    """Async subprocess session with bounded, offset-addressable output."""
    def __init__(self, process: asyncio.subprocess.Process, max_output: int):
        self.id = str(uuid.uuid4())
        self.process = process
        self.max_output = max_output
        self.stdout = bytearray()
        self.stderr = bytearray()
        self.started_at = datetime.now(timezone.utc)
        self.finished_at = None
        self.exit_code = None
        self._stdout_total = 0
        self._stderr_total = 0
        self._readers = [asyncio.create_task(self._capture(process.stdout, self.stdout, "stdout")),
                         asyncio.create_task(self._capture(process.stderr, self.stderr, "stderr"))]
        self._waiter = asyncio.create_task(self._wait())

    async def _capture(self, stream, target: bytearray, name: str) -> None:
        if stream is None:
            return
        while data := await stream.read(8192):
            target.extend(data)
            attr = "_stdout_total" if name == "stdout" else "_stderr_total"
            setattr(self, attr, getattr(self, attr) + len(data))
            if len(target) > self.max_output:
                del target[:len(target) - self.max_output]

    async def _wait(self) -> None:
        self.exit_code = await self.process.wait()
        await asyncio.gather(*self._readers, return_exceptions=True)
        self.finished_at = datetime.now(timezone.utc)

    def read(self, stream: str, offset: int = 0, limit: int = 65536) -> dict:
        if stream not in ("stdout", "stderr", "both"):
            raise ValueError("stream must be stdout, stderr, or both")
        buf = self.stdout if stream == "stdout" else self.stderr if stream == "stderr" else self.stdout + self.stderr
        truncated_before = max(0, self._total_seen(stream) - len(buf))
        start = max(0, offset - truncated_before)
        chunk=bytes(buf[start:start + limit])
        return {"session_id": self.id, "offset": offset, "next_offset": truncated_before + start + len(chunk),
                "truncated": offset < truncated_before, "data": chunk.decode("utf-8", "replace"),
                "running": self.process.returncode is None, "pid": self.process.pid,
                "exit_code": self.exit_code, "started_at": self.started_at.isoformat(),
                "finished_at": self.finished_at.isoformat() if self.finished_at else None}

    def _total_seen(self, stream: str) -> int:
        # Retained offset is bounded; the reader's cumulative counters track lifetime output.
        return self.stdout_total if stream == "stdout" else self.stderr_total if stream == "stderr" else self.stdout_total + self.stderr_total

    @property
    def stdout_total(self): return self._stdout_total
    @property
    def stderr_total(self): return self._stderr_total


class Executor:
    def __init__(self, max_sessions: int = 10, max_output: int = 10 * 1024 * 1024, shell: str | None = None):
        self.max_sessions = max_sessions
        self.max_output = max_output
        self.shell = shell
        self.sessions: dict[str, ProcessSession] = {}

    def _argv(self, command: str, shell: str | None = None) -> list[str]:
        selected = shell or self.shell
        if os.name == "nt":
            selected = selected or (shutil.which("pwsh") or shutil.which("powershell") or "cmd")
            if os.path.basename(selected).lower().startswith("cmd"):
                return [selected, "/d", "/s", "/c", command]
            return [selected, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command]
        selected = selected or shutil.which("bash") or "/bin/sh"
        return [selected, "-lc", command]

    async def start(self, command: str, cwd: str | None = None, shell: str | None = None) -> dict:
        self.sessions = {key: val for key, val in self.sessions.items() if val.process.returncode is None or val.finished_at is None}
        if len(self.sessions) >= self.max_sessions:
            raise RuntimeError("maximum number of process sessions reached")
        proc = await asyncio.create_subprocess_exec(*self._argv(command, shell), cwd=cwd,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        session = ProcessSession(proc, self.max_output)
        self.sessions[session.id] = session
        return {"session_id": session.id, "pid": proc.pid, "running": True,
                "terminal_mode": "pipes", "interactive_tty": False,
                "warning": "Process uses stdin/stdout pipes, not a PTY/ConPTY; full-screen terminal applications may not work."}

    async def execute(self, command: str, cwd: str | None = None, timeout: float = 60, shell: str | None = None) -> dict:
        started = await self.start(command, cwd, shell)
        session = self.sessions[started["session_id"]]
        try:
            await asyncio.wait_for(asyncio.shield(session._waiter), timeout=max(.1, min(timeout, 86400)))
        except asyncio.TimeoutError:
            started["timed_out"] = True
            return {**started, **session.read("stdout"), "stdout": session.read("stdout")["data"], "stderr": session.read("stderr")["data"], "success": False}
        out, err = session.read("stdout"), session.read("stderr")
        return {"session_id": session.id, "pid": session.process.pid, "exit_code": session.exit_code,
                "stdout": out["data"], "stderr": err["data"], "success": session.exit_code == 0,
                "duration_seconds": (session.finished_at - session.started_at).total_seconds(),
                "stdout_truncated": out["truncated"], "stderr_truncated": err["truncated"]}

    async def interact(self, session_id: str, text: str = "", ctrl_c: bool = False) -> dict:
        s = self.sessions[session_id]
        if ctrl_c and s.process.returncode is None:
            if os.name == "nt": s.process.send_signal(signal.CTRL_BREAK_EVENT)
            else: s.process.send_signal(signal.SIGINT)
        elif text and s.process.stdin:
            s.process.stdin.write(text.encode("utf-8")); await s.process.stdin.drain()
        return {"session_id": session_id, "running": s.process.returncode is None}

    async def terminate(self, session_id: str) -> dict:
        s = self.sessions[session_id]
        if s.process.returncode is None:
            s.process.terminate()
            try: await asyncio.wait_for(s._waiter, 3)
            except asyncio.TimeoutError: s.process.kill(); await s._waiter
        return {"session_id": session_id, "exit_code": s.exit_code, "running": False}
