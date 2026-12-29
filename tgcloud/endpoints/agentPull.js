import { kv } from 'sdk';
import { requireOwner } from '../lib/guard.js';
import { draftsIn, enabledChats, messagesAfter, openTasks } from '../lib/store.js';

// Kompyuterdagi agent daqiqada bir so'raydi: nima yoqilgan, nima qilish kerak
export default async function (input, ctx) {
  requireOwner(ctx);
  const [chats, messages, tasks, drafts, reportTarget] = await Promise.all([
    enabledChats(), messagesAfter(Number(input.afterSeq) || 0), openTasks(), draftsIn(['requested', 'approved', 'sending']),
    kv.get('cfg:report_target'), kv.set('agent:seen', Math.floor(Date.now() / 1000)),
  ]);
  return {
    chats: chats.map(({ id, title, via }) => ({ id, title, via })),
    messages: messages.map(({ seq, id, chatId, sender, outgoing, replyTo, text, at }) => ({ seq, id, chatId, sender, outgoing, replyTo, text, at })),
    // Telegram taskining kaliti yo'q: agent uni ID'si bilan taniydi
    openTasks: tasks.map(({ id, kind, key, title, status, due }) => ({ id, kind, key: key ?? id, title, status, due })),
    drafts: drafts.map(({ id, kind, request, target, text, sendAt, status }) => ({ id, kind, request, target, text, sendAt, status })),
    reportTarget,
  };
}
