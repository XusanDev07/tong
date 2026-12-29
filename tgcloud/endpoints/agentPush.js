import { api, EndpointError, kv, tasks } from 'sdk';
import { notify } from '../lib/board.js';
import { OWNER_ID } from '../lib/config.js';
import { agentFields, agentMay, agentMaySend } from '../lib/flow.js';
import { requireOwner } from '../lib/guard.js';
import { addDraft, draftsIn, dropChatsExcept, moveDraft, openTasks, saveChats, saveFound } from '../lib/store.js';
import { applyFound } from '../lib/telegram-tasks.js';
import { localDate } from '../lib/time.js';

const KINDS = ['group', 'topic'];

// Agent natijalari. U holatni faqat lib/flow.js dagi AGENT yo'li bilan o'zgartira oladi: report'ni tasdiqlay olmaydi.
export default async function (input, ctx) {
  requireOwner(ctx);
  const now = Math.floor(Date.now() / 1000);
  const answer = { moved: {} };

  if (input.started) await interrupted(now);
  if (input.chats?.length) {
    await saveChats(input.chats.filter((chat) => KINDS.includes(chat.kind)).map(({ id, parent, title, kind, lastAt }) => ({
      id: String(id), parent: parent ?? null, title: String(title).slice(0, 120), kind, via: 'account', enabled: false, lastAt: Number(lastAt) || 0,
    })));
  }
  if (input.allChats?.length) await dropChatsExcept(input.allChats.map(String));

  if (input.found?.length || input.answered?.length) {
    answer.newTasks = await saveFound(applyFound(input, await openTasks(), now), now);
    if (answer.newTasks) await tellLate(now);
  }
  if (input.newDraft) {
    const { id, kind = 'message', ...made } = input.newDraft;
    if (made.status !== 'approved' || !agentMaySend(kind, made)) throw new EndpointError('Holat noto\'g\'ri', { code: 'BAD_STATE' });
    await addDraft({ id: String(id), kind, request: '', ...agentFields(made), createdAt: now, updatedAt: now });
  }
  for (const row of (input.drafts ?? []).slice(0, 5)) {
    if (!agentMay(row.from, row.status)) throw new EndpointError(`Mumkin emas: ${row.from} → ${row.status}`, { code: 'BAD_STATE' });
    const moved = await moveDraft(row.id, [row.from], agentFields(row), now);
    answer.moved[row.id] = Boolean(moved);
    if (moved && row.status !== 'sending') await notify(row.id);
  }
  if (input.alert === 'claude' && await kv.add(`alert:claude:${localDate(now)}`, 1, { ttl: 172800 })) {
    await api.sendMessage({ chat_id: OWNER_ID, text: "Kompyuterdagi Claude'ga kirish eskirgan, guruhlar o'qilmayapti. Kompyuterda Claude'ni ochib, qayta kiring." });
  }
  return answer;
}

/** Agent qayta yondi: o'rtada qolgan xabar abadiy "ketyapti" bo'lib turmaydi va ikkinchi marta yuborilmaydi */
async function interrupted(now) {
  for (const row of await draftsIn(['sending'])) {
    if (await moveDraft(row.id, ['sending'], { status: 'failed', error: "Aloqa uzildi. Ketgan-ketmaganini chatdan tekshiring." }, now)) await notify(row.id);
  }
}

/** Hisobot ketib bo'lgandan keyin kompyuter yonsa: kuniga bitta qo'shimcha xabar */
async function tellLate(now) {
  const day = localDate(now);
  if (await kv.get(`digest:${day}`) && await kv.add(`late:${day}`, 1, { ttl: 172800 })) await tasks.enqueue('lateTasks', {}, { delay: 120 });
}
