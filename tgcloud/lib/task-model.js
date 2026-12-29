// MCP qatori va bazadagi task orasidagi farq. `sdk` ishlatilmaydi.
const SHOWN = ['title', 'due', 'category', 'priority'];

export const fromMcp = (row, now) => ({
  id: `mcp:${row.key}`,
  kind: 'task',
  source: 'mcp',
  project: String(row.key).split('-')[0],
  key: row.key,
  title: row.title || row.key,
  asker: null,
  due: row.due_date ? String(row.due_date).slice(0, 10) : null,
  status: row.status ?? null,
  prevStatus: null,
  category: row.category ?? null,
  priority: row.priority ?? null,
  link: null,
  snippet: null,
  state: 'open',
  firstSeen: now,
  changedAt: now,
});

/**
 * `stored`: bazadagi hamma MCP tasklari, yopilganlari ham. `incoming`: to'liq o'qilgan ro'yxat.
 * Faqat o'zgarganlari qaytadi. Yopilgan task qaytib kelsa, yangi hisoblanadi.
 */
export function diffMcp(stored, incoming, now) {
  const known = new Map(stored.filter((task) => task.source === 'mcp').map((task) => [task.id, task]));
  const upserts = [];
  const seen = new Set();
  for (const task of incoming) {
    if (seen.has(task.id)) continue;
    seen.add(task.id);
    const old = known.get(task.id);
    if (!old || old.state !== 'open') {
      upserts.push(task);
    } else if (old.status !== task.status) {
      upserts.push({ ...task, prevStatus: old.status, firstSeen: old.firstSeen, changedAt: now });
    } else if (SHOWN.some((name) => (old[name] ?? null) !== (task[name] ?? null))) {
      upserts.push({ ...task, prevStatus: old.prevStatus, firstSeen: old.firstSeen, changedAt: old.changedAt });
    }
  }
  const closedIds = [...known.values()].filter((task) => task.state === 'open' && !seen.has(task.id)).map((task) => task.id);
  return { upserts, closedIds };
}
