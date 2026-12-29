import { api, kv, tasks } from 'sdk';
import { actDraft } from '../lib/board.js';
import { isOwner } from '../lib/owner.js';

const say = (query, text, show_alert = false) => api.answerCallbackQuery({ callback_query_id: query.id, ...(text && { text, show_alert }) });
const DONE = { approve: 'Tasdiqlandi.', pick: 'Tanlandi.', cancel: 'Bekor qilindi.', retry: 'Qayta tayyorlanyapti.' };

async function comments(query) {
  const first = await kv.add('comments:lock', 1, { ttl: 20 });
  if (first) await tasks.enqueue('comments', {});
  await say(query, first ? 'Olib kelyapman.' : 'Hozir keladi.');
}

// callback_data: '<bo'lim>:<amal>:<id>[:<tanlov>]'
export default async function (query) {
  if (!isOwner(query.from)) return;
  const [part, ...rest] = String(query.data ?? '').split(':');
  const now = Math.floor(Date.now() / 1000);
  try {
    if (part === 'comments') await comments(query);
    else if (part === 'd') {
      const [action, id, choice] = rest;
      await actDraft(id, action, { choice: Number(choice) }, now);
      await say(query, DONE[action]);
    } else await say(query, "Bu tugma endi ishlamaydi.");
  } catch (error) {
    if (!error.parameters?.code) throw error;
    await say(query, error.message, true);
  }
}
