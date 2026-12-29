import { kv } from 'sdk';
import { fetchAllTasks } from './mcp.js';
import { applyMcp, mcpTasks } from './store.js';
import { diffMcp, fromMcp } from './task-model.js';

/**
 * MCP'ni bazaga ko'chiradi. Xatoda bazaga tegilmaydi, oxirgi muvaffaqiyatli vaqt (`okAt`) saqlanadi.
 * @returns {Promise<{ ok: boolean, kind: string | null, at: number, okAt: number | null, unread: number }>}
 */
export async function collect(now) {
  const last = await kv.get('mcp:last');
  let state;
  try {
    const { tasks, unread } = await fetchAllTasks();
    await applyMcp(diffMcp(await mcpTasks(), tasks.map((row) => fromMcp(row, now)), now), now);
    state = { ok: true, kind: null, at: now, okAt: now, unread };
  } catch (error) {
    console.error(error.message);
    state = { ok: false, kind: error.kind ?? 'http', at: now, okAt: last?.okAt ?? null, unread: last?.unread ?? 0 };
  }
  await kv.set('mcp:last', state);
  return state;
}
