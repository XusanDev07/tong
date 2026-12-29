import { kv, tasks } from 'sdk';
import { readBoard } from '../lib/board.js';
import { isStale } from '../lib/day.js';
import { requireOwner } from '../lib/guard.js';
import { enabledChats, mentionsOf, openTasks } from '../lib/store.js';

const STALE = 300;

// Ochilganda bitta chaqiruv. MCP kutilmaydi: eskirgan bo'lsa yangilash navbatga qo'yiladi.
export default async function (input, ctx) {
  requireOwner(ctx);
  const now = Math.floor(Date.now() / 1000);
  const [token, rows, last, board, agentAt, chats] = await Promise.all([
    kv.get('secret:mcp_token'), openTasks(), kv.get('mcp:last'), readBoard(now), kv.get('agent:seen'), enabledChats(),
  ]);
  let refreshing = false;
  if (token && now - (last?.at ?? 0) > STALE && await kv.add('mcp:lock', 1, { ttl: 60 })) {
    await tasks.enqueue('collectMcp', {});
    refreshing = true;
  }
  // MCP taski ostida Telegram'dagi oxirgi gap ko'rinadi
  const notes = new Map((await mentionsOf(rows.filter((task) => task.source === 'mcp').map((task) => task.id))).reverse().map((note) => [note.taskId, note]));
  const view = ({ id, source, key, title, due, status, priority, asker, snippet, link, firstSeen }) => {
    const note = notes.get(id);
    return { id, source, key, title, due, status, priority, asker: asker ?? note?.asker, snippet: snippet ?? note?.snippet, link: link ?? note?.link, firstSeen };
  };
  return {
    tasks: rows.filter((task) => task.kind === 'task' && !isStale(task, now)).map(view),
    questions: rows.filter((task) => task.kind === 'question').sort((a, b) => b.firstSeen - a.firstSeen).map(view),
    unread: last?.unread ?? 0,
    mcp: { at: last?.okAt ?? null, error: !token ? 'auth' : last && !last.ok ? last.kind : null },
    agentAt, reading: chats.length,
    ...board,
    refreshing,
  };
}
