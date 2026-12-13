#!/usr/bin/env node
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import WebSocket from 'ws';
import { z } from 'zod';
import { randomUUID } from 'node:crypto';

const args = process.argv.slice(2);
function option(name, fallback) {
  const i = args.indexOf(name);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
}
const address = option('--server', process.env.LOCALMCP_SERVER || 'ws://127.0.0.1:8765');
const token = option('--token', process.env.LOCALMCP_TOKEN || '');

class Gateway {
  constructor(url, bearer) { this.url = url; this.token = bearer; this.ws = null; this.pending = new Map(); this.connecting = null; }
  async connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;
    if (this.connecting) return this.connecting;
    this.connecting = new Promise((resolve, reject) => {
      const headers = this.token ? { Authorization: `Bearer ${this.token}` } : {};
      const ws = new WebSocket(this.url, { headers, maxPayload: 1024 * 1024 });
      const timer = setTimeout(() => { ws.terminate(); reject(new Error('Gateway connection timed out')); }, 10000);
      ws.once('open', () => { clearTimeout(timer); this.ws = ws; resolve(); });
      ws.once('error', err => { clearTimeout(timer); reject(new Error(`Cannot connect to Gateway at ${this.url}: ${err.message}`)); });
      ws.on('message', raw => {
        let message;
        try { message = JSON.parse(raw.toString('utf8')); } catch { return; }
        const pending = this.pending.get(message.request_id);
        if (pending) { this.pending.delete(message.request_id); clearTimeout(pending.timer); pending.resolve(message); }
      });
      ws.on('close', () => {
        if (this.ws === ws) this.ws = null;
        for (const p of this.pending.values()) { clearTimeout(p.timer); p.reject(new Error('Gateway disconnected')); }
        this.pending.clear();
      });
    }).finally(() => { this.connecting = null; });
    return this.connecting;
  }
  async call(tool, parameters = {}) {
    await this.connect();
    const request_id = randomUUID().replaceAll('-', '');
    const response = new Promise((resolve, reject) => {
      const timer = setTimeout(() => { this.pending.delete(request_id); reject(new Error(`Gateway request timed out: ${tool}`)); }, 120000);
      this.pending.set(request_id, { resolve, reject, timer });
    });
    this.ws.send(JSON.stringify({ type: 'request', request_id, tool, arguments: parameters }));
    const result = await response;
    if (!result.success) throw new Error(result.error?.message || `Gateway request failed: ${tool}`);
    return result.result ?? {};
  }
  close() {
    if (this.ws && this.ws.readyState < WebSocket.CLOSING) this.ws.close(1000, 'MCP stdio closed');
  }
}

