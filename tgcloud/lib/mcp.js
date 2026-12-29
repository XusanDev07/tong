import { fetch, kv } from 'sdk';
import { MCP_URL } from './config.js';

/** kind: 'auth' (token eskirgan), 'tool' (MCP xatosi), 'http' (aloqa) */
export class McpError extends Error {
  constructor(kind, message) {
    super(message);
    this.name = 'McpError';
    this.kind = kind;
  }
}

export async function callTool(name, args) {
  const token = await kv.get('secret:mcp_token');
  if (!token) throw new McpError('auth', 'mcp_token kiritilmagan');
  let res;
  let raw;
  try {
    res = await fetch(MCP_URL, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name, arguments: args } }),
    });
    raw = await res.text();
  } catch {
    throw new McpError('http', 'MCP javob bermadi');
  }
  if (res.status === 401 || res.status === 403) throw new McpError('auth', `HTTP ${res.status}`);
  if (!res.ok) throw new McpError('http', `HTTP ${res.status}`);
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    throw new McpError('http', 'MCP javobi JSON emas');
  }
  if (body.error || !body.result || body.result.isError) throw new McpError('tool', `${name} bajarilmadi`);
  try {
    return JSON.parse(body.result.content[0].text);
  } catch {
    throw new McpError('tool', `${name} javobi tushunarsiz`);
  }
}

/** Hamma ochiq task. Bitta sahifa yiqilsa, butun chaqiruv xato beradi. */
export async function fetchAllTasks() {
  const tasks = [];
  let unread = 0;
  for (let page = 0; page < 10; page++) {
    const data = await callTool('my_tasks', { limit: 50, offset: tasks.length });
    const rows = data.tasks ?? data.items ?? Object.values(data).find(Array.isArray) ?? [];
    tasks.push(...rows);
    unread = data.unread_comments ?? unread;
    if (!data.has_more) return { tasks, unread };
    if (!rows.length) break;
  }
  throw new McpError('tool', "my_tasks sahifalari tugamadi");
}
