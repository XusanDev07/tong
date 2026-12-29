import { kv } from 'sdk';
import { withBanner } from './banner.js';
import { APP_URL, OWNER_ID } from './config.js';
import { isStale } from './day.js';
import { buildDigest } from './digest.js';
import { sendRich } from './rich.js';
import { enabledChats, openTasks } from './store.js';

export const dashButton = { text: 'Dash', style: 'success', web_app: { url: APP_URL } };

export async function sendDigest({ mcp, since, now }) {
  const unread = mcp.unread ?? 0;
  const [rows, chats, seen] = await Promise.all([openTasks(), enabledChats(), kv.get('agent:seen')]);
  const { html, body, title, banner } = buildDigest({
    tasks: rows.filter((task) => task.kind === 'task' && !isStale(task, now)), questions: rows.filter((task) => task.kind === 'question'),
    telegramAt: chats.length ? seen : null, unread, mcp, since, now,
  });
  const buttons = [dashButton];
  if (unread) buttons.push({ text: `Kommentlar: ${unread}`, callback_data: 'comments:new' });
  return sendRich({
    chat_id: OWNER_ID,
    rich: withBanner(APP_URL, banner, title, body),
    plain: html,
    reply_markup: { inline_keyboard: [buttons] },
  });
}
