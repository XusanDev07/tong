import { kv } from 'sdk';
import { OWNER_ID } from '../lib/config.js';
import { clip } from '../lib/html.js';
import { sendRich } from '../lib/rich.js';
import { dashButton } from '../lib/send-digest.js';
import { openTasks } from '../lib/store.js';

// Hisobotdan keyin Telegram'dan topilgan ishlar
export default async function () {
  const since = (await kv.get('digest:last')) ?? 0;
  const rows = (await openTasks()).filter((task) => task.source === 'tg' && task.kind === 'task' && task.firstSeen > since);
  if (!rows.length) return;
  const title = `Telegramdan yana ${rows.length} ta ish.`;
  const list = rows.slice(0, 10).map((task) => `<li><b>${clip(task.title, 110)}</b>${task.asker ? `, ${clip(task.asker, 40)}` : ''}</li>`).join('');
  await sendRich({
    chat_id: OWNER_ID, rich: `<h4>${title}</h4><ul>${list}</ul>`, plain: `<b>${title}</b>\n${rows.slice(0, 10).map((task) => clip(task.title, 110)).join('\n')}`,
    reply_markup: { inline_keyboard: [[dashButton]] },
  });
}
