"""Tool registrations intentionally expose explicit, typed MCP schemas."""


def register_tools(mcp, gateway):
    async def invoke(tool, computer, **args):
        return await gateway.call(tool,{"computer":computer,**args})

    @mcp.tool()
    async def list_computers() -> dict:
        """List computers currently connected to the gateway."""
        return await gateway.call("list_computers",{})

    @mcp.tool()
    async def get_computer_info(computer: str) -> dict:
        """Return registration information for one online computer."""
        return await invoke("get_computer_info",computer)

    @mcp.tool()
    async def execute_command(computer: str, command: str, cwd: str="", timeout: int=60, shell: str="") -> dict:
        """Run a shell command and return stdout, stderr, exit code, and status."""
        return await invoke("execute_command",computer,command=command,cwd=cwd or None,timeout=timeout,shell=shell or None)

    @mcp.tool()
    async def start_process(computer: str, command: str, cwd: str="", shell: str="") -> dict:
        """Start a long-running command; returns session_id and PID. Pipe mode is not a full TTY."""
        return await invoke("start_process",computer,command=command,cwd=cwd or None,shell=shell or None)

    @mcp.tool()
    async def read_process_output(computer: str, session_id: str, offset: int=0, limit: int=65536, stream: str="both") -> dict:
        """Read buffered process output by byte offset."""
        return await invoke("read_process_output",computer,session_id=session_id,offset=offset,limit=limit,stream=stream)

    @mcp.tool()
    async def interact_with_process(computer: str, session_id: str, input: str="", ctrl_c: bool=False) -> dict:
        """Send stdin data or Ctrl+C to a process session."""
        return await invoke("interact_with_process",computer,session_id=session_id,input=input,ctrl_c=ctrl_c)

    @mcp.tool()
    async def terminate_process(computer: str, session_id: str) -> dict:
        """Terminate a process session."""
        return await invoke("terminate_process",computer,session_id=session_id)

    @mcp.tool()
    async def list_sessions(computer: str) -> dict:
        """List active process sessions on a computer."""
        return await invoke("list_sessions",computer)

    @mcp.tool()
    async def read_file(computer: str, path: str, offset: int=0, limit: int=1048576) -> dict:
        """Read a UTF-8 file segment. Binary data is returned with replacement decoding."""
        return await invoke("read_file",computer,path=path,offset=offset,limit=limit)

    @mcp.tool()
    async def write_file(computer: str, path: str, content: str) -> dict:
        """Atomically write UTF-8 text to a file."""
        return await invoke("write_file",computer,path=path,content=content)

    @mcp.tool()
    async def edit_block(computer: str, path: str, old_string: str, new_string: str, expected_sha256: str="") -> dict:
        """Replace a unique block of text, optionally checking the file hash."""
        return await invoke("edit_block",computer,path=path,old_string=old_string,new_string=new_string,expected_sha256=expected_sha256 or None)

    @mcp.tool()
    async def list_directory(computer: str, path: str) -> dict:
        """List entries in a directory."""
        return await invoke("list_directory",computer,path=path)

    @mcp.tool()
    async def create_directory(computer: str, path: str) -> dict:
        """Create a directory recursively."""
        return await invoke("create_directory",computer,path=path)

    @mcp.tool()
    async def get_file_info(computer: str, path: str) -> dict:
        """Get basic file metadata."""
        return await invoke("get_file_info",computer,path=path)

    @mcp.tool()
    async def read_multiple_files(computer: str, paths: list[str], limit: int=262144) -> dict:
        """Read the first bounded segment from several UTF-8 files."""
        return await invoke("read_multiple_files",computer,paths=paths,limit=limit)

    @mcp.tool()
    async def move_file(computer: str, source: str, destination: str) -> dict:
        """Move a file or directory on the remote computer."""
        return await invoke("move_file",computer,source=source,destination=destination)

    @mcp.tool()
    async def copy_file(computer: str, source: str, destination: str) -> dict:
        """Copy a file on the remote computer."""
        return await invoke("copy_file",computer,source=source,destination=destination)

    @mcp.tool()
    async def delete_file(computer: str, path: str, confirm: bool) -> dict:
        """Delete a file only when the client allows deletion and confirm is true."""
        return await invoke("delete_file",computer,path=path,confirm=confirm)

    @mcp.tool()
    async def search_files(computer: str, path: str, pattern: str, limit: int=100) -> dict:
        """Recursively search filenames by case-insensitive substring."""
        return await invoke("search_files",computer,path=path,pattern=pattern,limit=limit)

    @mcp.tool()
    async def get_system_info(computer: str) -> dict:
        """Get operating system and basic resource information."""
        return await invoke("get_system_info",computer)

    @mcp.tool()
    async def list_processes(computer: str) -> dict:
        """List running processes."""
        return await invoke("list_processes",computer)

    @mcp.tool()
    async def get_cpu_info(computer: str) -> dict:
        """Get CPU count and current load."""
        return await invoke("get_cpu_info",computer)

    @mcp.tool()
    async def get_memory_info(computer: str) -> dict:
        """Get memory totals and availability."""
        return await invoke("get_memory_info",computer)

    @mcp.tool()
    async def get_disk_info(computer: str) -> dict:
        """Get disk usage by mounted volume."""
        return await invoke("get_disk_info",computer)

    @mcp.tool()
    async def get_network_info(computer: str) -> dict:
        """Get local interface addresses."""
        return await invoke("get_network_info",computer)

    @mcp.tool()
    async def git_status(computer: str, cwd: str) -> dict:
        """Run git status in a working directory."""
        return await invoke("git_status",computer,cwd=cwd)

    @mcp.tool()
    async def git_diff(computer: str, cwd: str) -> dict:
        """Run git diff in a working directory."""
        return await invoke("git_diff",computer,cwd=cwd)

    @mcp.tool()
    async def git_log(computer: str, cwd: str) -> dict:
        """Show recent git history."""
        return await invoke("git_log",computer,cwd=cwd)

    @mcp.tool()
    async def git_branch(computer: str, cwd: str) -> dict:
        """List local and remote Git branches."""
        return await invoke("git_branch",computer,cwd=cwd)

    @mcp.tool()
    async def git_add(computer: str, cwd: str, paths: list[str]) -> dict:
        """Stage the explicitly selected paths."""
        return await invoke("git_add",computer,cwd=cwd,paths=paths)

    @mcp.tool()
    async def git_commit(computer: str, cwd: str, message: str) -> dict:
        """Create a commit with the supplied message."""
        return await invoke("git_commit",computer,cwd=cwd,message=message)

    @mcp.tool()
    async def git_push(computer: str, cwd: str) -> dict:
        """Push the current Git branch."""
        return await invoke("git_push",computer,cwd=cwd)

    @mcp.tool()
    async def git_pull(computer: str, cwd: str) -> dict:
        """Fast-forward pull the current Git branch."""
        return await invoke("git_pull",computer,cwd=cwd)

