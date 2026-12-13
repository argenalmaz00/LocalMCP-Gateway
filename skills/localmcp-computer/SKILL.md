---
name: localmcp-computer
description: Use connected LocalMCP computers for remote shell, process, and filesystem work. Trigger when the user asks to inspect or operate a computer connected through LocalMCP; do not use for ordinary edits to the current workspace.
---

# LocalMCP remote computer work

Use the `mcp__localmcp` tools to work on registered remote computers. If the MCP Gateway is not reachable, recover the local Gateway before giving up when it is safe and its project is available on this machine.

1. Call `list_computers` first. Use the selected computer's exact ID in every later tool call. Continue only when it is Online.
2. If `list_computers` errors, check whether `127.0.0.1:8765` is listening on the Codex host. If it is already listening, don't start a duplicate; retry MCP once and report the connection error if it remains. If it is closed and this LocalMCP project is available locally, start `python -m localmcp gateway --host 0.0.0.0 --port 8765` in a persistent terminal session. Use the project's `.venv` Python when present. Keep the process running. Never generate a token for the default unauthenticated setup.
3. After starting Gateway, retry `list_computers`. Then find the LAN IPv4 address of the interface used for the default route. On Windows, prefer the IPv4 address for the lowest-metric default route; on Linux, use `ip -4 route get 1.1.1.1` and take its `src` address. If several usable addresses remain, show them and label virtual adapters; don't guess which network the client uses.
4. Give the user the selected Gateway IP and an immediately usable client command, for example `python -m localmcp client --host <LAN-IP> --port 8765`. For a checked-out project, also offer `./start.sh --host <LAN-IP> --port 8765` on Linux or `./start.ps1 --host <LAN-IP> --port 8765` on Windows. Tell them if the Gateway is listening but no Worker is online. Do not claim the remote client connected until `list_computers` shows it Online.
5. For folders, use `list_directory`; for file contents, use `read_file` and report the full path returned by the tool. Do not substitute local filesystem tools for remote files.
6. For shell commands, use `execute_command` with the selected computer and the user's requested working directory. Report exit code, stdout, and stderr faithfully.
7. For long processes, use `start_process`, then poll `read_process_output` by session ID and offset. Use `interact_with_process` for requested stdin. Do not describe pipes as a full terminal/PTY.
8. Create files only when requested. Use `write_file`; for edits use `edit_block` with the exact old text. If it reports multiple matches, leave the file unchanged and ask which occurrence to edit.
9. Use `delete_file` only when the user explicitly asked to delete that path; pass `confirm: true`. Respect client-side deletion and read-only settings.
10. If Gateway cannot safely be started here (for example, the Gateway is configured on another host or the project/runtime is absent), state what is unavailable and give the user the command and IP-selection steps. Do not silently switch computers or claim remote work succeeded.

Authentication is optional in this deployment. Never generate a token or ask the user to configure a second token unless they explicitly enable authentication. The Gateway must be running and reachable for these tools to work.