const gateway = new Gateway(address, token);
const server = new McpServer({ name: 'LocalMCP-Gateway-Node', version: '0.1.0' });
const str = z.string(); const integer = z.number().int(); const bool = z.boolean();
const arrStr = z.array(str);
const tools = [
  ['list_computers', {}, 'List computers currently connected to the gateway.', {}],
  ['get_computer_info', { computer: str }, 'Return registration information for one online computer.', { computer: 'computer' }],
  ['execute_command', { computer: str, command: str, cwd: str.optional(), timeout: integer.optional(), shell: str.optional() }, 'Run a command and return stdout, stderr, exit code, and status.', { computer: 'computer', command: 'command', cwd: 'cwd', timeout: 'timeout', shell: 'shell' }],
  ['start_process', { computer: str, command: str, cwd: str.optional(), shell: str.optional() }, 'Start a long-running process; returns session_id and PID.', { computer: 'computer', command: 'command', cwd: 'cwd', shell: 'shell' }],
  ['read_process_output', { computer: str, session_id: str, offset: integer.optional(), limit: integer.optional(), stream: str.optional() }, 'Read buffered process output by byte offset.', { computer: 'computer', session_id: 'session_id', offset: 'offset', limit: 'limit', stream: 'stream' }],
  ['interact_with_process', { computer: str, session_id: str, input: str.optional(), ctrl_c: bool.optional() }, 'Send stdin data or Ctrl+C to a process session.', { computer: 'computer', session_id: 'session_id', input: 'input', ctrl_c: 'ctrl_c' }],
  ['terminate_process', { computer: str, session_id: str }, 'Terminate a process session.', { computer: 'computer', session_id: 'session_id' }],
  ['list_sessions', { computer: str }, 'List active process sessions on a computer.', { computer: 'computer' }],
  ['read_file', { computer: str, path: str, offset: integer.optional(), limit: integer.optional() }, 'Read a UTF-8 file segment.', { computer: 'computer', path: 'path', offset: 'offset', limit: 'limit' }],
  ['write_file', { computer: str, path: str, content: str }, 'Atomically write UTF-8 text to a file.', { computer: 'computer', path: 'path', content: 'content' }],
  ['edit_block', { computer: str, path: str, old_string: str, new_string: str, expected_sha256: str.optional() }, 'Replace a unique text block, optionally checking the file hash.', { computer: 'computer', path: 'path', old_string: 'old_string', new_string: 'new_string', expected_sha256: 'expected_sha256' }],
  ['list_directory', { computer: str, path: str }, 'List entries in a directory.', { computer: 'computer', path: 'path' }],
  ['create_directory', { computer: str, path: str }, 'Create a directory recursively.', { computer: 'computer', path: 'path' }],
  ['get_file_info', { computer: str, path: str }, 'Get basic file metadata.', { computer: 'computer', path: 'path' }],
  ['read_multiple_files', { computer: str, paths: arrStr, limit: integer.optional() }, 'Read bounded segments from several UTF-8 files.', { computer: 'computer', paths: 'paths', limit: 'limit' }],
  ['move_file', { computer: str, source: str, destination: str }, 'Move a file or directory.', { computer: 'computer', source: 'source', destination: 'destination' }],
  ['copy_file', { computer: str, source: str, destination: str }, 'Copy a file.', { computer: 'computer', source: 'source', destination: 'destination' }],
  ['delete_file', { computer: str, path: str, confirm: bool }, 'Delete a file when explicitly confirmed and allowed by the client.', { computer: 'computer', path: 'path', confirm: 'confirm' }],
  ['search_files', { computer: str, path: str, pattern: str, limit: integer.optional() }, 'Recursively search filenames by case-insensitive substring.', { computer: 'computer', path: 'path', pattern: 'pattern', limit: 'limit' }],
  ['get_system_info', { computer: str }, 'Get operating system and basic resource information.', { computer: 'computer' }],
  ['list_processes', { computer: str }, 'List running processes.', { computer: 'computer' }],
  ['get_cpu_info', { computer: str }, 'Get CPU count and current load.', { computer: 'computer' }],
  ['get_memory_info', { computer: str }, 'Get memory totals and availability.', { computer: 'computer' }],
  ['get_disk_info', { computer: str }, 'Get disk usage by mounted volume.', { computer: 'computer' }],
  ['get_network_info', { computer: str }, 'Get local interface addresses.', { computer: 'computer' }],
  ['git_status', { computer: str, cwd: str }, 'Run git status in a working directory.', { computer: 'computer', cwd: 'cwd' }],
  ['git_diff', { computer: str, cwd: str }, 'Run git diff in a working directory.', { computer: 'computer', cwd: 'cwd' }],
  ['git_log', { computer: str, cwd: str }, 'Show recent Git history.', { computer: 'computer', cwd: 'cwd' }],
  ['git_branch', { computer: str, cwd: str }, 'List local and remote Git branches.', { computer: 'computer', cwd: 'cwd' }],
  ['git_add', { computer: str, cwd: str, paths: arrStr }, 'Stage explicitly selected paths.', { computer: 'computer', cwd: 'cwd', paths: 'paths' }],
  ['git_commit', { computer: str, cwd: str, message: str }, 'Create a Git commit with the supplied message.', { computer: 'computer', cwd: 'cwd', message: 'message' }],
  ['git_push', { computer: str, cwd: str }, 'Push the current Git branch.', { computer: 'computer', cwd: 'cwd' }],
  ['git_pull', { computer: str, cwd: str }, 'Fast-forward pull the current Git branch.', { computer: 'computer', cwd: 'cwd' }],
];

for (const [name, schema, description, mapping] of tools) {
  server.tool(name, description, schema, async input => {
    const params = {};
    for (const [key, target] of Object.entries(mapping)) if (input[key] !== undefined) params[target] = input[key];
    try {
      const result = await gateway.call(name, params);
      return { content: [{ type: 'text', text: JSON.stringify(result, null, 2) }], structuredContent: result };
    } catch (error) {
      return { isError: true, content: [{ type: 'text', text: error.message }] };
    }
  });
}

const transport = new StdioServerTransport();
await server.connect(transport);
process.stdin.once('end', () => gateway.close());
process.once('SIGTERM', () => { gateway.close(); process.exit(0); });
