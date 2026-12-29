// Agent topgan "menga aytilgan" gaplarni taskka aylantirish. `sdk` ishlatilmaydi.
const SNIPPET = 200;
const cut = (value, max) => (value ? String(value).slice(0, max) : null);

/**
 * openTasks: ochiq tasklar. Kaliti yoki ID'si mos kelsa task ochilmaydi, xabar o'sha taskka biriktiriladi.
 * answered: { chatId, messageId } egasi javob yozgan xabar yoki { chatId, before } shaxsiy chatdagi oxirgi javob vaqti.
 */
export function applyFound({ found = [], answered = [] }, openTasks, now) {
  const known = new Map(openTasks.flatMap((task) => [[task.id, task.id], ...(task.key ? [[task.key, task.id]] : [])]));
  const replied = new Set(answered.filter((item) => item.messageId).map((item) => `tg:${item.chatId}:${item.messageId}`));
  const before = new Map(answered.filter((item) => item.before).map((item) => [String(item.chatId), item.before]));
  const tasks = [];
  const mentions = [];
  for (const item of found) {
    const id = `tg:${item.chatId}:${item.messageId}`;
    if (item.kind === 'question' && (replied.has(id) || item.at <= (before.get(String(item.chatId)) ?? 0))) continue;
    const about = { asker: cut(item.asker, 80), snippet: cut(item.snippet, SNIPPET), link: cut(item.link, 200) };
    const taskId = known.get(item.key);
    if (taskId && taskId !== id) {
      mentions.push({ id: `${item.chatId}:${item.messageId}`, taskId, ...about, at: item.at });
      continue;
    }
    tasks.push({
      id, kind: item.kind === 'question' ? 'question' : 'task', source: 'tg', key: null, title: cut(item.title, 160) || 'Nomsiz', due: item.due ?? null,
      state: 'open', firstSeen: now, changedAt: now, ...about,
    });
  }
  const closed = openTasks
    .filter((task) => task.kind === 'question' && (replied.has(task.id) || before.has(task.id.split(':')[1])))
    .map((task) => task.id);
  return { tasks, mentions, closed };
}
