---
name: localmcp-computer
description: Use connected LocalMCP computers for remote shell, process, and filesystem work. Trigger when the user asks to inspect or operate a computer connected through LocalMCP; do not use for ordinary edits to the current workspace.
---

# LocalMCP remote computer work

Use the `mcp__localmcp` tools to work on registered remote computers.

1. Call `list_computers` first. Use the selected computer's exact ID in every later tool call. Continue only when it is Online.
2. For folders, use `list_directory`; for file contents, use `read_file` and report the full path returned by the tool. Do not substitute local filesystem tools for remote files.
3. For shell commands, use `execute_command` with the selected computer and the user's requested working directory. Report exit code, stdout, and stderr faithfully.
4. For long processes, use `start_process`, then poll `read_process_output` by session ID and offset. Use `interact_with_process` for requested stdin. Do not describe pipes as a full terminal/PTY.
5. Create files only when requested. Use `write_file`; for edits use `edit_block` with the exact old text. If it reports multiple matches, leave the file unchanged and ask which occurrence to edit.
6. Use `delete_file` only when the user explicitly asked to delete that path; pass `confirm: true`. Respect client-side deletion and read-only settings.
7. If no computer is online or a tool fails, report that result clearly. Do not silently switch to another computer or claim remote work succeeded.

Authentication is optional in this deployment. Never generate a token or ask the user to configure a second token unless they explicitly enable authentication. The Gateway must be running and reachable for these tools to work.
